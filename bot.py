import os
import asyncio
from datetime import datetime, date
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv

import db
from states import AddFlow, CheapFlow, LimitFlow
import keyboards as kb

from openpyxl import Workbook
from openpyxl.utils import get_column_letter


load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
DB_PATH = os.getenv("DB_PATH", "finance_final.sqlite3")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set in .env")


EXPENSE_CATS = [
    "транспорт",
    "продукты",
    "дом",
    "здоровье",
    "подписки",
    "личные вещи",
    "подарки",
    "доставка и кафе",
    "развлечения",
    "коммуналка",
    "подушка безопасности",
]

INCOME_CATS = [
    "родители",
    "продажи",
    "подработка",
    "фриланс",
    "темка",
]


def norm_amount(text: str) -> int | None:
    t = (text or "").strip().replace(" ", "")
    if t.startswith("+"):
        t = t[1:]
    if not t.isdigit():
        return None
    v = int(t)
    return v if v > 0 else None


def norm_amount_or_zero(text: str) -> int | None:
    t = (text or "").strip().replace(" ", "")
    if t.startswith("+"):
        t = t[1:]
    if not t.isdigit():
        return None
    return int(t)


def kind_label(kind: str) -> str:
    return "💰 Доход" if kind == "income" else "💸 Трата"


def detect_period(now: datetime | None = None) -> str:
    now = now or datetime.now()
    h = now.hour
    if 5 <= h <= 11:
        return "m"
    if 12 <= h <= 17:
        return "d"
    return "n"


def fmt_ddmmyy(iso_date: str) -> str:
    dt = datetime.strptime(iso_date, "%Y-%m-%d")
    return dt.strftime("%d.%m.%y")


def autosize_columns(ws):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = "" if cell.value is None else str(cell.value)
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[col_letter].width = min(max_len + 2, 40)


def export_excel(con, uid: int, filepath: str) -> None:
    wb = Workbook()

    ws_inc = wb.active
    ws_inc.title = "Доходы"
    ws_exp = wb.create_sheet("Траты")

    headers = ["id", "дата", "период", "категория", "сумма"]
    ws_inc.append(headers)
    ws_exp.append(headers)

    inc_rows = db.all_by_kind(con, uid, "income")
    exp_rows = db.all_by_kind(con, uid, "expense")

    for r in inc_rows:
        ws_inc.append([r["id"], fmt_ddmmyy(r["record_date"]), r["period"], r["category"], int(r["amount"])])

    for r in exp_rows:
        ws_exp.append([r["id"], fmt_ddmmyy(r["record_date"]), r["period"], r["category"], abs(int(r["amount"]))])

    autosize_columns(ws_inc)
    autosize_columns(ws_exp)

    wb.save(filepath)


def norm_product(text: str) -> str:
    return (text or "").strip().lower()


def build_stats_text(con, uid: int) -> str:
    ym = date.today().strftime("%Y-%m")

    exp_total, exp_rows = db.month_stats(con, uid, ym, "expense")
    inc_total, inc_rows = db.month_stats(con, uid, ym, "income")

    spent = abs(exp_total)
    earned = inc_total

    lines = [f"📊 Статистика за {ym}:"]
    lines.append(f"💸 Потрачено: {spent}")
    lines.append(f"💰 Получено: {earned}")
    lines.append(f"📌 Баланс: {earned - spent}")

    if spent > 0 and exp_rows:
        lines.append("\n🏆 Топ-3 трат (доля):")
        for r in exp_rows[:3]:
            s = abs(int(r["s"]))
            pct = (s / spent) * 100
            lines.append(f"• {r['category']}: {s} ({pct:.1f}%)")

    if exp_rows:
        lines.append("\n💸 Траты по категориям:")
        for r in exp_rows:
            lines.append(f"• {r['category']}: {abs(int(r['s']))}")
    else:
        lines.append("\n💸 Траты по категориям: нет данных")

    if earned > 0 and inc_rows:
        lines.append("\n🏆 Топ-3 доходов (доля):")
        for r in inc_rows[:3]:
            s = int(r["s"])
            pct = (s / earned) * 100
            lines.append(f"• {r['category']}: {s} ({pct:.1f}%)")

    if inc_rows:
        lines.append("\n💰 Доходы по категориям:")
        for r in inc_rows:
            lines.append(f"• {r['category']}: {int(r['s'])}")
    else:
        lines.append("\n💰 Доходы по категориям: нет данных")

    limits = db.get_limits(con, uid, "expense")
    lines.append("\n📛 Лимиты (в этом месяце):")
    if not limits:
        lines.append("• не заданы (жми «✏️ Изменить лимит»)")
    else:
        for cat, lim in limits.items():
            cur = abs(db.month_category_sum(con, uid, ym, "expense", cat))
            pct = (cur / lim) * 100 if lim > 0 else 0
            lines.append(f"• {cat}: {cur}/{lim} ({pct:.0f}%)")

    return "\n".join(lines)


