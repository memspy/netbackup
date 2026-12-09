import re

_NOISE = tuple(
    re.compile(pattern)
    for pattern in (
        r"Building configuration\.\.\.",
        r"Current configuration\s*:\s*\d+ bytes",
        r"Using \d+ out of \d+ bytes",
        r"\s*!+\s*(Last configuration change|NVRAM config last updated"
        r"|No configuration change since|Time:|Command:|Running configuration last done at)",
        r"ntp clock-period \d+",
        r"## Last (commit|changed):",
        r"[A-Z][a-z]{2} [A-Z][a-z]{2}\s+\d+ \d\d:\d\d:\d\d(\.\d+)? \S+$",
    )
)


def normalize(raw: str) -> str:
    lines: list[str] = []
    for line in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = line.rstrip()
        if any(pattern.match(line) for pattern in _NOISE):
            continue
        lines.append(line)
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines) + "\n" if lines else ""
