# bot.py — MarkLogic MVP (pyTelegramBotAPI)
import os
import logging
from datetime import datetime
import telebot
from telebot import types

# ===== НАСТРОЙКИ =====
BOT_TOKEN = os.environ.get("BOT_TOKEN", "9122380957:AAHaKhjHAZSvZVh0rajbdiW5LvvCxMQ7Nx0")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "812080690"))

# ===== БАЗА ДАННЫХ =====
PRODUCTS_DB = {
    "6109": {"group": "Футболки, майки", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽ для ИП, до 500 000 ₽ для юрлиц",
             "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6110": {"group": "Свитеры, джемперы, кардиганы", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6203": {"group": "Брюки мужские", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6204": {"group": "Брюки, юбки женские", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6205": {"group": "Рубашки мужские", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6206": {"group": "Блузки, рубашки женские", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "3303": {"group": "Духи и туалетная вода", "date": "с 01.04.2024",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/perfume/"},
    "3304": {"group": "Косметика для кожи/макияжа", "date": "с 01.09.2026",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/cosmetics/"},
    "2106": {"group": "БАДы, пищевые добавки", "date": "с 01.09.2025",
             "fine": "до 500 000 ₽", "link": "https://chestnyznak.ru/markirovka/bady/"},
    "2202": {"group": "Безалкогольные напитки", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/water/"},
    "2204": {"group": "Вино, игристые вина", "date": "работает с 2022",
             "fine": "до 500 000 ₽", "link": "https://chestnyznak.ru/markirovka/alcohol/"},
    "4011": {"group": "Шины пневматические новые", "date": "работает с 2022",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/tires/"},
    "9404": {"group": "Подушки, одеяла, матрасы", "date": "с 01.09.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6115": {"group": "Колготки, чулки, носки", "date": "с 01.04.2025",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/legprom/"},
    "6401": {"group": "Обувь с верхом из резины/пластмассы", "date": "работает с 2022",
             "fine": "до 300 000 ₽", "link": "https://chestnyznak.ru/markirovka/shoes/"},
}

stats = {"total": 0, "users": set(), "yes": 0, "no": 0}

logging.basicConfig(level=logging.INFO)
bot = telebot.TeleBot(BOT_TOKEN)


@bot.message_handler(commands=["start"])
def cmd_start(message):
    text = (
        "🔍 <b>MarkLogic</b> — проверка товара на обязательную маркировку «Честный Знак».\n\n"
        "Введите код ТН ВЭД (4–10 цифр, например <code>6109</code> или <code>3303000000</code>).\n"
        "Я отвечу за секунду: нужно ли маркировать, с какой даты и какой штраф.\n\n"
        "⚠️ <i>Первые 5 проверок — бесплатно. Дальше — подписка 990 ₽/мес.</i>\n\n"
        "Команды:\n"
        "/help — помощь\n"
        "/groups — список всех товарных групп"
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML")


@bot.message_handler(commands=["help"])
def cmd_help(message):
    text = (
        "📖 <b>Как пользоваться:</b>\n\n"
        "1. Найдите код ТН ВЭД вашего товара (в договоре поставки, декларации).\n"
        "2. Введите первые 4 цифры в бота.\n"
        "3. Получите ответ: статус, дату, штраф, ссылку на закон.\n\n"
        "Если код не нашёлся — напишите в поддержку: @ilvlaa"
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML")


@bot.message_handler(commands=["groups"])
def cmd_groups(message):
    text = "📋 <b>Все товарные группы в базе:</b>\n\n"
    for code, info in sorted(PRODUCTS_DB.items()):
        text += f"<code>{code}</code> — {info['group']}\n"
    text += f"\nВсего групп: {len(PRODUCTS_DB)}"
    bot.send_message(message.chat.id, text, parse_mode="HTML")


@bot.message_handler(commands=["stats"])
def cmd_stats(message):
    if message.from_user.id != ADMIN_ID:
        return
    text = (
        f"📊 <b>Статистика MarkLogic</b>\n\n"
        f"Всего проверок: <b>{stats['total']}</b>\n"
        f"Уникальных пользователей: <b>{len(stats['users'])}</b>\n"
        f"Подлежит маркировке: {stats['yes']}\n"
        f"Не подлежит: {stats['no']}\n"
        f"Обновлено: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML")


@bot.message_handler(regexp=r"^\d{4,10}$")
def check_code(message):
    code_input = message.text.strip()
    code_short = code_input[:4]

    stats["total"] += 1
    stats["users"].add(message.from_user.id)

    found = None
    for code, info in PRODUCTS_DB.items():
        if code == code_short or code_input.startswith(code):
            found = (code, info)
            break

    if not found:
        stats["no"] += 1
        text = (
            f"❌ Код <code>{code_input}</code> не найден в базе.\n\n"
            "Возможные причины:\n"
            "• Товар не подлежит маркировке\n"
            "• Код введён неверно\n"
            "• Группа ещё не добавлена в базу\n\n"
            "👉 Напишите мне лично: @ilvlaa — проверю вручную бесплатно."
        )
        bot.send_message(message.chat.id, text, parse_mode="HTML")
        return

    stats["yes"] += 1
    code, info = found

    keyboard = types.InlineKeyboardMarkup(row_width=1)
    keyboard.add(
        types.InlineKeyboardButton("📢 Подписаться на уведомления", callback_data="subscribe"),
        types.InlineKeyboardButton("🔍 Проверить другой код", callback_data="check_another")
    )

    text = (
        f"✅ <b>Товар подлежит маркировке</b>\n\n"
        f"📦 Группа: <b>{info['group']}</b>\n"
        f"🔢 Код ТН ВЭД: <code>{code}</code>\n"
        f"📅 Срок: <b>{info['date']}</b>\n"
        f"💰 Штраф за нарушение: <b>{info['fine']}</b>\n\n"
        f"🔗 Официальный источник: {info['link']}\n\n"
        f"<i>⚠️ Информация носит справочный характер.</i>"
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=keyboard)


@bot.callback_query_handler(func=lambda c: c.data == "subscribe")
def subscribe(callback):
    text = (
        "📢 <b>Подписка на уведомления</b>\n\n"
        "Когда правила меняются или добавляются новые группы — я пришлю вам уведомление.\n\n"
        "💳 Стоимость: <b>990 ₽/мес</b>\n"
        "🎁 Первые 7 дней — бесплатно.\n\n"
        "Для оформления напишите: @ilvlaa\n"
        "Оплата: СБП по QR-коду (самозанятый, чек автоматически)."
    )
    bot.send_message(callback.message.chat.id, text, parse_mode="HTML")
    bot.answer_callback_query(callback.id)


@bot.callback_query_handler(func=lambda c: c.data == "check_another")
def check_another(callback):
    bot.send_message(callback.message.chat.id, "Введите следующий код ТН ВЭД 👇")
    bot.answer_callback_query(callback.id)


if __name__ == "__main__":
    logging.info("MarkLogic bot starting...")
    bot.infinity_polling()
