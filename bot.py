"""Telegram-бот MarkLogic для предварительной сверки маркировки."""
from collections import Counter
import logging
import os
import re
from threading import Lock

import telebot
from telebot import types

from marking import (
    GROUPS, GROUP_BY_CODE, MAX_CODES, OFFICIAL_CHECKER, RULES_REVIEWED_ON,
    Result, Status, lookup, normalize_code,
)


OFFICIAL_LINK = f'<a href="{OFFICIAL_CHECKER}">Проверить в «Честном Знаке»</a>'
INPUT_HELP = (
    "Отправьте 10 цифр ТН ВЭД ЕАЭС, например <code>3305 10 000 0</code>. "
    f"Можно проверить до {MAX_CODES} кодов за раз — по одному на строку. "
    "По короткому коду бот подскажет, когда нужны все 10 цифр."
)


def render_result(result: Result) -> str:
    lines = [f"<code>{result.code}</code> · <b>{result.status.value}</b>"]
    group = result.group
    if group:
        lines.append(group.title)
    if result.status == Status.PARTIAL:
        lines.append("Пришлите 10 цифр из декларации или карточки товара.")
    if result.status == Status.UNKNOWN:
        lines.append("Сверьте написание и воспользуйтесь официальной проверкой.")
    if result.detail:
        lines.append(result.detail)
    if group and result.status in (Status.LISTED, Status.CONDITIONAL):
        lines.extend((
            f"Начало обязательного нанесения для подпадающих товаров — {group.rule.start}.",
            group.rule.verification,
        ))
    if group and result.status != Status.PARTIAL:
        lines.append(f'<a href="{group.rule.url}">{group.rule.law}</a> · сверено {RULES_REVIEWED_ON}')
    lines.append(OFFICIAL_LINK)
    return "\n\n".join(lines)


def render_batch(results: list[Result]) -> str:
    lines = [f"<b>Сверка кодов — {len(results)}</b>"]
    for result in results:
        row = f"<code>{result.code}</code> — {result.status.value}"
        if result.group and result.status != Status.PARTIAL:
            rule = result.group.rule
            label = "Основание" if result.status == Status.EXCLUDED else rule.start
            row += f' · <a href="{rule.url}">{label}</a>'
        lines.append(row)
    lines.extend((
        "",
        "Даты указаны для подпадающих товаров. Отправьте код отдельно, чтобы "
        f"посмотреть конкретный пункт акта и условия. Правила сверены {RULES_REVIEWED_ON}.",
        OFFICIAL_LINK,
    ))
    return "\n".join(lines)


