import asyncio
from collections.abc import Iterable, Sequence

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import BufferedInputFile
from loguru import logger

from netbackup.report import Report


class Notifier:
    def __init__(self, bot: Bot, admin_ids: Sequence[int]) -> None:
        self._bot = bot
        self._admin_ids = tuple(admin_ids)

    async def broadcast(self, reports: Iterable[Report]) -> None:
        for report in reports:
            for chat_id in self._admin_ids:
                await self.send(chat_id, report)

    async def send(self, chat_id: int, report: Report) -> None:
        for _ in range(2):
            try:
                await self._deliver(chat_id, report)
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after)
            except TelegramAPIError as exc:
                logger.error("telegram delivery to {} failed: {}", chat_id, exc)
                return
            else:
                return

    async def _deliver(self, chat_id: int, report: Report) -> None:
        if report.attachment is not None and report.attachment_name is not None:
            document = BufferedInputFile(report.attachment, filename=report.attachment_name)
            await self._bot.send_document(chat_id, document, caption=report.text)
        else:
            await self._bot.send_message(chat_id, report.text)
