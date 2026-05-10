"""
engine.py — Клас Engine, що керує логікою проведення тесту.
"""

import asyncio
import time
import logging
from typing import Optional, Callable, Awaitable

from .models import ItemCollection, Item
from .statistics import Statistics

logger = logging.getLogger(__name__)


class Engine:
    """Керує проходженням тесту: питання, перевірка відповідей, таймер."""

    def __init__(self, collection: ItemCollection):
        self.collection = collection
        self.statistics = Statistics(total_questions=len(collection))
        self.current_index: int = 0
        self.is_active: bool = False
        self._start_time: Optional[float] = None
        self._timer_task: Optional[asyncio.Task] = None

    # ------------------------------------------------------------------ #
    #  Публічне API                                                        #
    # ------------------------------------------------------------------ #

    def start_test(self) -> None:
        """Починає тест: перемішує питання і скидає стан."""
        self.collection.shuffle()
        self.current_index = 0
        self.is_active = True
        self._start_time = time.monotonic()
        self.statistics = Statistics(total_questions=len(self.collection))

    def next_question(self) -> Optional[Item]:
        """Повертає наступне питання або None якщо питання скінчились."""
        if not self.is_active:
            return None
        if self.current_index < len(self.collection):
            item = self.collection.get_item(self.current_index)
            self.current_index += 1
            return item
        return None

    def check_answer(self, item: Item, user_answer: int) -> bool:
        """Перевіряє відповідь та записує у статистику."""
        return self.statistics.record_answer(
            question=item.question,
            user_answer=user_answer,
            correct_answer=item.answer,
            options=item.options,
        )

    def shuffle_items(self) -> None:
        """Додаткове перемішування (якщо треба)."""
        self.collection.shuffle()

    def is_finished(self) -> bool:
        """Чи відповіли на всі питання?"""
        return self.current_index >= len(self.collection)

    def get_remaining_seconds(self) -> int:
        """Скільки секунд залишилось до кінця тесту."""
        if self._start_time is None:
            return self.collection.time_limit
        elapsed = time.monotonic() - self._start_time
        remaining = self.collection.time_limit - int(elapsed)
        return max(0, remaining)

    def stop(self) -> None:
        """Зупиняє тест і скасовує таймер."""
        self.is_active = False
        if self._timer_task and not self._timer_task.done():
            self._timer_task.cancel()

    # ------------------------------------------------------------------ #
    #  Таймер                                                              #
    # ------------------------------------------------------------------ #

    async def run_timer(self, on_timeout: Callable[[], Awaitable[None]]) -> None:
        """
        Асинхронний таймер: чекає time_limit секунд і викликає on_timeout.
        Повинен запускатись як asyncio.Task.
        """
        try:
            await asyncio.sleep(self.collection.time_limit)
            if self.is_active:
                logger.info("Timer expired, calling on_timeout")
                self.is_active = False
                await on_timeout()
        except asyncio.CancelledError:
            logger.debug("Timer task cancelled")

    def start_timer(self, on_timeout: Callable[[], Awaitable[None]]) -> asyncio.Task:
        """Запускає таймер як asyncio.Task і повертає його."""
        self._timer_task = asyncio.create_task(self.run_timer(on_timeout))
        return self._timer_task
