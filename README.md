# 🤖 Telegram Quiz Bot

Бот для проведення тестування знань у Telegram. Реалізовано на Python з використанням бібліотеки `python-telegram-bot` (async).

---

## 📋 Функціонал

- 🗂 Завантаження тестів із YAML-файлів
- 🔀 Перемішування питань та варіантів відповідей
- ⏱ Таймер тесту з автоматичним завершенням після тайм-ауту
- 💾 Збереження результатів у SQLite (users, tests, results)
- 📊 Перегляд історії результатів
- ❌ Перегляд помилок після завершення тесту
- 🔄 Повторне проходження тесту
- 🖼 Підтримка мультимедіа (image, audio, video) у питаннях
- 🧵 Асинхронна обробка кількох користувачів одночасно

---

## 🏗 Структура проекту

```
telegram_quiz_bot/
├── main.py                    # Точка входу
├── requirements.txt
├── .env.example
├── .gitignore
├── bot/
│   ├── __init__.py
│   ├── bot_manager.py         # BotManager — диригент
│   ├── engine.py              # Engine — логіка тесту + таймер
│   ├── statistics.py          # Statistics — підрахунок балів
│   ├── models.py              # Item, ItemCollection
│   └── database.py            # Database (SQLite)
└── tests/
    ├── python_basics.yaml     # Тест «Основи Python» (25 питань)
    └── web_technologies.yaml  # Тест «Веб-технології» (25 питань)
```

---

## 📐 Діаграма класів

```
┌─────────────────────────────────────────┐
│               BotManager                │  ← диригент
│─────────────────────────────────────────│
│ cmd_start()       cmd_choose_test()     │
│ cmd_results()     on_callback()         │
│ send_question()   end_test()            │
└──────┬────────────────────┬─────────────┘
       │                    │
 ┌─────▼──────┐      ┌──────▼──────┐
 │   Engine   │      │  Database   │
 │────────────│      │─────────────│
 │start_test()│      │ users       │
 │next_quest()│      │ tests       │
 │check_ans() │      │ results     │
 │run_timer() │      └─────────────┘
 └─────┬──────┘
       │
 ┌─────▼──────────┐    ┌──────────────────┐
 │ ItemCollection │    │   Statistics     │
 │────────────────│    │──────────────────│
 │ load_yaml()    │    │ record_answer()  │
 │ get_item()     │    │ calculate_score()│
 │ shuffle()      │    │ generate_report()│
 └─────┬──────────┘    │ get_mistakes()   │
       │               └──────────────────┘
 ┌─────▼──────┐
 │    Item    │
 │────────────│
 │ id         │
 │ question   │
 │ options    │
 │ answer     │
 │ image?     │
 │ audio?     │
 │ video?     │
 └────────────┘
```

---

## 🗃 База даних SQLite

### `users`
| Поле     | Тип     | Призначення                  |
|----------|---------|------------------------------|
| id       | INTEGER | Primary Key                  |
| chat_id  | TEXT    | Унікальний ID чату Telegram  |
| username | TEXT    | Ім'я користувача             |

### `tests`
| Поле       | Тип     | Призначення             |
|------------|---------|-------------------------|
| id         | INTEGER | Primary Key             |
| test_name  | TEXT    | Назва тесту             |
| time_limit | INTEGER | Час у секундах          |

### `results`
| Поле          | Тип      | Призначення                 |
|---------------|----------|-----------------------------|
| id            | INTEGER  | Primary Key                 |
| user_id       | INTEGER  | FK → users.id               |
| test_id       | INTEGER  | FK → tests.id               |
| score_percent | REAL     | Відсоток правильних відповідей |
| completed_at  | DATETIME | Дата та час проходження     |

---

## 💬 Команди бота

| Команда        | Опис                                    |
|----------------|-----------------------------------------|
| `/start`       | Вітання та головне меню                 |
| `/choose_test` | Вибір тесту з кнопками                  |
| `/results`     | Перегляд своїх результатів              |

**Кнопки:**
- 📝 Вибрати тест
- 📊 Мої результати
- ❌ Мої помилки (після тесту)
- 🔄 Пройти знову
- 🏠 Головне меню

---

## 🚀 Запуск

### 1. Клонування репозиторію
```bash
git clone https://github.com/YOUR_USERNAME/telegram-quiz-bot.git
cd telegram-quiz-bot
```

### 2. Встановлення залежностей
```bash
python -m venv venv
source venv/bin/activate   # Linux/macOS
venv\Scripts\activate      # Windows

pip install -r requirements.txt
```

### 3. Налаштування токену
```bash
cp .env.example .env
# Відредагуйте .env та вставте ваш TELEGRAM_BOT_TOKEN
```

Отримати токен можна у [@BotFather](https://t.me/BotFather) командою `/newbot`.

### 4. Запуск
```bash
python main.py
```

---

## 📝 Формат YAML-тесту

```yaml
test_name: "Назва тесту"
time_limit: 900          # секунди

questions:
  - id: 1
    question: "Текст питання?"
    options:
      - "Варіант A"
      - "Варіант B"
      - "Варіант C"
      - "Варіант D"
    answer: 2             # 1-індексований номер правильної відповіді
    image: "https://..."  # опціонально
    audio: "https://..."  # опціонально
    video: "https://..."  # опціонально
```

Щоб додати новий тест — просто покладіть `.yaml`-файл у папку `tests/`.

---

## 🧵 Асинхронність

Бот використовує `asyncio` та `python-telegram-bot` у async-режимі.  
Кожен користувач отримує власну **ізольовану сесію** у словнику `BotManager.sessions`.  
Таймер кожного тесту — окрема `asyncio.Task`, що не блокує інших користувачів.

---

## 🔧 Технології

- Python 3.11+
- python-telegram-bot 21.x (async)
- SQLite (через вбудований модуль `sqlite3`)
- PyYAML
- python-dotenv

---

## 👤 Автор

Виконано в рамках лабораторної роботи з дисципліни «Технології розробки чат-ботів».
Паранюк Максим 501 група.
