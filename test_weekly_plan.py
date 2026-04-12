import importlib
import sys
import types
import unittest
from datetime import datetime


def import_bot_with_mocks():
    telegram = types.ModuleType("telegram")
    telegram.InlineKeyboardButton = object
    telegram.InlineKeyboardMarkup = object

    telegram_ext = types.ModuleType("telegram.ext")
    telegram_ext.Updater = object
    telegram_ext.CommandHandler = object
    telegram_ext.CallbackQueryHandler = object

    feedparser = types.ModuleType("feedparser")
    feedparser.parse = lambda *_args, **_kwargs: types.SimpleNamespace(entries=[])

    requests = types.ModuleType("requests")
    requests.post = lambda *_args, **_kwargs: None

    dotenv = types.ModuleType("dotenv")
    dotenv.load_dotenv = lambda: None

    sys.modules["telegram"] = telegram
    sys.modules["telegram.ext"] = telegram_ext
    sys.modules["feedparser"] = feedparser
    sys.modules["requests"] = requests
    sys.modules["dotenv"] = dotenv

    if "bot" in sys.modules:
        return importlib.reload(sys.modules["bot"])
    return importlib.import_module("bot")


class WeeklyPlanMessageTests(unittest.TestCase):
    def setUp(self):
        self.bot = import_bot_with_mocks()

    def test_build_weekly_plan_message_uses_correct_day_and_text(self):
        message = self.bot.build_weekly_plan_message(datetime(2026, 4, 13))
        self.assertIn("الاثنين", message)
        self.assertIn("تحديد أهداف الأسبوع", message)

    def test_weekly_plan_contains_all_week_days(self):
        self.assertEqual(set(self.bot.WEEKLY_PLAN.keys()), set(range(7)))


if __name__ == "__main__":
    unittest.main()
