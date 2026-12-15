from html.parser import HTMLParser
import re
import unittest
from unittest.mock import patch

from telebot import types

from bot import create_bot, main
from marking import (
    EXCLUDED, GROUPS, GROUP_BY_CODE, MAX_CODES, OFFICIAL_CHECKER, Status, lookup,
    normalize_code,
)


class MarkingTests(unittest.TestCase):
    def test_catalogue_codes_are_unique_and_exact(self):
        codes = [code for group in GROUPS for code in group.codes]
        self.assertEqual(len(codes), len(GROUP_BY_CODE))
        self.assertTrue(all(re.fullmatch(r"[0-9]{10}", code) for code in codes))
        self.assertTrue(EXCLUDED.issubset(GROUP_BY_CODE))

    def test_verified_start_dates(self):
        for code, expected in {
            "3303001000": "01.10.2020",
            "3304100000": "01.10.2025",
            "3305100000": "01.07.2025",
            "3401110001": "01.05.2025",
            "8212101000": "01.12.2025",
        }.items():
            with self.subTest(code=code):
                result = lookup(code)
                self.assertEqual(result.status, Status.LISTED)
                self.assertEqual(result.group.rule.start, expected)

    def test_same_prefix_can_have_different_results(self):
        self.assertEqual(lookup("3304").status, Status.PARTIAL)
        self.assertEqual(lookup("3304100000").status, Status.LISTED)
        self.assertEqual(lookup("3304990000").status, Status.CONDITIONAL)
        self.assertEqual(lookup("3304999999").status, Status.UNKNOWN)
        self.assertEqual(lookup("3306100000").status, Status.LISTED)
        self.assertEqual(lookup("3306200000").status, Status.EXCLUDED)
        self.assertEqual(lookup("3401110000").status, Status.UNKNOWN)

    def test_code_normalization_preserves_leading_zeroes(self):
        self.assertEqual(normalize_code(" 0330\u00a0410\u202f000 "), "0330410000")
        for value in ("330", "33049900001", "20.42.12", "3305шампунь", "３３０４"):
            with self.subTest(value=value):
                self.assertIsNone(normalize_code(value))

    def test_start_requires_environment_token(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(SystemExit, "BOT_TOKEN"):
                main()


class TextReader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text = []

    def handle_data(self, data):
        self.text.append(data)


class BotTests(unittest.TestCase):
    def setUp(self):
        self.bot = create_bot("123456:offline-test", admin_id=42, pilot_contact="example", threaded=False)
        self.sender = {"id": 42, "is_bot": False, "first_name": "Offline"}
        self.update_id = 0
        self.send = self.enterContext(patch.object(self.bot, "send_message"))
        self.answer_callback = self.enterContext(patch.object(self.bot, "answer_callback_query"))
        self.enterContext(patch("telebot.apihelper._make_request", side_effect=AssertionError(
            "Tests must not contact Telegram."
        )))

    def message(self, text, chat_type="private", sender=None):
        return {
            "message_id": 1,
            "date": 1730000000,
            "chat": {"id": 42, "type": chat_type, "first_name": "Offline"},
            "from": sender or self.sender,
            "text": text,
        }

    def dispatch(self, **payload):
        self.update_id += 1
        self.bot.process_new_updates([types.Update.de_json(dict(update_id=self.update_id, **payload))])

    def receive(self, text, chat_type="private", sender=None):
        self.dispatch(message=self.message(text, chat_type, sender))
        return self.send.call_args.args[1] if self.send.call_args else None

    def test_start_and_pilot_offer(self):
        self.assertIn("MarkLogic", self.receive("/start"))
        reply_markup = self.send.call_args.kwargs["reply_markup"]
        self.assertEqual(reply_markup.keyboard[0][0].callback_data, "pilot")
        self.assertIn("сверки", self.receive("/pilot"))
        reply_markup = self.send.call_args.kwargs["reply_markup"]
        self.assertEqual(reply_markup.keyboard[0][0].url, "https://t.me/example")

    def test_single_conditional_lookup_explains_the_exception(self):
        reply = self.receive("3304 99 000 0")
        self.assertIn("Нужно уточнить характеристики", reply)
        self.assertIn("антимикробное", reply)
        self.assertIn("ПП РФ № 1681", reply)

    def test_batch_keeps_unknown_code_apart_from_exclusion(self):
        reply = self.receive("3306 20 000 0\n6402100000\n3305100000")
        self.assertIn("3306200000</code> — Код исключён из этой категории", reply)
        self.assertIn("6402100000</code> — В базе пилота нет такого кода", reply)
        self.assertIn("01.07.2025", reply)
        self.assertIn(OFFICIAL_CHECKER, reply)
        self.assertIn("Проверок с запуска процесса: 3", self.receive("/stats"))

    def test_invalid_row_is_identified_without_counting_a_check(self):
        self.assertIn("строки 3", self.receive("3305100000\n\nТовар"))
        self.assertIn("Проверок с запуска процесса: 0", self.receive("/stats"))

    def test_maximum_batch_fits_in_one_telegram_message(self):
        reply = self.receive("\n".join(["3305100000"] * MAX_CODES))
        self.assertEqual(self.send.call_count, 1)
        reader = TextReader()
        reader.feed(reply)
        utf16_length = len("".join(reader.text).encode("utf-16-le")) // 2
        self.assertLessEqual(utf16_length, 4096)
        self.assertIn(f"Проверок с запуска процесса: {MAX_CODES}", self.receive("/stats"))

    def test_oversize_batch_is_not_partially_counted(self):
        self.assertIn(f"до {MAX_CODES}", self.receive("\n".join(["3305100000"] * (MAX_CODES + 1))))
        self.assertIn("Проверок с запуска процесса: 0", self.receive("/stats"))

    def test_stats_are_available_to_configured_admin_only(self):
        self.receive("/stats", sender={**self.sender, "id": 99})
        self.send.assert_not_called()
        self.assertIn("Проверок с запуска процесса", self.receive("/stats"))

    def test_legacy_subscription_button_routes_to_current_pilot(self):
        self.dispatch(callback_query={
            "id": "offline-callback",
            "from": self.sender,
            "chat_instance": "offline",
            "message": self.message("Старая карточка"),
            "data": "subscribe",
        })
        self.answer_callback.assert_called_once_with("offline-callback")
        self.assertIn("сверки", self.send.call_args.args[1])
        self.assertNotIn("подписка", self.send.call_args.args[1].lower())

    def test_group_messages_are_not_treated_as_sku_lists(self):
        self.receive("3305100000", chat_type="group")
        self.send.assert_not_called()
