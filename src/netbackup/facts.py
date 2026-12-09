from loguru import logger
from ttp import ttp

_TEMPLATE = """
<group name="cli">
hostname {{ hostname }}
</group>
<group name="junos">
set system host-name {{ hostname }}
</group>
"""


def extract_hostname(config: str) -> str | None:
    try:
        parser = ttp(data=config, template=_TEMPLATE)
        parser.parse()
        data = parser.result(format="raw")[0][0]
    except Exception as exc:
        logger.debug("ttp parsing failed: {}", exc)
        return None
    for key in ("cli", "junos"):
        entry = data.get(key)
        if isinstance(entry, list) and entry:
            entry = entry[0]
        if isinstance(entry, dict) and entry.get("hostname"):
            return str(entry["hostname"])
    return None
