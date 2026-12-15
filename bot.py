# bot.py — MarkLogic MVP (Готов к запуску)
# Зависимости: pip install aiogram

import asyncio
import logging
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# ===== ВАШИ НАСТРОЙКИ =====
   import os
   
   BOT_TOKEN = os.environ.get("BOT_TOKEN", "9122380957:AAHaKhjHAZSvZVh0rajbdiW5LvvCxMQ7Nx0")
   ADMIN_ID = int(os.environ.get("ADMIN_ID", "812080690"))

# ===== БАЗА ДАННЫХ ТОВАРНЫХ ГРУПП (MVP) =====
PRODUCTS_DB = {
    "6109": {"group": "Футболки, майки", "status": "ДА", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽ для ИП, до 500 000 ₽ для юрлиц",
             "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6110": {"group": "Свитеры, джемперы, кардиганы", "status": "ДА", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6203": {"group": "Брюки мужские", "status": "ДА", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6204": {"group": "Брюки, юбки женские", "status": "ДА", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "3303": {"group": "Духи и туалетная вода", "status": "ДА", "date": "с 01.04.2024",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/perfume/"},
    "3304": {"group": "Косметика для кожи/макияжа", "status": "ДА", "date": "с 01.09.2026",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/cosmetics/"},
    "2106": {"group": "БАДы, пищевые добавки", "status": "ДА", "date": "с 01.09.2025",
             "fine": "до 500 000 ₽", "link": "https://chestnyznak.ru/markirovka/bady/"},
    "2202": {"group": "Безалкогольные напитки", "status": "ДА", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/water/"},
    "4011": {"group": "Шины пневматические новые", "status": "ДА", "date": "работает с 2022",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/tires/"},
    "6401": {"group": "Обувь с верхом из резины/пластмассы", "status": "ДА", "date": "работает с 2022",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/shoes/"},
}

# ===== СЧЁТЧИКИ =====
stats = {"total_checks": 0, "users_today": set(), "yes_count": 0, "no_count": 0}

# ===== ИНИЦИАЛИЗАЦИЯ =====
logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ===== ХЕНДЛЕРЫ =====
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    text = (
        "🔍 <b>MarkLogic</b> — проверка товара на обязательную маркировку «Честный Знак».\n\n"
        "Введите код ТН ВЭД (4–10 цифр, например <code>6109</code> или <code>3303000000</code>).\n"
        "Я отвечу за секунду: нужно ли маркировать, с какой даты и какой штраф.\n\n"
        "⚠️ <i>Первые 5 проверок — бесплатно. Дальше — подписка 990 ₽/мес.</i>\n\n"
        "Команды:\n/help — помощь\n/groups — список всех товарных групп"
    )
    await message.answer(text, parse_mode="HTML")

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    text = (
        "📖 <b>Как пользоваться:</b>\n\n"
        "1. Найдите код ТН ВЭД вашего товара (в договоре поставки, декларации).\n"
        "2. Введите первые 4 цифры в бота.\n"
        "3. Получите ответ: статус, дату, штраф, ссылку на закон.\n\n"
        "Если код не нашёлся — напишите в поддержку: @ваш_ник_в_telegram"
    )
    await message.answer(text, parse_mode="HTML")

@dp.message(Command("groups"))
async def cmd_groups(message: types.Message):
    text = "📋 <b>Все товарные группы в базе:</b>\n\n"
    for code, info in sorted(PRODUCTS_DB.items()):
        text += f"<code>{code}</code> — {info['group']}\n"
    text += f"\nВсего групп: {len(PRODUCTS_DB)}"
    await message.answer(text, parse_mode="HTML")

@dp.message(Command("stats"))
async def cmd_stats(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    text = (
        f"📊 <b>Статистика MarkLogic</b>\n\n"
        f"Всего проверок: <b>{stats['total_checks']}</b>\n"
        f"Уникальных пользователей сегодня: <b>{len(stats['users_today'])}</b>\n"
        f"Подлежит маркировке: {stats['yes_count']}\n"
        f"Не подлежит: {stats['no_count']}\n"
        f"Обновлено: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    )
    await message.answer(text, parse_mode="HTML")

@dp.message(F.text.regexp(r"^\d{4,10}$"))
async def check_code(message: types.Message):
    code_input = message.text.strip()
    code_short = code_input[:4]

    stats["total_checks"] += 1
    stats["users_today"].add(message.from_user.id)

    found = None
    for code, info in PRODUCTS_DB.items():
        if code == code_short or code_input.startswith(code):
            found = (code, info)
            break

    if not found:
        stats["no_count"] += 1
        text = (
            f"❌ Код <code>{code_input}</code> не найден в базе.\n\n"
            "Возможные причины:\n"
            "• Товар не подлежит маркировке\n"
            "• Код введён неверно\n"
            "• Группа ещё не добавлена в базу\n\n"
            "👉 Напишите мне лично: @ваш_ник_в_telegram — проверю вручную бесплатно."
        )
        await message.answer(text, parse_mode="HTML")
        return

    stats["yes_count"] += 1
    code, info = found

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Подписаться на уведомления об изменениях", callback_data="subscribe")],
        [InlineKeyboardButton(text="🔍 Проверить другой код", callback_data="check_another")]
    ])

    text = (
        f"✅ <b>Товар подлежит маркировке</b>\n\n"
        f"📦 Группа: <b>{info['group']}</b>\n"
        f"🔢 Код ТН ВЭД: <code>{code}</code>\n"
        f"📅 Срок: <b>{info['date']}</b>\n"
        f"💰 Штраф за нарушение: <b>{info['fine']}</b>\n\n"
        f"🔗 Официальный источник: {info['link']}\n\n"
        f"<i>⚠️ Информация носит справочный характер.</i>"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)

@dp.callback_query(F.data == "subscribe")
async def subscribe(callback: types.CallbackQuery):
    text = (
        "📢 <b>Подписка на уведомления</b>\n\n"
        "Когда правила меняются или добавляются новые группы — я пришлю вам уведомление.\n\n"
        "💳 Стоимость: <b>990 ₽/мес</b>\n"
        "🎁 Первые 7 дней — бесплатно.\n\n"
        "Для оформления напишите: @ваш_ник_в_telegram\n"
        "Оплата: СБП по QR-коду (самозанятый, чек автоматически)."
    )
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data == "check_another")
async def check_another(callback: types.CallbackQuery):
    await callback.message.answer("Введите следующий код ТН ВЭД 👇")
    await callback.answer()

# ===== ЗАПУСК =====
async def main():
    logging.info("MarkLogic bot starting...")
    # Убираем предупреждение о webhooks, если используем polling
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
