"""
bot_manager.py — Клас BotManager (диригент): координує всю роботу бота.
"""

import os
import asyncio
import logging
from typing import Dict, Optional, Any

import yaml
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

from .models import ItemCollection
from .engine import Engine
from .database import Database

logger = logging.getLogger(__name__)

TESTS_DIR = "tests"


# =========================================================================== #
#  Допоміжна структура сесії                                                   #
# =========================================================================== #

def _empty_session() -> Dict[str, Any]:
    return {
        "engine": None,
        "current_item": None,
        "test_name": None,
        "test_id": None,
        "timer_task": None,
        "user_id": None,
    }


# =========================================================================== #
#  BotManager                                                                  #
# =========================================================================== #

class BotManager:
    """
    Диригент: приймає повідомлення/колбеки, керує сесіями,
    запускає тести та зберігає результати в SQLite.
    """

    def __init__(self, token: str, db_path: str = "bot_data.db"):
        self.token = token
        self.db = Database(db_path)
        # chat_id (int) → session dict
        self.sessions: Dict[int, Dict[str, Any]] = {}
        # test_name → yaml_path (завантажується динамічно)
        self.available_tests: Dict[str, str] = {}
        self._reload_tests()

    # ------------------------------------------------------------------ #
    #  Виявлення тестів                                                   #
    # ------------------------------------------------------------------ #

    def _reload_tests(self) -> None:
        """Сканує папку tests/ і оновлює словник available_tests."""
        self.available_tests = {}
        if not os.path.isdir(TESTS_DIR):
            logger.warning("Tests directory '%s' not found", TESTS_DIR)
            return
        for fname in sorted(os.listdir(TESTS_DIR)):
            if not (fname.endswith(".yaml") or fname.endswith(".yml")):
                continue
            path = os.path.join(TESTS_DIR, fname)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                self.available_tests[data["test_name"]] = path
            except Exception as exc:
                logger.error("Cannot load test '%s': %s", fname, exc)
        logger.info("Loaded %d test(s)", len(self.available_tests))

    # ------------------------------------------------------------------ #
    #  Сесії                                                              #
    # ------------------------------------------------------------------ #

    def _session(self, chat_id: int) -> Dict[str, Any]:
        if chat_id not in self.sessions:
            self.sessions[chat_id] = _empty_session()
        return self.sessions[chat_id]

    def _cancel_timer(self, chat_id: int) -> None:
        sess = self.sessions.get(chat_id)
        if sess and sess.get("timer_task"):
            task: asyncio.Task = sess["timer_task"]
            if not task.done():
                task.cancel()

    # ------------------------------------------------------------------ #
    #  Команди                                                            #
    # ------------------------------------------------------------------ #

    async def cmd_start(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        """/start — вітання та головне меню."""
        user = update.effective_user
        chat_id = update.effective_chat.id

        user_id = self.db.get_or_create_user(
            str(chat_id), user.username or user.first_name or "—"
        )
        self._session(chat_id)["user_id"] = user_id

        kb = [
            [InlineKeyboardButton("📝 Вибрати тест", callback_data="menu:choose")],
            [InlineKeyboardButton("📊 Мої результати", callback_data="menu:results")],
        ]
        await update.message.reply_text(
            f"👋 Привіт, *{user.first_name}*\\!\n\n"
            "Я бот для перевірки знань\\. Оберіть дію нижче або скористайтесь командами:\n"
            "`/choose_test` — вибрати тест\n"
            "`/results` — переглянути результати",
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode="MarkdownV2",
        )

    async def cmd_choose_test(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        """/choose_test — показати список тестів."""
        self._reload_tests()
        if not self.available_tests:
            await update.message.reply_text("❌ Тести не знайдено у папці `tests/`.")
            return
        kb = self._test_list_keyboard()
        await update.message.reply_text("📚 Оберіть тест:", reply_markup=kb)

    async def cmd_results(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        """/results — показати історію результатів."""
        chat_id = str(update.effective_chat.id)
        text = self._build_results_text(chat_id)
        await update.message.reply_text(text, parse_mode="Markdown")

    # ------------------------------------------------------------------ #
    #  Callback-обробник (всі кнопки)                                     #
    # ------------------------------------------------------------------ #

    async def on_callback(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        """Центральний обробник inline-кнопок."""
        query = update.callback_query
        await query.answer()

        chat_id = update.effective_chat.id
        user = update.effective_user
        data: str = query.data

        # -- Головне меню --------------------------------------------------
        if data == "menu:choose":
            self._reload_tests()
            if not self.available_tests:
                await query.edit_message_text("❌ Тести не знайдено.")
                return
            await query.edit_message_text(
                "📚 Оберіть тест:", reply_markup=self._test_list_keyboard()
            )
            return

        if data == "menu:results":
            text = self._build_results_text(str(chat_id))
            kb = [[InlineKeyboardButton("🏠 Головне меню", callback_data="menu:main")]]
            await query.edit_message_text(
                text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb)
            )
            return

        if data == "menu:main":
            kb = [
                [InlineKeyboardButton("📝 Вибрати тест", callback_data="menu:choose")],
                [InlineKeyboardButton("📊 Мої результати", callback_data="menu:results")],
            ]
            await query.edit_message_text(
                "Оберіть дію:", reply_markup=InlineKeyboardMarkup(kb)
            )
            return

        # -- Старт тесту ---------------------------------------------------
        if data.startswith("test:"):
            test_name = data[5:]
            user_id = self.db.get_or_create_user(
                str(chat_id), user.username or user.first_name or "—"
            )
            self._session(chat_id)["user_id"] = user_id
            await self._start_test(chat_id, test_name, query, ctx)
            return

        # -- Відповідь на питання ------------------------------------------
        if data.startswith("ans:"):
            await self._process_answer(chat_id, int(data[4:]), query, ctx)
            return

        # -- Помилки -------------------------------------------------------
        if data == "show_mistakes":
            sess = self._session(chat_id)
            eng: Engine = sess.get("engine")
            if eng:
                text = eng.statistics.get_mistakes()
                kb = [[InlineKeyboardButton("🔄 Пройти ще раз", callback_data="menu:choose")]]
                await query.edit_message_text(
                    text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb)
                )
            return

    # ------------------------------------------------------------------ #
    #  Запуск тесту                                                       #
    # ------------------------------------------------------------------ #

    async def _start_test(
        self, chat_id: int, test_name: str, query, ctx: ContextTypes.DEFAULT_TYPE
    ) -> None:
        if test_name not in self.available_tests:
            await query.edit_message_text("❌ Тест не знайдено.")
            return

        # Зупиняємо попередній тест (якщо є)
        self._cancel_timer(chat_id)
        sess = self._session(chat_id)
        if sess["engine"]:
            sess["engine"].stop()

        # Завантажуємо тест
        collection = ItemCollection(self.available_tests[test_name])
        engine = Engine(collection)
        engine.start_test()

        test_id = self.db.get_or_create_test(collection.test_name, collection.time_limit)

        sess["engine"] = engine
        sess["test_name"] = test_name
        sess["test_id"] = test_id
        sess["current_item"] = None

        total = len(collection)
        mins, secs = divmod(collection.time_limit, 60)

        await query.edit_message_text(
            f"🚀 *{collection.test_name}*\n\n"
            f"📊 Питань: {total}\n"
            f"⏱ Час: {mins:02d}:{secs:02d}\n\n"
            "Питання перемішані\\. Бажаємо успіху\\! 🍀",
            parse_mode="MarkdownV2",
        )

        # Запускаємо таймер
        async def on_timeout():
            await self.end_test(chat_id, ctx, timeout=True)

        sess["timer_task"] = engine.start_timer(on_timeout)

        # Перше питання
        await self.send_question(chat_id, ctx)

    # ------------------------------------------------------------------ #
    #  Надсилання питання                                                 #
    # ------------------------------------------------------------------ #

    async def send_question(
        self, chat_id: int, ctx: ContextTypes.DEFAULT_TYPE
    ) -> None:
        sess = self._session(chat_id)
        engine: Engine = sess.get("engine")
        if not engine or not engine.is_active:
            return

        item = engine.next_question()
        if item is None:
            await self.end_test(chat_id, ctx)
            return

        sess["current_item"] = item

        total = len(engine.collection)
        num = engine.current_index  # вже збільшений після next_question
        remaining = engine.get_remaining_seconds()
        mins, secs = divmod(remaining, 60)

        # Кнопки відповідей
        kb = [
            [InlineKeyboardButton(
                f"{chr(65 + i)}. {opt}",
                callback_data=f"ans:{i}",
            )]
            for i, opt in enumerate(item.options)
        ]

        text = (
            f"❓ *Питання {num}/{total}*\n"
            f"⏱ Залишилось: `{mins:02d}:{secs:02d}`\n\n"
            f"{item.question}"
        )

        # Медіа-вміст (якщо є)
        if item.image:
            try:
                await ctx.bot.send_photo(
                    chat_id=chat_id,
                    photo=item.image,
                    caption=text,
                    reply_markup=InlineKeyboardMarkup(kb),
                    parse_mode="Markdown",
                )
                return
            except Exception as exc:
                logger.warning("Cannot send photo: %s", exc)

        if item.audio:
            try:
                await ctx.bot.send_audio(
                    chat_id=chat_id,
                    audio=item.audio,
                    caption=text,
                    reply_markup=InlineKeyboardMarkup(kb),
                    parse_mode="Markdown",
                )
                return
            except Exception as exc:
                logger.warning("Cannot send audio: %s", exc)

        await ctx.bot.send_message(
            chat_id=chat_id,
            text=text,
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode="Markdown",
        )

    # ------------------------------------------------------------------ #
    #  Обробка відповіді                                                  #
    # ------------------------------------------------------------------ #

    async def _process_answer(
        self,
        chat_id: int,
        user_answer: int,
        query,
        ctx: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        sess = self._session(chat_id)
        engine: Engine = sess.get("engine")
        item = sess.get("current_item")

        if not engine or not engine.is_active or item is None:
            await query.edit_message_text("❌ Тест не активний. Натисніть /start.")
            return

        is_correct = engine.check_answer(item, user_answer)

        correct_opt = item.options[item.answer]
        user_opt = item.options[user_answer]

        if is_correct:
            feedback = f"✅ *Правильно!*\n_{correct_opt}_"
        else:
            feedback = (
                f"❌ *Неправильно*\n"
                f"Ваша відповідь: {user_opt}\n"
                f"✅ Правильна: _{correct_opt}_"
            )

        original = query.message.text or ""
        await query.edit_message_text(
            f"{original}\n\n{feedback}",
            parse_mode="Markdown",
            reply_markup=None,
        )

        await asyncio.sleep(1.2)
        await self.send_question(chat_id, ctx)

    # ------------------------------------------------------------------ #
    #  Завершення тесту                                                   #
    # ------------------------------------------------------------------ #

    async def end_test(
        self, chat_id: int, ctx: ContextTypes.DEFAULT_TYPE, timeout: bool = False
    ) -> None:
        sess = self._session(chat_id)
        engine: Engine = sess.get("engine")
        if not engine:
            return

        engine.stop()
        self._cancel_timer(chat_id)

        stats = engine.statistics
        score = stats.calculate_score()
        report = stats.generate_report()

        # Зберігаємо результат у БД
        user_id = sess.get("user_id") or self.db.get_or_create_user(str(chat_id), "")
        test_id = sess.get("test_id") or self.db.get_or_create_test(
            sess.get("test_name", "Unknown"), engine.collection.time_limit
        )
        self.db.save_result(user_id, test_id, score)

        # Перевіряємо рекорд
        best = self.db.get_user_best(str(chat_id), engine.collection.test_name)
        best_line = f"\n🥇 Ваш рекорд: {best:.1f}%" if best is not None else ""

        timeout_note = "\n\n⏰ *Час вийшов — тест завершено автоматично!*" if timeout else ""

        kb = [
            [InlineKeyboardButton("❌ Мої помилки", callback_data="show_mistakes")],
            [InlineKeyboardButton("🔄 Пройти знову", callback_data="menu:choose")],
            [InlineKeyboardButton("📊 Всі результати", callback_data="menu:results")],
        ]

        await ctx.bot.send_message(
            chat_id=chat_id,
            text=f"{report}{best_line}{timeout_note}",
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode="Markdown",
        )

        # Очищаємо сесію (крім user_id)
        uid = sess["user_id"]
        self.sessions[chat_id] = _empty_session()
        self.sessions[chat_id]["user_id"] = uid

    # ------------------------------------------------------------------ #
    #  Допоміжні методи UI                                                #
    # ------------------------------------------------------------------ #

    def _test_list_keyboard(self) -> InlineKeyboardMarkup:
        kb = [
            [InlineKeyboardButton(f"📋 {name}", callback_data=f"test:{name}")]
            for name in self.available_tests
        ]
        return InlineKeyboardMarkup(kb)

    def _build_results_text(self, chat_id: str) -> str:
        results = self.db.get_user_results(chat_id)
        if not results:
            return "📭 У вас ще немає результатів. Пройдіть хоча б один тест!"
        lines = ["📊 *Ваша історія результатів:*\n"]
        for r in results:
            score = r["score_percent"]
            em = "🏆" if score >= 90 else "👍" if score >= 70 else "😊" if score >= 50 else "📚"
            date = r["completed_at"][:10]
            lines.append(f"{em} *{r['test_name']}*")
            lines.append(f"   Результат: {score:.1f}%  |  {date}\n")
        return "\n".join(lines)

    # ------------------------------------------------------------------ #
    #  Запуск додатку                                                     #
    # ------------------------------------------------------------------ #

    def run(self) -> None:
        """Будує Application і запускає polling."""
        app = (
            Application.builder()
            .token(self.token)
            .build()
        )

        # Команди
        app.add_handler(CommandHandler("start", self.cmd_start))
        app.add_handler(CommandHandler("choose_test", self.cmd_choose_test))
        app.add_handler(CommandHandler("results", self.cmd_results))

        # Кнопки
        app.add_handler(CallbackQueryHandler(self.on_callback))

        logger.info("BotManager: polling started")
        app.run_polling(allowed_updates=Update.ALL_TYPES)