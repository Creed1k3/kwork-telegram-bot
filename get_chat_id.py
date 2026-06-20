"""
Вспомогательный скрипт для получения вашего CHAT_ID.
1. Создайте бота через @BotFather в Telegram
2. Отправьте боту любое сообщение
3. Запустите этот скрипт:  python get_chat_id.py <токен>
"""
import sys
import json
import urllib.request


def main():
    if len(sys.argv) < 2:
        token = input("Введите токен бота: ").strip()
    else:
        token = sys.argv[1]

    url = f"https://api.telegram.org/bot{token}/getUpdates"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.load(resp)
    except Exception as e:
        print(f"Ошибка запроса: {e}")
        return

    if not data.get("ok"):
        print(f"Ошибка: {data}")
        return

    results = data.get("result", [])
    if not results:
        print("Нет сообщений. Отправьте боту любое сообщение и запустите скрипт снова.")
        return

    for update in results:
        msg = update.get("message") or update.get("my_chat_member") or {}
        chat = msg.get("chat", {})
        if chat:
            print(f"Chat ID: {chat['id']}")
            print(f"Имя: {chat.get('first_name', '')} {chat.get('last_name', '')}")
            print(f"Username: @{chat.get('username', 'N/A')}")
            return

    print("Не нашёл chat в обновлениях. Напишите боту /start и повторите.")


if __name__ == "__main__":
    main()