def create_bot(
    token: str,
    *,
    admin_id: int | None = None,
    pilot_contact: str | None = None,
    threaded: bool = True,
) -> telebot.TeleBot:
    bot = telebot.TeleBot(
        token, parse_mode="HTML", disable_web_page_preview=True, threaded=threaded,
    )
    stats: Counter[Status] = Counter()
    stats_lock = Lock()
    pilot_button = None
    if pilot_contact:
        pilot_button = types.InlineKeyboardMarkup()
        pilot_button.add(types.InlineKeyboardButton(
            "Запросить сверку ассортимента", callback_data="pilot",
        ))

    @bot.message_handler(commands=["start"], chat_types=["private"])
    def cmd_start(message: types.Message) -> None:
        bot.send_message(
            message.chat.id,
            "<b>MarkLogic — проверка маркировки для закупки и ввоза</b>\n\n"
            "Пилот охватывает косметику, парфюмерию, отдельную бытовую химию и бритвы. "
            "Бот покажет нормативный источник и подскажет, что проверить по товару.\n\n"
            f"{INPUT_HELP}\n\n/groups — покрытие · /help — помощь",
            reply_markup=pilot_button,
        )

    @bot.message_handler(commands=["help"], chat_types=["private"])
    def cmd_help(message: types.Message) -> None:
        bot.send_message(
            message.chat.id,
            f"{INPUT_HELP}\n\n"
            "Код из перечня — основание сверить условия. Описание и упаковка товара, "
            "ОКПД2 и история партии могут влиять на применимость правил.\n\n"
            f"{OFFICIAL_LINK}",
        )

    @bot.message_handler(commands=["groups"], chat_types=["private"])
    def cmd_groups(message: types.Message) -> None:
        groups = "\n".join(f"• {group.title} ({len(group.codes)})" for group in GROUPS)
        bot.send_message(
            message.chat.id,
            f"<b>Покрытие пилота — {len(GROUP_BY_CODE)} полных кодов</b>\n"
            "Включая коды, для которых проверяются исключения.\n\n"
            f"{groups}\n\n"
            f"Нормы сверены {RULES_REVIEWED_ON}. Для других товаров — {OFFICIAL_LINK}.",
        )

    @bot.message_handler(commands=["stats"], chat_types=["private"])
    def cmd_stats(message: types.Message) -> None:
        if message.from_user is None or message.from_user.id != admin_id:
            return
        with stats_lock:
            snapshot = stats.copy()
        breakdown = "\n".join(f"{status.value} — {snapshot[status]}" for status in Status)
        bot.send_message(
            message.chat.id, f"Проверок с запуска процесса: {snapshot.total()}\n\n{breakdown}",
        )

    @bot.message_handler(commands=["pilot"], chat_types=["private"])
    def cmd_pilot(message: types.Message) -> None:
        if pilot_contact is None:
            bot.send_message(message.chat.id, "Контакт для сверки ассортимента пока не подключён.")
            return

        action = types.InlineKeyboardMarkup()
        action.add(types.InlineKeyboardButton("Открыть контакт", url=f"https://t.me/{pilot_contact}"))
        bot.send_message(
            message.chat.id,
            "Для предварительной сверки подготовьте до трёх обезличенных строк: "
            "ТН ВЭД, наименование, назначение и сведения об упаковке. "
            "Если известны ОКПД2 и плановая дата ввоза, укажите их. "
            "Объём, срок и условия полной сверки можно обсудить отдельно.",
            reply_markup=action,
        )

    @bot.callback_query_handler(func=lambda call: call.data in {"pilot", "subscribe", "check_another"})
    def handle_button(call: types.CallbackQuery) -> None:
        bot.answer_callback_query(call.id)
        if not call.message or call.message.chat.type != "private":
            return
        if call.data == "check_another":
            bot.send_message(call.message.chat.id, INPUT_HELP)
        else:
            cmd_pilot(call.message)

    @bot.message_handler(
        content_types=["text"], chat_types=["private"],
        func=lambda message: bool(message.text and not message.text.startswith("/")),
    )
    def check_codes(message: types.Message) -> None:
        lines = [
            (row, line) for row, line in enumerate(message.text.splitlines(), start=1)
            if line.strip()
        ]
        if not lines or len(lines) > MAX_CODES:
            bot.send_message(message.chat.id, INPUT_HELP)
            return

        codes = []
        invalid = []
        for row, line in lines:
            code = normalize_code(line)
            if code is None:
                invalid.append(str(row))
            else:
                codes.append(code)

        if invalid:
            rows = ", ".join(invalid)
            bot.send_message(
                message.chat.id, f"Проверьте строки {rows}. В каждой должен быть один код.\n\n{INPUT_HELP}",
            )
            return

        results = [lookup(code) for code in codes]
        with stats_lock:
            stats.update(result.status for result in results)
        text = render_result(results[0]) if len(results) == 1 else render_batch(results)
        bot.send_message(message.chat.id, text, reply_markup=pilot_button)

    return bot


def main() -> None:
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Задайте действующий BOT_TOKEN в переменных окружения.")
    contact = os.environ.get("PILOT_CONTACT", "").strip().removeprefix("@") or None
    if contact and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,31}", contact):
        raise SystemExit("В PILOT_CONTACT укажите username в Telegram, например @example.")
    admin = os.environ.get("ADMIN_ID", "").strip()
    if admin and not re.fullmatch(r"[1-9][0-9]{0,15}", admin):
        raise SystemExit("В ADMIN_ID укажите числовой Telegram ID.")

    logging.basicConfig(level=logging.INFO)
    logging.info("MarkLogic starting with %s catalogue codes", len(GROUP_BY_CODE))
    bot = create_bot(token, admin_id=int(admin) if admin else None, pilot_contact=contact)
    bot.infinity_polling(skip_pending=False, allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
