"""Report delivery: a tool with an external side effect.

Three production properties are demonstrated here:
1. Human approval: the tool is declared `needs_approval=True`; the run pauses
   until a human approves or rejects the call.
2. Idempotency: retries with the same key never deliver twice.
3. Fixed destination: the recipient comes from configuration, never from the
   model, so a prompt injection cannot redirect the report.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import smtplib
from email.message import EmailMessage
from pathlib import Path

from agents import RunContextWrapper, function_tool

from research_assistant.context import ResearchContext


def idempotency_key(run_id: str, subject: str, body: str) -> str:
    return hashlib.sha256(f"{run_id}|{subject}|{body}".encode()).hexdigest()[:16]


def _ledger(outbox: Path) -> Path:
    return outbox / "delivered.jsonl"


def already_delivered(outbox: Path, key: str) -> bool:
    ledger = _ledger(outbox)
    if not ledger.exists():
        return False
    return any(json.loads(line)["key"] == key for line in ledger.read_text().splitlines() if line)


def _send_smtp(host: str, port: int, recipient: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = "research-assistant@localhost"
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(host, port, timeout=10) as smtp:  # Mailpit: no auth, no TLS locally
        smtp.send_message(msg)


def _deliver_sync(ctx: ResearchContext, subject: str, markdown_body: str) -> str:
    s = ctx.settings
    outbox = Path(s.delivery_dir)
    outbox.mkdir(parents=True, exist_ok=True)
    key = idempotency_key(ctx.run_id, subject, markdown_body)
    if already_delivered(outbox, key):
        return f"ALREADY_DELIVERED (key={key}); not sent again."
    if s.smtp_host:
        _send_smtp(s.smtp_host, s.smtp_port, s.delivery_recipient, subject, markdown_body)
        channel = f"smtp://{s.smtp_host}:{s.smtp_port}"
    else:
        (outbox / f"{key}.md").write_text(f"# {subject}\n\n{markdown_body}", encoding="utf-8")
        channel = f"file://{outbox / (key + '.md')}"
    # Record only after a successful send. A crash between send and record can
    # still duplicate; exactly-once needs the provider to accept the key too.
    with _ledger(outbox).open("a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, "run_id": ctx.run_id, "subject": subject}) + "\n")
    return f"DELIVERED to {s.delivery_recipient} via {channel} (key={key})"


async def deliver(ctx: ResearchContext, subject: str, markdown_body: str) -> str:
    return await asyncio.to_thread(_deliver_sync, ctx, subject, markdown_body)


@function_tool(needs_approval=True)
async def deliver_report(
    ctx: RunContextWrapper[ResearchContext], subject: str, markdown_body: str
) -> str:
    """Deliver the final report to the configured recipient. Requires human approval.

    Args:
        subject: A short subject line.
        markdown_body: The full report in Markdown.
    """
    if not ctx.context.may_use_tool("deliver_report"):
        return ctx.context.denied("deliver_report")
    return await deliver(ctx.context, subject, markdown_body)
