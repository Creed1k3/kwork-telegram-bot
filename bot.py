import asyncio
import logging
import time
import html as html_lib
from datetime import datetime
from aiogram import Bot, Dispatcher, Router
from aiogram.types import Message
from aiogram.filters import CommandStart, Command
from aiogram.enums import ParseMode

from config import BOT_TOKEN, CHAT_ID, CHECK_INTERVAL, KEYWORDS
from parser import get_new_tasks, get_categories, KworkTask
from storage import (
    load_seen_tasks,
    save_seen_tasks,
    load_selected_categories,
    save_selected_categories,
    load_watermark,
    save_watermark,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

router = Router()
monitoring_active = True

# Кэш дерева категорий, чтобы не дёргать KWORK на каждую команду.
# {names: {id: name}, sub2top: {sub_id: top_id}, all: [Category], ts: float}
_cat_cache: dict = {"names": {}, "sub2top": {}, "all": [], "ts": 0.0}


# ──────────────────────────── Категории ────────────────────────────

async def get_cat_index(force: bool = False) -> dict:
    """Загружает и кэширует дерево категорий (обновляется не чаще раза в час)."""
    if not force and _cat_cache["names"] and time.time() - _cat_cache["ts"] < 3600:
        return _cat_cache
    cats = await get_categories()
    if not cats:
        return _cat_cache  # вернём что было (возможно пусто) — не затираем кэш
    names, sub2top = {}, {}
    for c in cats:
        names[c.id] = c.name
        if c.parent != "0":
            sub2top[c.id] = c.parent
    _cat_cache.update(names=names, sub2top=sub2top, all=cats, ts=time.time())
    return _cat_cache


def render_category_tree(cats: list) -> list[str]:
    """Дерево категорий с ID, нарезанное на сообщения по лимиту Telegram."""
    tops = [c for c in cats if c.parent == "0"]
    subs_by_top: dict[str, list] = {}
    for c in cats:
        if c.parent != "0":
            subs_by_top.setdefault(c.parent, []).append(c)

    messages: list[str] = []
    chunk = ""
    for t in tops:
        block = f"\n<b>📁 {t.id} — {html_lib.escape(t.name)}</b>\n"
        for s in subs_by_top.get(t.id, []):
            block += f"     <code>{s.id}</code> — {html_lib.escape(s.name)}\n"
        if len(chunk) + len(block) > 3500:
            messages.append(chunk)
            chunk = ""
        chunk += block
    if chunk.strip():
        messages.append(chunk)
    return messages


async def send_category_tree(bot: Bot, chat_id) -> None:
    idx = await get_cat_index()
    cats = idx["all"]
    if not cats:
        await bot.send_message(chat_id, "⚠️ Не удалось загрузить категории, попробуйте /categories позже.")
        return
    header = (
        "📂 <b>Категории KWORK</b>\n"
        "Добавьте интересные через <code>/add ID</code> (можно несколько: <code>/add 15 11 27</code>).\n"
        "ID раздела (📁) = весь раздел; ID подкатегории = только она."
    )
    await bot.send_message(chat_id, header, parse_mode=ParseMode.HTML)
    for part in render_category_tree(cats):
        await bot.send_message(chat_id, part, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
        await asyncio.sleep(0.3)


def _parse_ids(text: str) -> list[str]:
    """Достаёт числовые ID из текста команды (без самой команды)."""
    return [p for p in (text or "").split()[1:] if p.isdigit()]


# ──────────────────────────── Фильтр задач ────────────────────────────

def task_matches(task: KworkTask, selected: set, sub2top: dict) -> bool:
    """Проходит ли задача фильтры выбранных категорий и ключевых слов."""
    if selected:
        cid = str(task.category_id)
        if cid not in selected and sub2top.get(cid) not in selected:
            return False
    if KEYWORDS:
        text = (task.title + " " + task.description).lower()
        if not any(k in text for k in KEYWORDS):
            return False
    return True


def format_task(task: KworkTask) -> str:
    # Экранируем спецсимволы (<, >, &), иначе Telegram отклонит сообщение с HTML
    title = html_lib.escape(task.title)
    desc = html_lib.escape(task.description)
    if len(desc) > 600:
        desc = desc[:600].rstrip() + "…"

    lines = [f"🆕 <b>{title}</b>"]
    if desc:
        lines.append(f"\n📝 {desc}")
    lines.append(f"\n💰 Бюджет: {html_lib.escape(task.budget)}")
    if task.date_create:
        lines.append(f"🕒 {task.date_create}")
    lines.append(f"🔗 <a href=\"{task.link}\">Открыть на Kwork</a>")
    return "\n".join(lines)


# ──────────────────────────── Команды ────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "👋 Привет! Я слежу за новыми проектами на Kwork и присылаю их сюда.\n\n"
        "Чтобы получать задачи только из нужных разделов — добавьте их ID командой "
        "<code>/add ID</code>. Пока ничего не выбрано, приходят <b>все</b> новые задачи.\n\n"
        "<b>Команды:</b>\n"
        "/categories — список категорий с ID\n"
        "/add ID … — добавить категории\n"
        "/remove ID … — убрать категории\n"
        "/mycategories — мои категории\n"
        "/check — проверить сейчас\n"
        "/status — статус\n"
        "/pause /resume — пауза / возобновление\n"
        "/reset — сбросить историю задач",
        parse_mode=ParseMode.HTML,
    )
    await send_category_tree(message.bot, message.chat.id)


@router.message(Command("categories"))
async def cmd_categories(message: Message):
    await send_category_tree(message.bot, message.chat.id)


@router.message(Command("add"))
async def cmd_add(message: Message):
    ids = _parse_ids(message.text)
    if not ids:
        await message.answer("Укажите ID: <code>/add 15 11 27</code>", parse_mode=ParseMode.HTML)
        return
    names = (await get_cat_index())["names"]
    selected = load_selected_categories()
    added, unknown = [], []
    for i in ids:
        if names and i not in names:
            unknown.append(i)
            continue
        selected.add(i)
        added.append(i)
    save_selected_categories(selected)

    lines = []
    if added:
        lines.append("✅ Добавлено:")
        lines += [f"   <code>{i}</code> — {html_lib.escape(names.get(i, '?'))}" for i in added]
    if unknown:
        lines.append("⚠️ Неизвестные ID (пропущены): " + ", ".join(unknown))
    lines.append(f"\nВсего выбрано категорий: {len(selected)}")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(Command("remove"))
async def cmd_remove(message: Message):
    ids = _parse_ids(message.text)
    if not ids:
        await message.answer("Укажите ID: <code>/remove 27</code>", parse_mode=ParseMode.HTML)
        return
    selected = load_selected_categories()
    removed = [i for i in ids if i in selected]
    selected -= set(ids)
    save_selected_categories(selected)
    if removed:
        txt = "🗑 Убрано: " + ", ".join(f"<code>{i}</code>" for i in removed)
    else:
        txt = "Таких ID не было в списке."
    txt += f"\nОсталось категорий: {len(selected) if selected else 'все'}"
    await message.answer(txt, parse_mode=ParseMode.HTML)


@router.message(Command("mycategories"))
async def cmd_mycategories(message: Message):
    selected = load_selected_categories()
    if not selected:
        await message.answer(
            "Категории не выбраны — приходят <b>все</b> новые задачи.\n"
            "Добавьте: <code>/add ID</code> (см. /categories)",
            parse_mode=ParseMode.HTML,
        )
        return
    names = (await get_cat_index())["names"]
    lines = ["📂 <b>Ваши категории:</b>"]
    for i in sorted(selected, key=lambda x: int(x) if x.isdigit() else 0):
        lines.append(f"   <code>{i}</code> — {html_lib.escape(names.get(i, '?'))}")
    lines.append("\nУбрать: <code>/remove ID</code>")
    await message.answer("\n".join(lines), parse_mode=ParseMode.HTML)


@router.message(Command("status"))
async def cmd_status(message: Message):
    seen = load_seen_tasks()
    selected = load_selected_categories()
    status = "▶️ Активен" if monitoring_active else "⏸ На паузе"
    await message.answer(
        f"Статус: {status}\n"
        f"Интервал: {CHECK_INTERVAL} сек\n"
        f"Категории: {len(selected) if selected else 'все'}\n"
        f"Задач в истории: {len(seen)}",
        parse_mode=ParseMode.HTML,
    )


@router.message(Command("pause"))
async def cmd_pause(message: Message):
    global monitoring_active
    monitoring_active = False
    await message.answer("⏸ Мониторинг приостановлен. /resume для возобновления.")


@router.message(Command("resume"))
async def cmd_resume(message: Message):
    global monitoring_active
    monitoring_active = True
    await message.answer("▶️ Мониторинг возобновлён!")


@router.message(Command("reset"))
async def cmd_reset(message: Message):
    save_seen_tasks(set())
    save_watermark("")  # сбросить рубеж — следующая проверка заново возьмёт точку отсчёта
    await message.answer(
        "🔄 Сброшено. Бот заново запомнит текущие задачи как точку отсчёта "
        "и будет присылать только те, что появятся после этого."
    )


@router.message(Command("check"))
async def cmd_check(message: Message):
    await message.answer("🔍 Проверяю...")
    count = await check_and_send(message.bot)
    if count == 0:
        await message.answer("Новых задач по вашим фильтрам не найдено.")


# ──────────────────────────── Цикл проверки ────────────────────────────

def _to_dt(s: str):
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def _is_older(a: str, b: str) -> bool:
    """True, если дата a строго раньше b ('YYYY-MM-DD HH:MM:SS')."""
    da, db = _to_dt(a), _to_dt(b)
    if da is None or db is None:
        return False  # не смогли разобрать — не отсеиваем
    return da < db


def _newest(a: str, b: str) -> str:
    """Более поздняя из двух дат (строкой). Пустые/битые игнорируются."""
    da, db = _to_dt(a), _to_dt(b)
    if da is None:
        return b
    if db is None:
        return a
    return a if da >= db else b


async def check_and_send(bot: Bot) -> int:
    tasks = await get_new_tasks()
    if not tasks:
        logger.info("Задачи не получены")
        return 0

    seen = load_seen_tasks()
    watermark = load_watermark()

    # Первый запуск с этой логикой: запоминаем рубеж по дате СОЗДАНИЯ и не шлём
    # бэклог. KWORK сортирует ленту по последней активности и поднимает старые
    # проекты наверх — поэтому фильтруем именно по date_create, а не по «новизне» ID.
    if watermark is None:
        newest = ""
        for t in tasks:
            newest = _newest(newest, t.date_create)
            seen.add(t.task_id)
        save_seen_tasks(seen)
        if newest:
            save_watermark(newest)
        logger.info(f"Инициализация: рубеж даты создания = {newest}, бэклог не отправляю.")
        return 0

    selected = load_selected_categories()
    sub2top = (await get_cat_index())["sub2top"]

    new_watermark = watermark
    new_count = 0
    sent = 0
    for task in tasks:
        new_watermark = _newest(new_watermark, task.date_create)  # двигаем рубеж
        # Отсеиваем всё, что СОЗДАНО раньше рубежа (в т.ч. поднятые старые проекты)
        if _is_older(task.date_create, watermark):
            continue
        if task.task_id in seen:
            continue
        seen.add(task.task_id)
        new_count += 1
        if not task_matches(task, selected, sub2top):
            continue
        try:
            await bot.send_message(
                chat_id=CHAT_ID,
                text=format_task(task),
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
            sent += 1
            await asyncio.sleep(0.5)
        except Exception as e:
            logger.error(f"Ошибка отправки: {e}")

    save_seen_tasks(seen)
    save_watermark(new_watermark)
    if new_count:
        logger.info(f"Реально новых по дате: {new_count}, отправлено после фильтра: {sent}")
    return sent


async def periodic_check(bot: Bot):
    await asyncio.sleep(5)
    while True:
        if monitoring_active:
            try:
                await check_and_send(bot)
            except Exception as e:
                logger.error(f"Ошибка периодической проверки: {e}")
        await asyncio.sleep(CHECK_INTERVAL)


async def main():
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN не указан в .env")
        return
    if not CHAT_ID:
        print("❌ CHAT_ID не указан в .env (см. get_chat_id.py)")
        return

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    logger.info("Бот запущен!")
    asyncio.create_task(periodic_check(bot))

    try:
        await bot.send_message(
            chat_id=CHAT_ID,
            text=(
                f"🚀 Бот запущен! Проверка каждые {CHECK_INTERVAL} сек.\n"
                "Ниже — список категорий. Добавьте интересные через /add ID, "
                "или ничего не делайте, чтобы получать все задачи."
            ),
            parse_mode=ParseMode.HTML,
        )
        await send_category_tree(bot, CHAT_ID)
    except Exception as e:
        logger.error(f"Не удалось отправить стартовое сообщение: {e}")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
