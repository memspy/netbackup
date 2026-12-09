import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from netbackup.bot import build_router
from netbackup.config import Settings
from netbackup.models import Outcome
from netbackup.notifier import Notifier
from netbackup.repository import ConfigRepository
from netbackup.scheduler import build_scheduler
from netbackup.service import BackupService


def _create_bot(settings: Settings) -> Bot:
    return Bot(
        token=settings.telegram.token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def _create_service(settings: Settings, bot: Bot) -> tuple[BackupService, Notifier]:
    repository = ConfigRepository(
        settings.git.path,
        settings.git.author_name,
        settings.git.author_email,
    )
    notifier = Notifier(bot, settings.telegram.admin_ids)
    return BackupService(settings, repository, notifier), notifier


async def serve(settings: Settings) -> None:
    bot = _create_bot(settings)
    service, notifier = _create_service(settings, bot)
    dispatcher = Dispatcher()
    dispatcher.include_router(build_router(service, notifier, settings.telegram.admin_ids))
    scheduler = build_scheduler(settings.schedule, service)
    scheduler.start()
    startup_run = None
    if settings.schedule.run_on_start:
        startup_run = asyncio.create_task(service.run_scheduled())
    try:
        await dispatcher.start_polling(
            bot, allowed_updates=dispatcher.resolve_used_update_types()
        )
    finally:
        scheduler.shutdown(wait=False)
        if startup_run is not None:
            startup_run.cancel()
        await bot.session.close()


async def run_once(settings: Settings, devices: list[str]) -> list[Outcome]:
    bot = _create_bot(settings)
    try:
        service, _ = _create_service(settings, bot)
        return await service.run(devices or None)
    finally:
        await bot.session.close()
