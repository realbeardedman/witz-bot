import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import deadpan as bot  # noqa: E402


def fake_feed(titles):
    now = time.gmtime()
    return lambda url: types.SimpleNamespace(entries=[
        {"title": f"{t} - AP News", "link": f"https://example.org/{i}", "source": {"title": "AP News"},
         "published_parsed": now} for i, t in enumerate(titles)])


def fake_llm(funny=9, occasion=1):
    def llm(system, user):
        if system.startswith("You write jokes"):
            return {"candidates": [{"occasion": occasion, "quote": "Please hold, your call is important to us.",
                                    "speaker": "Penelope", "fact": "She waited twenty years for Odysseus.",
                                    "hook": "The most honest customer service line"}]}
        if "spontaneously" in system:
            return {"guesses": [{"n": 1, "names": ["A call center agent", "Kafka", "Job"]}]}
        return {"ratings": [{"n": 1, "fact": "waited 20 years", "known": True, "twist": True, "spoiler": False,
                             "safe": True, "funny": funny}], "best": 1, "hook": "The most honest hold message",
                "send_to": "Someone who is still on hold", "comment_question": "Longest hold ever?",
                "teaser": "Finally, an honest hold message."}
    return llm


class EnglishBotTests(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.object(bot, "render", lambda c, *a, **k: 12.0),
                  mock.patch.object(bot, "save_json", lambda *a, **k: None)):
            p.start()
            self.addCleanup(p.stop)

    def run_bot(self, funny=9, evergreen=False):
        cfg = {"topics": bot.CFG["topics"][:1],
               "evergreen": [{"title": "Customer service hold music", "topic": bot.CFG["topics"][0]["name"]}]
               if evergreen else []}
        feed = fake_feed([] if evergreen else ["Airline adds hold music to boarding"])
        with mock.patch.object(bot, "llm", fake_llm(funny)), mock.patch.object(bot.feedparser, "parse", feed), \
             mock.patch.dict(bot.CFG, cfg):
            return bot.make_joke([], set())

    def test_english_format(self):
        c = self.run_bot()
        self.assertEqual(c["setup"], "“Please hold, your call is important to us.”")
        self.assertEqual(c["punchline"], "— Penelope")
        self.assertEqual(c["send_to"], "someone who is still on hold")
        self.assertIn("📰 Airline adds hold music to boarding (AP News)", c["caption"])
        self.assertLessEqual(c["caption"].split("\n")[-1].count("#"), 5)

    def test_theme_has_no_source_line(self):
        c = self.run_bot(evergreen=True)
        self.assertEqual(c["source"], "")
        self.assertNotIn("📰", c["caption"])

    def test_low_score_rejected(self):
        self.assertIsNone(self.run_bot(funny=7))


if __name__ == "__main__":
    unittest.main()
