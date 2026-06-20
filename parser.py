import re
import json
from dataclasses import dataclass

import aiohttp

from config import KWORK_PROJECTS_URL, KWORK_BASE_URL, HEADERS


@dataclass
class KworkTask:
    task_id: str
    title: str
    description: str
    budget: str
    link: str
    date_create: str  # "YYYY-MM-DD HH:MM:SS"
    category_id: str = ""  # id подкатегории KWORK (см. Category)


@dataclass
class Category:
    id: str          # CATID
    name: str
    parent: str      # "0" для верхнеуровневого раздела, иначе id раздела-родителя


async def fetch_page(url: str, page: int = 1) -> str | None:
    """Загружает HTML страницы проектов KWORK."""
    params = {}
    if page > 1:
        params["page"] = page
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=HEADERS,
                params=params,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status == 200:
                    return await resp.text()
                print(f"[parser] Ошибка HTTP: {resp.status}")
                return None
    except Exception as e:
        print(f"[parser] Ошибка при запросе: {e}")
        return None


def _extract_state_data(html: str) -> dict | None:
    """KWORK отдаёт список проектов внутри JS-переменной  ...stateData={...}.

    Парсим этот JSON напрямую — надёжнее CSS-селекторов: страница рендерится
    Vue на клиенте, и готовых карточек в исходном HTML нет, а вот данные есть.
    """
    m = re.search(r"stateData\s*=\s*", html)
    if not m:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(html, m.end())
        return obj
    except (json.JSONDecodeError, ValueError) as e:
        print(f"[parser] Не удалось разобрать stateData: {e}")
        return None


def _format_budget(want: dict) -> str:
    """priceLimit ('3000.00') + possiblePriceLimit (9000) -> '3 000 – 9 000 ₽'."""

    def _to_int(v):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return None

    low = _to_int(want.get("priceLimit"))
    high = _to_int(want.get("possiblePriceLimit"))

    if low is None:
        return "не указан"

    low_s = f"{low:,}".replace(",", " ")
    if high and high > low:
        high_s = f"{high:,}".replace(",", " ")
        return f"{low_s} – {high_s} ₽"
    return f"{low_s} ₽"


def parse_tasks(html: str) -> list[KworkTask]:
    data = _extract_state_data(html)
    if not data:
        return []

    wants = data.get("wants") or []
    tasks: list[KworkTask] = []

    for w in wants:
        wid = w.get("id")
        if not wid:
            continue
        tasks.append(
            KworkTask(
                task_id=str(wid),
                title=(w.get("name") or "").strip(),
                description=(w.get("description") or "").strip(),
                budget=_format_budget(w),
                link=f"{KWORK_BASE_URL}/projects/{wid}/view",
                date_create=w.get("date_create") or "",
                category_id=str(w.get("category_id") or ""),
            )
        )

    return tasks


def parse_categories(html: str) -> list[Category]:
    """Список категорий KWORK: верхнеуровневые разделы + их подкатегории.

    Структура в stateData: categories = {top: {CATID, name, cats: [sub...]}}.
    У задачи category_id совпадает с CATID подкатегории.
    """
    data = _extract_state_data(html)
    if not data:
        return []

    cats = data.get("categories") or {}
    result: list[Category] = []

    tops = cats.values() if isinstance(cats, dict) else cats
    for top in tops:
        tid = str(top.get("CATID") or top.get("id") or "")
        if not tid:
            continue
        result.append(Category(id=tid, name=(top.get("name") or "").strip(), parent="0"))

        subs = top.get("cats") or []
        sub_iter = subs.values() if isinstance(subs, dict) else subs
        for s in sub_iter:
            sid = str(s.get("CATID") or s.get("id") or "")
            if not sid:
                continue
            result.append(Category(id=sid, name=(s.get("name") or "").strip(), parent=tid))

    return result


async def get_new_tasks() -> list[KworkTask]:
    """Текущий список проектов с первой страницы (новые сверху)."""
    html = await fetch_page(KWORK_PROJECTS_URL)
    if not html:
        return []
    return parse_tasks(html)


async def get_categories() -> list[Category]:
    """Загружает и возвращает дерево категорий KWORK."""
    html = await fetch_page(KWORK_PROJECTS_URL)
    if not html:
        return []
    return parse_categories(html)


# Быстрый локальный тест парсера:  python parser.py
if __name__ == "__main__":
    import asyncio

    async def _main():
        tasks = await get_new_tasks()
        print(f"Найдено проектов: {len(tasks)}\n")
        for t in tasks[:5]:
            print(f"[{t.date_create}] {t.title}")
            print(f"  Бюджет: {t.budget}")
            print(f"  Ссылка: {t.link}\n")

    asyncio.run(_main())
