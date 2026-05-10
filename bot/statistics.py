"""
statistics.py — Клас Statistics для підрахунку результатів тесту.
"""

from dataclasses import dataclass, field
from typing import List, Dict


@dataclass
class Statistics:
    """Підраховує бали та відсоток правильних відповідей."""

    total_questions: int = 0
    correct_answers: int = 0
    answers: List[Dict] = field(default_factory=list)

    def record_answer(
        self,
        question: str,
        user_answer: int,
        correct_answer: int,
        options: List[str],
    ) -> bool:
        """Записує відповідь користувача та повертає True якщо правильна."""
        is_correct = user_answer == correct_answer
        if is_correct:
            self.correct_answers += 1
        self.answers.append(
            {
                "question": question,
                "user_answer": user_answer,
                "correct_answer": correct_answer,
                "options": options,
                "is_correct": is_correct,
            }
        )
        return is_correct

    def calculate_score(self) -> float:
        """Повертає відсоток правильних відповідей (0–100)."""
        if self.total_questions == 0:
            return 0.0
        return (self.correct_answers / self.total_questions) * 100

    def percentage_correct(self) -> float:
        """Псевдонім calculate_score."""
        return self.calculate_score()

    def generate_report(self) -> str:
        """Генерує текстовий підсумок результатів."""
        score = self.calculate_score()
        answered = len(self.answers)

        if score >= 90:
            grade_emoji, grade_text = "🏆", "Відмінно!"
        elif score >= 70:
            grade_emoji, grade_text = "👍", "Добре!"
        elif score >= 50:
            grade_emoji, grade_text = "😊", "Задовільно"
        else:
            grade_emoji, grade_text = "📚", "Потрібно більше практики"

        lines = [
            "📊 *Результати тесту*",
            "",
            f"✅ Правильних відповідей: {self.correct_answers}/{self.total_questions}",
            f"📝 Відповіли на: {answered}/{self.total_questions} питань",
            f"📈 Відсоток: {score:.1f}%",
            "",
            f"{grade_emoji} {grade_text}",
        ]
        return "\n".join(lines)

    def get_mistakes(self, limit: int = 5) -> str:
        """Повертає текстовий список перших N помилок."""
        mistakes = [a for a in self.answers if not a["is_correct"]]
        if not mistakes:
            return "🎉 Жодної помилки!"

        lines = [f"❌ *Помилки ({min(limit, len(mistakes))} з {len(mistakes)}):*", ""]
        for m in mistakes[:limit]:
            correct = m["options"][m["correct_answer"]]
            lines.append(f"• {m['question']}")
            lines.append(f"  ✅ Правильно: {correct}")
            lines.append("")
        return "\n".join(lines)
