"""
main.py — Точка входу: зчитує токен та запускає BotManager.
"""

import os
import logging

from dotenv import load_dotenv
from bot import BotManager

load_dotenv()

logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    level=logging.INFO,
)


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise EnvironmentError(
            "Змінна середовища TELEGRAM_BOT_TOKEN не задана.\n"
            "Скопіюйте .env.example → .env і вставте ваш токен."
        )
    BotManager(token=token, db_path="bot_data.db").run()


if __name__ == "__main__":
    main()
