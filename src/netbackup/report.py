import html
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from netbackup.models import Outcome, Status


@dataclass(frozen=True, slots=True)
class Report:
    text: str
    attachment_name: str | None = None
    attachment: bytes | None = None


def _hunks(diff: str) -> str:
    lines = diff.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("@@"):
            return "\n".join(lines[index:])
    return diff


def _limited(lines: Sequence[str], budget: int = 3800) -> str:
    kept: list[str] = []
    size = 0
    for index, line in enumerate(lines):
        if size + len(line) + 1 > budget:
            kept.append(f"... and {len(lines) - index} more lines")
            break
        kept.append(line)
        size += len(line) + 1
    return "\n".join(kept)


def _title(outcome: Outcome) -> str:
    title = f"<b>{html.escape(outcome.device)}</b>"
    if outcome.hostname and outcome.hostname != outcome.device:
        title += f" ({html.escape(outcome.hostname[:64])})"
    return title


def change_report(outcome: Outcome, inline_limit: int) -> Report:
    header = (
        f"{_title(outcome)}: configuration changed\n"
        f"commit <code>{outcome.commit}</code>, +{outcome.added} / -{outcome.removed} lines"
    )
    body = html.escape(_hunks(outcome.diff))
    if len(body) <= inline_limit:
        return Report(f'{header}\n<pre><code class="language-diff">{body}</code></pre>')
    return Report(
        header,
        attachment_name=f"{outcome.device}-{outcome.commit}.diff",
        attachment=outcome.diff.encode("utf-8"),
    )


def run_notice(
    initial: Sequence[Outcome],
    failed: Sequence[Outcome],
    recovered: Sequence[Outcome],
) -> Report | None:
    lines: list[str] = []
    if initial:
        names = ", ".join(html.escape(o.device) for o in initial)
        lines += ["<b>Initial backup saved</b>", names]
    if failed:
        lines.append("<b>Backup failed</b>")
        lines += [
            f"{html.escape(o.device)}: {html.escape((o.error or 'unknown error')[:200])}"
            for o in failed
        ]
    if recovered:
        names = ", ".join(html.escape(o.device) for o in recovered)
        lines += ["<b>Backup recovered</b>", names]
    if not lines:
        return None
    return Report(_limited(lines))


def run_summary(outcomes: Sequence[Outcome]) -> Report:
    counts = {status: 0 for status in Status}
    for outcome in outcomes:
        counts[outcome.status] += 1
    lines = [
        f"<b>Backup finished</b>: {len(outcomes)} devices, "
        f"{counts[Status.CHANGED]} changed, {counts[Status.INITIAL]} initial, "
        f"{counts[Status.UNCHANGED]} unchanged, {counts[Status.FAILED]} failed"
    ]
    lines += [
        f"{html.escape(o.device)}: {html.escape((o.error or '')[:200])}"
        for o in outcomes
        if o.status is Status.FAILED
    ]
    return Report(_limited(lines))


def status_report(
    device_names: Sequence[str],
    latest: dict[str, Outcome],
    last_run: datetime | None,
) -> Report:
    stamp = last_run.strftime("%Y-%m-%d %H:%M:%S UTC") if last_run else "never"
    lines = [f"<b>Last run</b>: {stamp}"]
    for name in device_names:
        outcome = latest.get(name)
        if outcome is None:
            state = "pending"
        elif outcome.status is Status.FAILED:
            state = f"FAILED ({html.escape((outcome.error or '')[:120])})"
        else:
            state = outcome.status.value
        lines.append(f"{html.escape(name)}: {state}")
    return Report(_limited(lines))
