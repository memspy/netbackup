import os
import re
from pathlib import Path
from typing import Any, Literal, Self
from zoneinfo import ZoneInfo

import yaml
from apscheduler.triggers.cron import CronTrigger
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)

Platform = Literal["cisco_iosxe", "cisco_nxos", "cisco_iosxr", "arista_eos", "juniper_junos"]

DEFAULT_COMMANDS: dict[str, str] = {
    "cisco_iosxe": "show running-config",
    "cisco_nxos": "show running-config",
    "cisco_iosxr": "show running-config",
    "arista_eos": "show running-config",
    "juniper_junos": "show configuration | display set",
}

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


class ConfigError(Exception):
    pass


def _substitute(match: re.Match[str]) -> str:
    name, default = match.group(1), match.group(2)
    resolved = os.environ.get(name) or default
    if resolved is None:
        raise ConfigError(f"environment variable {name} is not set")
    return resolved


def _expand(value: Any) -> Any:
    if isinstance(value, str):
        return _ENV_PATTERN.sub(_substitute, value)
    if isinstance(value, dict):
        return {key: _expand(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_expand(item) for item in value]
    return value


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str | None = None
    password: SecretStr | None = None
    secret: SecretStr | None = None

    @field_validator("username", "password", "secret", mode="before")
    @classmethod
    def _blank_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class Defaults(Credentials):
    port: int = Field(22, ge=1, le=65535)


class Device(Credentials):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", max_length=64)
    host: str
    platform: Platform
    port: int | None = Field(None, ge=1, le=65535)
    command: str | None = None
    timeout: float | None = Field(None, gt=0)


class GitConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: Path = Path("data/repo")
    author_name: str = "netbackup"
    author_email: str = "netbackup@localhost"


class ScheduleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cron: str = "0 */6 * * *"
    timezone: str = "UTC"
    run_on_start: bool = True

    @field_validator("cron")
    @classmethod
    def _valid_cron(cls, value: str) -> str:
        CronTrigger.from_crontab(value)
        return value

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (KeyError, ValueError) as exc:
            raise ValueError(f"unknown timezone: {value}") from exc
        return value


class TelegramConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: SecretStr
    admin_ids: list[int] = Field(min_length=1)
    inline_limit: int = Field(3000, ge=200, le=3500)


class CollectorConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concurrency: int = Field(10, ge=1)
    timeout: float = Field(30.0, gt=0)
    retries: int = Field(2, ge=0)
    retry_delay: float = Field(5.0, ge=0)
    strict_host_key: bool = False


class LoggingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    file: Path | None = None


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    git: GitConfig = GitConfig()
    schedule: ScheduleConfig = ScheduleConfig()
    telegram: TelegramConfig
    collector: CollectorConfig = CollectorConfig()
    defaults: Defaults = Defaults()
    logging: LoggingConfig = LoggingConfig()
    devices: list[Device] = Field(min_length=1)

    @model_validator(mode="after")
    def _resolve_devices(self) -> Self:
        seen: set[str] = set()
        for device in self.devices:
            if device.name in seen:
                raise ValueError(f"duplicate device name: {device.name}")
            seen.add(device.name)
            device.username = device.username or self.defaults.username
            device.password = device.password or self.defaults.password
            device.secret = device.secret or self.defaults.secret
            device.port = device.port or self.defaults.port
            device.command = device.command or DEFAULT_COMMANDS[device.platform]
            device.timeout = device.timeout or self.collector.timeout
            if device.username is None or device.password is None:
                raise ValueError(f"device {device.name}: username and password are required")
        return self


def load_settings(path: Path) -> Settings:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: top-level element must be a mapping")
    try:
        return Settings.model_validate(_expand(raw))
    except ValidationError as exc:
        raise ConfigError(str(exc)) from exc
