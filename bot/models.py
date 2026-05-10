"""
models.py — Класи Item та ItemCollection для роботи з питаннями тесту.
"""

import random
import yaml
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Item:
    """Окреме питання тесту."""
    id: int
    question: str
    options: List[str]
    answer: int          # 0-індексована позиція правильної відповіді
    image: Optional[str] = None
    audio: Optional[str] = None
    video: Optional[str] = None

    def get_correct_option(self) -> str:
        """Повертає текст правильної відповіді."""
        return self.options[self.answer]


class ItemCollection:
    """Колекція питань, завантажена з YAML-файлу."""

    def __init__(self, yaml_path: str):
        self.test_name: str = ""
        self.time_limit: int = 0
        self.items: List[Item] = []
        self.load_yaml(yaml_path)

    def load_yaml(self, yaml_path: str) -> None:
        """Завантажує питання з YAML-файлу."""
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        self.test_name = data["test_name"]
        self.time_limit = data["time_limit"]

        for q in data["questions"]:
            # У YAML відповідь 1-індексована → конвертуємо в 0-індексовану
            item = Item(
                id=q["id"],
                question=q["question"],
                options=list(q["options"]),
                answer=int(q["answer"]) - 1,
                image=q.get("image"),
                audio=q.get("audio"),
                video=q.get("video"),
            )
            self.items.append(item)

    def get_item(self, index: int) -> Item:
        """Повертає питання за індексом."""
        return self.items[index]

    def shuffle(self) -> None:
        """Перемішує питання та варіанти відповідей, зберігаючи правильний індекс."""
        random.shuffle(self.items)
        for item in self.items:
            # Зберігаємо прапорець «правильна» для кожного варіанту
            tagged = [(opt, i == item.answer) for i, opt in enumerate(item.options)]
            random.shuffle(tagged)
            item.options = [opt for opt, _ in tagged]
            # Оновлюємо індекс правильної відповіді після перемішування
            item.answer = next(i for i, (_, correct) in enumerate(tagged) if correct)

    def __len__(self) -> int:
        return len(self.items)

    def __iter__(self):
        return iter(self.items)
