from __future__ import annotations

import pytest
from grading import attempt, load

pytestmark = pytest.mark.module
ex = load(__file__, "exercise_m05")


@pytest.mark.parametrize(
    "secret",
    [
        "sk-proj-abcdefghijklmnop1234",
        "tvly-ABCDEFGHIJKLMNOP1234",
        "ghp_abcdefghijklmnopqrstuvwxyz12",
        "AKIAABCDEFGHIJKLMNOP",
    ],
)
def test_redacts_tokens(secret: str) -> None:
    out = attempt(ex.redact_secrets, f"config: key={secret}; done")
    assert secret not in out, f"{secret[:6]}… must be redacted"
    assert out.startswith("config: key=") and out.endswith("; done"), (
        "replace only the secret; keep the surrounding text"
    )
    assert ex.REDACTED in out, "replace secrets with the REDACTED marker"


def test_redacts_bearer_and_is_idempotent() -> None:
    text = "Authorization: Bearer eyJhbGciOi.abc.def and sk-abcdefghijklmnopqrstuv"
    once = attempt(ex.redact_secrets, text)
    assert "eyJhbGciOi" not in once and "Bearer [REDACTED]" in once, (
        "redact the token after 'Bearer ' and keep the word Bearer"
    )
    assert attempt(ex.redact_secrets, once) == once, (
        "redacting twice must change nothing (idempotent): logs get redacted more than once"
    )


def test_leaves_normal_text() -> None:
    text = "Compare skeleton-key patterns; task-runner AKIA is short."
    assert attempt(ex.redact_secrets, text) == text, (
        "don't redact normal words that merely start like a key prefix: anchor on length/shape"
    )


def _resolver(mapping: dict[str, list[str]]):
    def resolve(host: str) -> list[str]:
        if host not in mapping:
            raise OSError("NXDOMAIN")
        return mapping[host]

    return resolve


DNS = {
    "docs.example.com": ["93.184.215.14"],
    "evil.example.com": ["93.184.215.14", "10.0.0.7"],
    "meta.example.com": ["169.254.169.254"],
}


@pytest.mark.parametrize(
    ("url", "ok"),
    [
        ("https://docs.example.com/page", True),
        ("http://docs.example.com/page", False),
        ("https://user:pw@docs.example.com/", False),
        ("https://evil.example.com/", False),
        ("https://meta.example.com/latest", False),
        ("https://127.0.0.1/admin", False),
        ("https://[::1]/", False),
        ("https://8.8.8.8/", True),
        ("https://unknown.example.com/", False),
        ("https:///nohost", False),
    ],
)
def test_is_public_destination(url: str, ok: bool) -> None:
    got = attempt(ex.is_public_destination, url, _resolver(DNS))
    assert got is ok, (
        f"{url}: expected {ok}. Rules: https only, no credentials, host must resolve, and "
        "EVERY resolved address must be public (not private, loopback, link-local or reserved)"
    )
