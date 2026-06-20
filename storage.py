import json
import os
from config import SEEN_TASKS_FILE, SELECTED_CATEGORIES_FILE, WATERMARK_FILE


def load_seen_tasks() -> set[str]:
    if not os.path.exists(SEEN_TASKS_FILE):
        return set()
    try:
        with open(SEEN_TASKS_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except (json.JSONDecodeError, ValueError):
        return set()


def save_seen_tasks(seen: set[str]) -> None:
    task_list = list(seen)
    if len(task_list) > 5000:
        task_list = task_list[-5000:]
    with open(SEEN_TASKS_FILE, "w", encoding="utf-8") as f:
        json.dump(task_list, f, ensure_ascii=False)


def load_selected_categories() -> set[str]:
    """ID категорий, выбранных пользователем. Пусто = присылать все."""
    if not os.path.exists(SELECTED_CATEGORIES_FILE):
        return set()
    try:
        with open(SELECTED_CATEGORIES_FILE, "r", encoding="utf-8") as f:
            return set(str(x) for x in json.load(f))
    except (json.JSONDecodeError, ValueError):
        return set()


def save_selected_categories(selected: set[str]) -> None:
    with open(SELECTED_CATEGORIES_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(selected), f, ensure_ascii=False)


def load_watermark() -> str | None:
    """Дата создания самой свежей обработанной задачи ('YYYY-MM-DD HH:MM:SS')."""
    if not os.path.exists(WATERMARK_FILE):
        return None
    try:
        with open(WATERMARK_FILE, "r", encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def save_watermark(ts: str) -> None:
    with open(WATERMARK_FILE, "w", encoding="utf-8") as f:
        f.write(ts)
