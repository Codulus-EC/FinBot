from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить запись")],
            [KeyboardButton(text="🧾 Последние"), KeyboardButton(text="📊 Статистика")],
            [KeyboardButton(text="🛒 Дешёвки")],
            [KeyboardButton(text="🔄 Перезапуск")],
        ],
        resize_keyboard=True,
    )


def kind_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💸 Трата"), KeyboardButton(text="💰 Доход")],
            [KeyboardButton(text="⬅️ В меню")],
        ],
        resize_keyboard=True,
    )


def categories_inline_kb(categories: list[str], kind: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for c in categories:
        b.add(InlineKeyboardButton(text=c, callback_data=f"cat:{kind}:{c}"))
    b.adjust(2)
    b.add(InlineKeyboardButton(text="❌ Отмена", callback_data="cancel"))
    return b.as_markup()


def after_save_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить запись"), KeyboardButton(text="📊 Статистика")],
            [KeyboardButton(text="🧾 Последние"), KeyboardButton(text="🛒 Дешёвки")],
        ],
        resize_keyboard=True,
    )


def stats_actions_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.add(
        InlineKeyboardButton(text="✏️ Изменить лимит", callback_data="limits:open"),
        InlineKeyboardButton(text="📤 Экспорт в Excel", callback_data="stats:export"),
        InlineKeyboardButton(text="🧹 Очистить все", callback_data="stats:clear_confirm"),
    )
    b.adjust(1)
    return b.as_markup()


def confirm_clear_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.add(
        InlineKeyboardButton(text="✅ Да, очистить", callback_data="stats:clear_yes"),
        InlineKeyboardButton(text="❌ Отмена", callback_data="stats:clear_no"),
    )
    b.adjust(1)
    return b.as_markup()


def limits_categories_kb(categories: list[str]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for c in categories:
        b.add(InlineKeyboardButton(text=c, callback_data=f"limits:cat:{c}"))
    b.adjust(2)
    b.add(InlineKeyboardButton(text="⬅️ Назад", callback_data="limits:back"))
    return b.as_markup()


def cheap_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить дешёвку")],
            [KeyboardButton(text="📃 Список дешёвок")],
            [KeyboardButton(text="⬅️ В меню")],
        ],
        resize_keyboard=True,
    )


def confirm_replace_cheap_kb(product_key: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.add(
        InlineKeyboardButton(text="✅ Заменить", callback_data=f"cheap:replace_yes:{product_key}"),
        InlineKeyboardButton(text="❌ Не менять", callback_data=f"cheap:replace_no:{product_key}"),
    )
    b.adjust(1)
    return b.as_markup()
