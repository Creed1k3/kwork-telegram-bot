import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "300"))

# Необязательный фильтр: слать только задачи, где в заголовке/описании есть
# одно из этих слов. Пусто = слать все задачи. Пример: KEYWORDS=python,бот,парсер
KEYWORDS = [k.strip().lower() for k in os.getenv("KEYWORDS", "").split(",") if k.strip()]

KWORK_PROJECTS_URL = "https://kwork.ru/projects"
KWORK_BASE_URL = "https://kwork.ru"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

SEEN_TASKS_FILE = "seen_tasks.json"
CHAT_ID_FILE = "chat_id.txt"  # сюда сохраняется chat_id после /start, если CHAT_ID пуст
SELECTED_CATEGORIES_FILE = "selected_categories.json"  # выбранные пользователем ID категорий
WATERMARK_FILE = "watermark.txt"  # самая свежая дата создания задачи, что мы уже обработали
