"""Postgres helpers shared by the knowledge base and saved chats (ADR-0011).

Both stores follow the same three rules:
1. Connect as the app role (ra_app): not a superuser, no BYPASSRLS, not the table owner.
   `check_app_role` refuses anything else, because row-level security would not apply.
2. Run each request in one transaction and set who is asking with `set_local`
   (`set_config(name, value, true)`, the same as `SET LOCAL`): the values end with the
   transaction, so a pooled connection never carries one user's identity into the next query.
3. Let the row-level security policies do the filtering. With nothing set, they return no rows.

Uses psycopg's synchronous driver, called from a worker thread. The async driver needs a
selector event loop, which uvicorn does not use on Windows.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


class DatabaseRoleError(RuntimeError):
    """The connection would bypass row-level security, or the schema is missing."""


def connect(dsn: str) -> Any:
    import psycopg

    return psycopg.connect(dsn, connect_timeout=10)


def set_local(cur: Any, settings: Iterable[tuple[str, str]]) -> None:
    for name, value in settings:
        cur.execute("SELECT set_config(%s, %s, true)", (name, value))


def check_app_role(dsn: str, table: str, schema_file: str) -> None:
    """Refuse a role that row-level security would not apply to."""
    with connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT c.oid IS NOT NULL, r.rolsuper, r.rolbypassrls,"
            " c.oid IS NOT NULL AND pg_has_role(current_user, c.relowner, 'MEMBER')"
            " FROM pg_roles r LEFT JOIN pg_class c ON c.oid = to_regclass(%s)"
            " WHERE r.rolname = current_user",
            (table,),
        )
        row = cur.fetchone()
    if row is None or not row[0]:
        raise DatabaseRoleError(f"table {table} not found: run {schema_file}")
    _, superuser, bypass, owner = row
    if superuser or bypass or owner:
        raise DatabaseRoleError(
            f"RA_DATABASE_URL must use the app role (ra_app): this role is a superuser, "
            f"has BYPASSRLS or owns {table}, so row-level security would not apply"
        )
