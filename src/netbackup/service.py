import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime

from git import GitCommandError
from loguru import logger

from netbackup.collector import CollectError, fetch_config
from netbackup.config import Device, Settings
from netbackup.facts import extract_hostname
from netbackup.models import Outcome, Status
from netbackup.normalize import normalize
from netbackup.notifier import Notifier
from netbackup.repository import ConfigRepository
from netbackup.report import change_report, run_notice


class BackupService:
    def __init__(
        self,
        settings: Settings,
        repository: ConfigRepository,
        notifier: Notifier,
    ) -> None:
        self._settings = settings
        self._repository = repository
        self._notifier = notifier
        self._devices = {device.name: device for device in settings.devices}
        self._semaphore = asyncio.Semaphore(settings.collector.concurrency)
        self._run_lock = asyncio.Lock()
        self._failing: set[str] = set()
        self._latest: dict[str, Outcome] = {}
        self._last_run: datetime | None = None

    @property
    def device_names(self) -> list[str]:
        return list(self._devices)

    @property
    def busy(self) -> bool:
        return self._run_lock.locked()

    @property
    def latest(self) -> dict[str, Outcome]:
        return dict(self._latest)

    @property
    def last_run(self) -> datetime | None:
        return self._last_run

    async def run_scheduled(self) -> None:
        if self.busy:
            logger.warning("previous backup run is still active, skipping")
            return
        await self.run()

    async def run(self, names: Sequence[str] | None = None) -> list[Outcome]:
        selected = self._select(names)
        async with self._run_lock:
            logger.info("backup run started for {} devices", len(selected))
            outcomes = list(await asyncio.gather(*(self._backup(d) for d in selected)))
            await self._publish(outcomes)
            logger.info("backup run finished")
        return outcomes

    def _select(self, names: Sequence[str] | None) -> list[Device]:
        if not names:
            return list(self._devices.values())
        missing = [name for name in names if name not in self._devices]
        if missing:
            raise ValueError(f"unknown devices: {', '.join(missing)}")
        return [self._devices[name] for name in dict.fromkeys(names)]

    async def _backup(self, device: Device) -> Outcome:
        collector = self._settings.collector
        async with self._semaphore:
            try:
                raw = await fetch_config(
                    device,
                    retries=collector.retries,
                    retry_delay=collector.retry_delay,
                    strict_host_key=collector.strict_host_key,
                )
            except CollectError as exc:
                logger.error("{}: collection failed: {}", device.name, exc)
                return Outcome(device.name, Status.FAILED, error=str(exc))

        text = normalize(raw)
        if not text:
            logger.error("{}: device returned an empty configuration", device.name)
            return Outcome(
                device.name, Status.FAILED, error="device returned an empty configuration"
            )

        try:
            saved = await asyncio.to_thread(self._repository.save, device.name, text)
        except (GitCommandError, OSError) as exc:
            logger.error("{}: repository error: {}", device.name, exc)
            return Outcome(device.name, Status.FAILED, error=f"repository error: {exc}")

        if not saved.changed:
            logger.info("{}: unchanged", device.name)
            return Outcome(device.name, Status.UNCHANGED, lines=text.count("\n"))

        hostname = await asyncio.to_thread(extract_hostname, text)
        status = Status.INITIAL if saved.initial else Status.CHANGED
        logger.info("{}: {} (commit {})", device.name, status.value, saved.commit)
        return Outcome(
            device.name,
            status,
            commit=saved.commit,
            diff=saved.diff,
            added=saved.added,
            removed=saved.removed,
            lines=text.count("\n"),
            hostname=hostname,
        )

    async def _publish(self, outcomes: Sequence[Outcome]) -> None:
        self._last_run = datetime.now(UTC)
        newly_failed: list[Outcome] = []
        recovered: list[Outcome] = []
        for outcome in outcomes:
            self._latest[outcome.device] = outcome
            if outcome.status is Status.FAILED:
                if outcome.device not in self._failing:
                    newly_failed.append(outcome)
                self._failing.add(outcome.device)
            elif outcome.device in self._failing:
                self._failing.discard(outcome.device)
                recovered.append(outcome)

        limit = self._settings.telegram.inline_limit
        reports = [change_report(o, limit) for o in outcomes if o.status is Status.CHANGED]
        notice = run_notice(
            [o for o in outcomes if o.status is Status.INITIAL],
            newly_failed,
            recovered,
        )
        if notice is not None:
            reports.append(notice)
        await self._notifier.broadcast(reports)
