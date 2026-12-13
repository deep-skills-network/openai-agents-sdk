"""Role-based access control, loaded from `policy/rbac.yaml` (ADR-0007).

Deny by default: an unknown role, permission or tool is refused. The model never sees
or sets roles. The only inputs are a role name from a verified token and this file.

Enforcement happens three times (see docs/auth-rbac.md):
1. API: `require("<permission>")` on each route (api.py).
2. Agent build: `ResearchContext.run_agent` removes tools the role may not use, and
   `plan()` only plans searches on sources the role may use.
3. Tool call: each tool checks the principal again before it acts.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY = PROJECT_ROOT / "policy" / "rbac.yaml"
LOCAL_ROLE = "admin"  # the CLI, notebooks and evals run as the machine's owner


class AccessDeniedError(Exception):
    """A principal tried something its role does not allow."""


class PolicyError(ValueError):
    """`rbac.yaml` is malformed or inconsistent. Raised at load, never at request time."""


class RoleSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    access_level: str
    inherits: str | None = None
    permissions: list[str] = []


class PolicySpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: Literal[1]
    access_levels: list[str]
    permissions: dict[str, str]
    roles: dict[str, RoleSpec]
    tools: dict[str, str]
    routes: dict[str, str | None]

    @model_validator(mode="after")
    def _consistent(self) -> PolicySpec:
        known = set(self.permissions)
        problems: list[str] = []
        if len(set(self.access_levels)) != len(self.access_levels) or not self.access_levels:
            problems.append("access_levels must be a non-empty list without duplicates")
        for name, role in self.roles.items():
            if role.access_level not in self.access_levels:
                problems.append(f"role {name}: unknown access level {role.access_level!r}")
            if role.inherits is not None and role.inherits not in self.roles:
                problems.append(f"role {name}: inherits unknown role {role.inherits!r}")
            problems += [
                f"role {name}: unknown permission {p!r}" for p in role.permissions if p not in known
            ]
        problems += [
            f"tool {t}: unknown permission {p!r}" for t, p in self.tools.items() if p not in known
        ]
        problems += [
            f"route {r}: unknown permission {p!r}"
            for r, p in self.routes.items()
            if p is not None and p not in known
        ]
        if problems:
            raise PolicyError("; ".join(problems))
        return self


@dataclass(frozen=True)
class Principal:
    """Who is calling and what they may do. Built only by the API layer or the CLI."""

    user_id: str
    role: str
    access_level: str
    permissions: frozenset[str]
    org_id: str | None = None
    via: str = "local"  # clerk | shared-token | anonymous | local

    def can(self, permission: str | None) -> bool:
        return permission is None or permission in self.permissions

    def public(self) -> dict[str, Any]:
        return {
            "user_id": self.user_id,
            "org_id": self.org_id,
            "role": self.role,
            "access_level": self.access_level,
            "permissions": sorted(self.permissions),
            "via": self.via,
        }


class Policy:
    def __init__(self, spec: PolicySpec) -> None:
        self.spec = spec
        self._effective: dict[str, frozenset[str]] = {}
        for name in spec.roles:
            self._effective[name] = self._resolve(name, chain=())

    def _resolve(self, name: str, chain: tuple[str, ...]) -> frozenset[str]:
        if name in chain:
            raise PolicyError(f"role inheritance loop: {' -> '.join((*chain, name))}")
        role = self.spec.roles[name]
        own = frozenset(role.permissions)
        if role.inherits is None:
            return own
        parent = self.spec.roles[role.inherits]
        levels = self.spec.access_levels
        if levels.index(role.access_level) < levels.index(parent.access_level):
            raise PolicyError(
                f"role {name}: access level {role.access_level} is below {role.inherits}'s"
            )
        return own | self._resolve(role.inherits, (*chain, name))

    # --------------------------------------------------------------- queries
    @property
    def roles(self) -> list[str]:
        return list(self.spec.roles)

    def permissions_for(self, role: str) -> frozenset[str]:
        try:
            return self._effective[role]
        except KeyError:
            raise AccessDeniedError(f"unknown role {role!r}") from None

    def principal(
        self, user_id: str, role: str, *, org_id: str | None = None, via: str = "local"
    ) -> Principal:
        """The only way to build a Principal. Unknown roles are refused (deny by default)."""
        permissions = self.permissions_for(role)
        return Principal(
            user_id=user_id,
            role=role,
            access_level=self.spec.roles[role].access_level,
            permissions=permissions,
            org_id=org_id,
            via=via,
        )

    def lineage(self, role: str) -> tuple[str, ...]:
        """The role and every role it inherits, nearest first: admin -> (admin, approver, ...).

        A document limited to `analyst` is readable by approvers and admins too, because they
        inherit everything an analyst has (step 4 knowledge base).
        """
        self.permissions_for(role)  # unknown role: AccessDeniedError
        chain: list[str] = []
        current: str | None = role
        while current is not None:
            chain.append(current)
            current = self.spec.roles[current].inherits
        return tuple(chain)

    def tool_permission(self, tool: str) -> str | None:
        """The permission a tool needs, or None when the tool is not listed (deny)."""
        return self.spec.tools.get(tool)

    def may_use_tool(self, principal: Principal, tool: str) -> bool:
        needed = self.tool_permission(tool)
        return needed is not None and principal.can(needed)

    def route_permission(self, route: str) -> str | None:
        if route not in self.spec.routes:
            raise PolicyError(f"route {route!r} is not listed in rbac.yaml")
        return self.spec.routes[route]


def load_policy(path: str | Path = DEFAULT_POLICY) -> Policy:
    p = Path(path)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PolicyError(f"cannot read {p}: {exc}") from exc
    try:
        return Policy(PolicySpec.model_validate(raw))
    except PolicyError:
        raise
    except ValueError as exc:  # pydantic ValidationError, wrapping our own messages
        raise PolicyError(str(exc)) from exc


@lru_cache(maxsize=4)
def get_policy(path: str = str(DEFAULT_POLICY)) -> Policy:
    return load_policy(path)


def local_principal(user_id: str = "local") -> Principal:
    """The operator running the CLI, notebooks or evals on their own machine.

    Gets the highest role so local work is unchanged. The API never uses this: every
    HTTP request gets a principal from `auth.authenticate`.
    """
    policy = get_policy()
    return policy.principal(user_id, LOCAL_ROLE, via="local")
