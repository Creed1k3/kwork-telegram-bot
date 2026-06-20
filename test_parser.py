"""Тестовый скрипт — запускает парсер и выводит найденные задачи в консоль."""
import asyncio
from parser import get_new_tasks


async def main():
    print("🔍 Загружаю страницу Kwork...\n")
    tasks = await get_new_tasks()

    if not tasks:
        print("❌ Задачи не найдены. Возможно:")
        print("   - Kwork заблокировал запрос")
        print("   - Изменилась структура страницы")
        print("   - Нет интернета")
        return

    print(f"✅ Найдено задач: {len(tasks)}\n")
    for i, task in enumerate(tasks, 1):
        print(f"--- Задача #{i} ---")
        print(f"  Название: {task.title}")
        print(f"  Бюджет:   {task.budget}")
        print(f"  Ссылка:   {task.link}")
        if task.description:
            print(f"  Описание: {task.description}")
        print(f"  ID:       {task.task_id}")
        print()


if __name__ == "__main__":
    asyncio.run(main())
