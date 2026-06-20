"""Скрипт первоначальной настройки: устанавливает зависимости."""
import subprocess
import sys


def main():
    print("📦 Устанавливаю зависимости...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])

    print("\n✅ Установка завершена!")
    print("\nДальнейшие шаги:")
    print("1. Создайте бота через @BotFather в Telegram")
    print("2. Скопируйте .env.example в .env и заполните:")
    print("   - BOT_TOKEN — токен от BotFather")
    print("   - CHAT_ID — ваш ID (получите через get_chat_id.py)")
    print("3. Запустите: python bot.py")


if __name__ == "__main__":
    main()
