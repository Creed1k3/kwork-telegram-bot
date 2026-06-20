"""
Мастер настройки KWORK-бота.
Пошагово помогает создать бота, проверяет токен, сам находит ваш chat_id
и записывает готовый файл .env. Запускается через настройщик.bat или:

    python setup_env.py
"""
import os
import json
import urllib.parse
import urllib.request
import urllib.error

LINE = "─" * 56


def api(token: str, method: str, params: dict | None = None) -> dict:
    """Вызов Telegram Bot API через стандартный urllib (без зависимостей)."""
    url = f"https://api.telegram.org/bot{token}/{method}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return json.load(e)
        except Exception:
            return {"ok": False, "description": f"HTTP {e.code}"}
    except Exception as e:
        return {"ok": False, "description": str(e)}


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print("\nОтменено.")
        raise SystemExit(1)


# ─────────────────────────── Шаги ───────────────────────────

def step_intro():
    print(LINE)
    print("  🔔  Настройка KWORK → Telegram бота")
    print(LINE)
    print()
    print("  Этот мастер задаст пару вопросов и сам создаст файл .env.")
    print("  Ничего сложного — просто следуйте подсказкам.\n")


def step_token() -> tuple[str, str]:
    print(LINE)
    print("  ШАГ 1. Создаём бота в Telegram")
    print(LINE)
    print()
    print("  1) Откройте в Telegram бота  @BotFather")
    print("  2) Отправьте ему команду:    /newbot")
    print("  3) Придумайте имя бота (любое)")
    print("  4) Придумайте username — он должен заканчиваться на 'bot'")
    print("  5) BotFather пришлёт ТОКЕН вида 123456789:AAE...")
    print()
    while True:
        token = ask("  Вставьте сюда ТОКЕН и нажмите Enter:\n  > ")
        if not token:
            print("  ⚠️  Пусто. Скопируйте токен из чата с BotFather.\n")
            continue
        print("  ⏳ Проверяю токен...")
        me = api(token, "getMe")
        if me.get("ok"):
            bot = me["result"]
            username = bot.get("username", "")
            print(f"  ✅ Токен рабочий! Бот: @{username}\n")
            return token, username
        print(f"  ❌ Не подошёл: {me.get('description')}")
        print("     Проверьте, что скопировали токен целиком, и попробуйте снова.\n")


def step_chat_id(token: str, username: str) -> str:
    print(LINE)
    print("  ШАГ 2. Узнаём ваш CHAT_ID (куда слать заказы)")
    print(LINE)
    print()
    if username:
        print(f"  1) Откройте своего бота:  https://t.me/{username}")
    else:
        print("  1) Откройте своего бота в Telegram")
    print("  2) Нажмите кнопку START (или напишите ему любое сообщение)")
    print()
    while True:
        ask("  Сделали? Нажмите Enter, и я найду ваш чат...")
        print("  ⏳ Ищу сообщение...")
        upd = api(token, "getUpdates")
        chats: dict = {}
        if upd.get("ok"):
            for u in upd["result"]:
                msg = (u.get("message") or u.get("edited_message")
                       or u.get("my_chat_member") or {})
                chat = msg.get("chat")
                if chat:
                    chats[chat["id"]] = chat

        if not chats:
            print("  🤔 Пока не вижу сообщений от вас.")
            print("     Убедитесь, что нажали START у бота.")
            manual = ask("     Enter — искать снова  |  или впишите chat_id вручную: ")
            if manual.lstrip("-").isdigit():
                return manual
            continue

        if len(chats) == 1:
            cid, chat = next(iter(chats.items()))
            name = (chat.get("first_name", "") + " " + chat.get("last_name", "")).strip()
            print(f"  ✅ Нашёл ваш чат: {name or chat.get('username','')} — id {cid}\n")
            return str(cid)

        # несколько чатов — даём выбрать
        print("  Найдено несколько чатов:")
        items = list(chats.items())
        for i, (cid, chat) in enumerate(items, 1):
            name = (chat.get("first_name", "") + " " + chat.get("last_name", "")).strip()
            print(f"    {i}) {name or chat.get('username','')} — id {cid}")
        sel = ask("  Введите номер нужного чата: ")
        if sel.isdigit() and 1 <= int(sel) <= len(items):
            return str(items[int(sel) - 1][0])
        print("  Не понял выбор, попробуем снова.\n")


def step_options() -> tuple[str, str]:
    print(LINE)
    print("  ШАГ 3. Дополнительно (можно просто жать Enter)")
    print(LINE)
    print()
    interval = ask("  Интервал проверки в секундах [Enter = 300]: ")
    if not interval.isdigit():
        interval = "300"
    keywords = ask("  Ключевые слова через запятую, необязательно [Enter — пропустить]: ")
    print()
    return interval, keywords


def write_env(token: str, chat_id: str, interval: str, keywords: str):
    if os.path.exists(".env"):
        ans = ask("  Файл .env уже есть. Перезаписать? [y/N]: ").lower()
        if ans not in ("y", "yes", "д", "да"):
            print("  Оставил .env без изменений.")
            return False
    content = (
        "# Токен бота от @BotFather\n"
        f"BOT_TOKEN={token}\n\n"
        "# Ваш chat_id\n"
        f"CHAT_ID={chat_id}\n\n"
        "# Интервал проверки в секундах (300 = каждые 5 минут)\n"
        f"CHECK_INTERVAL={interval}\n\n"
        "# Фильтр по словам (через запятую). Пусто = все задачи.\n"
        f"KEYWORDS={keywords}\n"
    )
    with open(".env", "w", encoding="utf-8") as f:
        f.write(content)
    return True


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    step_intro()
    token, username = step_token()
    chat_id = step_chat_id(token, username)
    interval, keywords = step_options()

    if write_env(token, chat_id, interval, keywords):
        print(LINE)
        print("  🎉 Готово! Файл .env создан.")
        print(LINE)
        print()
        print("  Осталось два шага:")
        print("    1) Установить зависимости:  pip install -r requirements.txt")
        print("    2) Запустить бота:           python bot.py  (или run.bat)")
        print()
        # пробуем отправить тестовое сообщение, чтобы сразу проверить связь
        send = ask("  Отправить тестовое сообщение в Telegram сейчас? [Y/n]: ").lower()
        if send in ("", "y", "yes", "д", "да"):
            res = api(token, "sendMessage", {
                "chat_id": chat_id,
                "text": "✅ Настройка прошла успешно! Бот готов присылать заказы с KWORK.",
            })
            if res.get("ok"):
                print("  ✅ Отправил! Проверьте Telegram.")
            else:
                print(f"  ⚠️ Не удалось отправить: {res.get('description')}")
                print("     Проверьте, что нажали START у бота.")
    print()
    input("  Нажмите Enter, чтобы закрыть...")


if __name__ == "__main__":
    main()
