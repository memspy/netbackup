from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from netbackup.config import ScheduleConfig
from netbackup.service import BackupService


def build_scheduler(schedule: ScheduleConfig, service: BackupService) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=schedule.timezone)
    scheduler.add_job(
        service.run_scheduled,
        CronTrigger.from_crontab(schedule.cron, timezone=schedule.timezone),
        id="backup",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300,
    )
    return scheduler
