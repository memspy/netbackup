import asyncio

import asyncssh
from loguru import logger
from scrapli import AsyncScrapli
from scrapli.exceptions import ScrapliException

from netbackup.config import Device


class CollectError(Exception):
    pass


def _connection_args(device: Device, strict_host_key: bool) -> dict:
    timeout = device.timeout or 30.0
    args = {
        "host": device.host,
        "port": device.port,
        "platform": device.platform,
        "transport": "asyncssh",
        "auth_username": device.username,
        "auth_password": device.password.get_secret_value(),
        "auth_strict_key": strict_host_key,
        "timeout_socket": timeout,
        "timeout_transport": timeout * 2,
        "timeout_ops": timeout * 2,
    }
    if device.secret is not None:
        args["auth_secondary"] = device.secret.get_secret_value()
    return args


async def fetch_config(
    device: Device,
    *,
    retries: int,
    retry_delay: float,
    strict_host_key: bool,
) -> str:
    args = _connection_args(device, strict_host_key)
    last_error = "unknown error"
    for attempt in range(retries + 1):
        try:
            async with AsyncScrapli(**args) as connection:
                response = await connection.send_command(device.command)
        except (ScrapliException, asyncssh.Error, OSError, TimeoutError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
        else:
            if not response.failed:
                return response.result
            last_error = "device rejected the command"
        if attempt < retries:
            logger.warning(
                "{}: attempt {}/{} failed ({}), retrying",
                device.name,
                attempt + 1,
                retries + 1,
                last_error,
            )
            await asyncio.sleep(retry_delay)
    raise CollectError(last_error)
