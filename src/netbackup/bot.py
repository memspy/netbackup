import html
from collections.abc import Sequence

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from netbackup.notifier import Notifier
from netbackup.report import run_summary, status_report
from netbackup.service import BackupService

HELP = (
    "/status - result of the last run per device\n"
    "/backup [device ...] - run a backup now, all devices if none are given"
)


def build_router(
    service: BackupService,
    notifier: Notifier,
    admin_ids: Sequence[int],
) -> Router:
    router = Router()
    router.message.filter(F.from_user.id.in_(set(admin_ids)))

    @router.message(Command("start", "help"))
    async def help_command(message: Message) -> None:
        await message.answer(HELP)

    @router.message(Command("status"))
    async def status_command(message: Message) -> None:
        report = status_report(service.device_names, service.latest, service.last_run)
        await notifier.send(message.chat.id, report)

    @router.message(Command("backup"))
    async def backup_command(message: Message, command: CommandObject) -> None:
        names = command.args.split() if command.args else None
        if names:
            unknown = [name for name in names if name not in service.device_names]
            if unknown:
                await message.answer("Unknown devices: " + html.escape(", ".join(unknown)))
                return
        if service.busy:
            await message.answer("A backup run is already in progress")
            return
        await message.answer("Backup started")
        outcomes = await service.run(names)
        await notifier.send(message.chat.id, run_summary(outcomes))

    return router