async def main() -> None:
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()

    con = db.connect(DB_PATH)
    db.init_db(con)

    @dp.message(Command("start"))
    async def start(m: Message, state: FSMContext):
        await state.clear()
        await m.answer(
            "Йо 😎 Финансы в два клика.\n"
            "➕ Добавить запись → тип → сумма → категория.",
            reply_markup=kb.main_menu_kb(),
        )

    @dp.message(F.text == "🔄 Перезапуск")
    async def restart(m: Message, state: FSMContext):
        await state.clear()
        await start(m, state)

    @dp.message(F.text == "⬅️ В меню")
    async def back_menu(m: Message, state: FSMContext):
        await state.clear()
        await m.answer("Меню 👇", reply_markup=kb.main_menu_kb())

    @dp.message(F.text == "➕ Добавить запись")
    async def add_start(m: Message, state: FSMContext):
        await state.set_state(AddFlow.choosing_kind)
        await m.answer("Что добавляем?", reply_markup=kb.kind_kb())

    @dp.message(AddFlow.choosing_kind, F.text == "⬅️ В меню")
    async def kind_back(m: Message, state: FSMContext):
        await state.clear()
        await m.answer("Меню 👇", reply_markup=kb.main_menu_kb())

    @dp.message(AddFlow.choosing_kind, F.text.in_(["💸 Трата", "💰 Доход"]))
    async def choose_kind(m: Message, state: FSMContext):
        kind = "expense" if m.text == "💸 Трата" else "income"
        await state.update_data(kind=kind)
        await state.set_state(AddFlow.entering_amount)
        await m.answer("Введи сумму (число). Например: 350", reply_markup=kb.kind_kb())

    @dp.message(AddFlow.entering_amount, F.text == "⬅️ В меню")
    async def amount_back(m: Message, state: FSMContext):
        await state.clear()
        await m.answer("Меню 👇", reply_markup=kb.main_menu_kb())

    @dp.message(AddFlow.entering_amount)
    async def enter_amount(m: Message, state: FSMContext):
        amount = norm_amount(m.text)
        if amount is None:
            await m.answer("Сумма должна быть числом > 0. Например: 1200")
            return

        data = await state.get_data()
        kind = data["kind"]

        await state.update_data(amount=amount)
        await state.set_state(AddFlow.choosing_category)

        cats = INCOME_CATS if kind == "income" else EXPENSE_CATS
        await m.answer(
            f"Выбери категорию ({kind_label(kind)}):",
            reply_markup=kb.categories_inline_kb(cats, kind),
        )

    @dp.callback_query(AddFlow.choosing_category, F.data == "cancel")
    async def cancel_flow(c: CallbackQuery, state: FSMContext):
        await state.clear()
        await c.message.answer("Отменил. Меню 👇", reply_markup=kb.main_menu_kb())
        await c.answer()

    @dp.callback_query(AddFlow.choosing_category, F.data.startswith("cat:"))
    async def choose_category(c: CallbackQuery, state: FSMContext):
        _, kind, category = c.data.split(":", 2)

        data = await state.get_data()
        amount = int(data["amount"])

        signed_amount = amount if kind == "income" else -amount
        period = detect_period()
        today_iso = date.today().isoformat()

        uid = c.from_user.id if c.from_user else 0
        rec_id = db.add_record(
            con=con,
            user_id=uid,
            kind=kind,
            amount=signed_amount,
            category=category,
            period=period,
            record_date=today_iso,
        )

        if kind == "expense":
            ym = date.today().strftime("%Y-%m")
            limits = db.get_limits(con, uid, "expense")
            if category in limits:
                limit_val = limits[category]
                new_abs = abs(signed_amount)
                cur_sum = abs(db.month_category_sum(con, uid, ym, "expense", category))
                prev_sum = cur_sum - new_abs
                if prev_sum <= limit_val < cur_sum:
                    over = cur_sum - limit_val
                    await c.message.answer(
                        f"📛 Лимит превышен!\n{category}: {cur_sum}/{limit_val} (+{over})"
                    )

        await state.clear()

        msg = (
            f"Сохранил ✅ id={rec_id}\n"
            f"{kind_label(kind)}: {signed_amount}\n"
            f"Категория: {category}\n"
            f"Дата: {fmt_ddmmyy(today_iso)}{period}"
        )
        await c.message.answer(msg, reply_markup=kb.after_save_kb())
        await c.answer()

    @dp.message(F.text == "🧾 Последние")
    async def last_records(m: Message):
        uid = m.from_user.id if m.from_user else 0
        rows = db.last_records(con, uid, 10)

        if not rows:
            await m.answer("Пока нет записей. Нажми ➕ Добавить запись 🙂")
            return

        lines = ["🧾 Последние 10 записей:"]
        for r in rows:
            lines.append(
                f"id={r['id']} | {fmt_ddmmyy(r['record_date'])}{r['period']} | "
                f"{kind_label(r['kind'])} | {r['amount']} | {r['category']}"
            )

        await m.answer("\n".join(lines))

    @dp.message(F.text == "📊 Статистика")
    async def stats(m: Message):
        uid = m.from_user.id if m.from_user else 0
        await m.answer(build_stats_text(con, uid), reply_markup=kb.stats_actions_kb())

    @dp.callback_query(F.data == "stats:clear_confirm")
    async def stats_clear_confirm(c: CallbackQuery):
        await c.message.answer("Точно очистить ВСЕ записи? Это нельзя отменить.", reply_markup=kb.confirm_clear_kb())
        await c.answer()

    @dp.callback_query(F.data == "stats:clear_no")
    async def stats_clear_no(c: CallbackQuery):
        await c.message.answer("Ок, не трогаю ✅", reply_markup=kb.stats_actions_kb())
        await c.answer()

    @dp.callback_query(F.data == "stats:clear_yes")
    async def stats_clear_yes(c: CallbackQuery):
        uid = c.from_user.id if c.from_user else 0
        deleted = db.clear_all(con, uid)
        await c.message.answer(f"Готово 🧹 Удалено записей: {deleted}", reply_markup=kb.stats_actions_kb())
        await c.answer()

    @dp.callback_query(F.data == "stats:export")
    async def stats_export(c: CallbackQuery):
        uid = c.from_user.id if c.from_user else 0

        out_dir = Path.cwd() / "exports"
        out_dir.mkdir(parents=True, exist_ok=True)

        fname = f"finance_{date.today().strftime('%Y%m%d')}.xlsx"
        fpath = str(out_dir / fname)

        export_excel(con, uid, fpath)

        doc = FSInputFile(fpath, filename=fname)
        await c.message.answer_document(doc, caption="📤 Экспорт готов. Листы: Доходы / Траты.")
        await c.answer()

    @dp.callback_query(F.data == "limits:open")
    async def limits_open(c: CallbackQuery, state: FSMContext):
        await state.clear()
        await state.set_state(LimitFlow.choosing_category)
        await c.message.answer(
            "✏️ Выбери категорию для лимита:",
            reply_markup=kb.limits_categories_kb(EXPENSE_CATS),
        )
        await c.answer()

    @dp.callback_query(LimitFlow.choosing_category, F.data == "limits:back")
    async def limits_back(c: CallbackQuery, state: FSMContext):
        await state.clear()
        uid = c.from_user.id if c.from_user else 0
        await c.message.answer(build_stats_text(con, uid), reply_markup=kb.stats_actions_kb())
        await c.answer()

    @dp.callback_query(LimitFlow.choosing_category, F.data.startswith("limits:cat:"))
    async def limits_choose_cat(c: CallbackQuery, state: FSMContext):
        category = c.data.split(":", 2)[2]
        await state.update_data(limit_category=category)
        await state.set_state(LimitFlow.entering_limit)
        await c.message.answer(
            f"Введи лимит на месяц для «{category}».\n"
            "Число (например 15000).\n"
            "Если хочешь убрать лимит — введи 0."
        )
        await c.answer()

    @dp.message(LimitFlow.entering_limit)
    async def limits_enter_value(m: Message, state: FSMContext):
        val = norm_amount_or_zero(m.text)
        if val is None or val < 0:
            await m.answer("Введи число. Например: 15000. Чтобы убрать лимит — 0.")
            return

        data = await state.get_data()
        category = data.get("limit_category")
        uid = m.from_user.id if m.from_user else 0

        if not category:
            await state.clear()
            await m.answer("Категория потерялась. Открой лимиты заново.", reply_markup=kb.main_menu_kb())
            return

        if val == 0:
            db.delete_limit(con, uid, "expense", category)
            await state.clear()
            await m.answer(f"✅ Лимит снят: {category}", reply_markup=kb.main_menu_kb())
            await m.answer(build_stats_text(con, uid), reply_markup=kb.stats_actions_kb())
            return

        db.set_limit(con, uid, "expense", category, int(val))
        await state.clear()

        await m.answer(f"✅ Лимит сохранён: {category} — {val}", reply_markup=kb.main_menu_kb())
        await m.answer(build_stats_text(con, uid), reply_markup=kb.stats_actions_kb())

    @dp.message(F.text == "🛒 Дешёвки")
    async def cheap_menu(m: Message, state: FSMContext):
        await state.clear()
        await m.answer("🛒 Дешёвки — выбери действие 👇", reply_markup=kb.cheap_menu_kb())

    @dp.message(F.text == "➕ Добавить дешёвку")
    async def cheap_add_start(m: Message, state: FSMContext):
        await state.clear()
        await state.set_state(CheapFlow.entering_name)
        await m.answer("Введи название продукта (например: молоко 1л).")

    @dp.message(CheapFlow.entering_name)
    async def cheap_enter_name(m: Message, state: FSMContext):
        if (m.text or "") == "⬅️ В меню":
            await state.clear()
            await m.answer("Меню 👇", reply_markup=kb.main_menu_kb())
            return

        product = norm_product(m.text)
        if not product:
            await m.answer("Название пустое. Введи нормально 🙂")
            return

        await state.update_data(product=product)
        await state.set_state(CheapFlow.entering_price)
        await m.answer("Теперь цена (числом). Например: 120")

    @dp.message(CheapFlow.entering_price)
    async def cheap_enter_price(m: Message, state: FSMContext):
        if (m.text or "") == "⬅️ В меню":
            await state.clear()
            await m.answer("Меню 👇", reply_markup=kb.main_menu_kb())
            return

        price = norm_amount(m.text)
        if price is None:
            await m.answer("Цена должна быть числом > 0. Например: 99")
            return

        await state.update_data(price=price)
        await state.set_state(CheapFlow.entering_store)
        await m.answer("И магазин (например: магнит / пятёрочка).")

    @dp.message(CheapFlow.entering_store)
    async def cheap_enter_store(m: Message, state: FSMContext):
        if (m.text or "") == "⬅️ В меню":
            await state.clear()
            await m.answer("Меню 👇", reply_markup=kb.main_menu_kb())
            return

        store = (m.text or "").strip()
        if not store:
            await m.answer("Магазин пустой. Введи нормально 🙂")
            return

        data = await state.get_data()
        uid = m.from_user.id if m.from_user else 0
        product = data["product"]
        price = int(data["price"])

        existing = db.get_cheap_item(con, uid, product)
        await state.update_data(store=store)

        if existing:
            old_line = f"{existing['product']} — {existing['price']} руб — {existing['store']} (обновлено {fmt_ddmmyy(existing['updated_date'])})"
            new_line = f"{product} — {price} руб — {store}"
            await state.set_state(CheapFlow.confirming_replace)
            await m.answer(
                "Такой продукт уже есть.\n\n"
                f"Старое: {old_line}\n"
                f"Новое:  {new_line}\n\n"
                "Заменяем?",
                reply_markup=kb.confirm_replace_cheap_kb(product),
            )
            return

        db.insert_cheap_item(con, uid, product, price, store)
        await state.clear()
        await m.answer(f"✅ Добавил: {product} — {price} руб — {store}", reply_markup=kb.cheap_menu_kb())

    @dp.callback_query(CheapFlow.confirming_replace, F.data.startswith("cheap:replace_yes:"))
    async def cheap_replace_yes(c: CallbackQuery, state: FSMContext):
        product_key = c.data.split(":", 2)[2]

        uid = c.from_user.id if c.from_user else 0
        data = await state.get_data()

        product = data.get("product", "")
        price = int(data.get("price", 0))
        store = data.get("store", "")

        if product != product_key or not product or price <= 0 or not store:
            await state.clear()
            await c.message.answer("Не нашёл данные для замены. Добавь заново.", reply_markup=kb.cheap_menu_kb())
            await c.answer()
            return

        db.update_cheap_item(con, uid, product, price, store)
        await state.clear()
        await c.message.answer(f"✅ Заменил: {product} — {price} руб — {store}", reply_markup=kb.cheap_menu_kb())
        await c.answer()

    @dp.callback_query(CheapFlow.confirming_replace, F.data.startswith("cheap:replace_no:"))
    async def cheap_replace_no(c: CallbackQuery, state: FSMContext):
        await state.clear()
        await c.message.answer("Ок, не меняю ✅", reply_markup=kb.cheap_menu_kb())
        await c.answer()

    @dp.message(F.text == "📃 Список дешёвок")
    async def cheap_list(m: Message):
        uid = m.from_user.id if m.from_user else 0
        rows = db.list_cheap_items(con, uid)

        if not rows:
            await m.answer("Пока пусто. Жми ➕ Добавить дешёвку 🙂", reply_markup=kb.cheap_menu_kb())
            return

        lines = ["🛒 Список дешёвок:"]
        for r in rows:
            lines.append(
                f"• {r['product']} — {r['price']} руб — {r['store']} (обновлено {fmt_ddmmyy(r['updated_date'])})"
            )

        await m.answer("\n".join(lines), reply_markup=kb.cheap_menu_kb())

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
