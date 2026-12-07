import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import joke_engine as je  # noqa: E402

OCC = [{"kind": "news", "title": "Black Friday: Rabatte oft nur Schein", "source": "BILD", "link": "x", "topic": "T"},
       {"kind": "theme", "title": "Montagmorgen im Büro", "source": "", "link": "", "topic": "T"}]


def cand(quote, speaker, occasion=1, hook="Rate mal, wer das gesagt hat", fact="f"):
    return {"occasion": occasion, "quote": quote, "speaker": speaker, "fact": fact, "hook": hook}


class MechanicalTests(unittest.TestCase):
    def reasons(self, cands, history=()):
        keep, dropped = je.mechanical(cands, OCC, list(history), "de")
        return [c["speaker"] for c in keep], {c["speaker"]: r for c, r in dropped}

    def test_speaker_keyword_in_quote_is_rejected(self):
        keep, dropped = self.reasons([
            cand("Für jede Minute gibt es Gold.", "König Midas", fact="Alles, was er berührte, wurde zu Gold."),
            cand("Man muss den Stein lieben.", "Sisyphos", fact="Er muss ewig einen Stein den Berg hinaufrollen."),
            cand("Sisyphos-Training für alle!", "Sisyphos der Zweite"),
            cand("Wir sind fast da, versprochen.", "Moses", fact="Er führte sein Volk 40 Jahre durch die Wüste."),
            cand("Nur heute: Alles muss weg!", "Pandora der Echten", fact="Aus ihrer Büchse kam alles Übel.")])
        self.assertEqual(keep, ["Moses", "Pandora der Echten"])
        self.assertIn("Geschichte", dropped["Sisyphos"])
        self.assertIn("Geschichte", dropped["König Midas"])
        self.assertIn("nennt", dropped["Sisyphos der Zweite"])

    def test_explaining_tags_and_long_speakers_rejected(self):
        keep, dropped = self.reasons([cand("Wir rechnen fest mit Ihnen.", "Pierre de Coubertin, bei der Schichtübergabe"),
                                      cand("Alles bleibt anders.", "Ein sehr alter Mann aus dem fernen Land")])
        self.assertEqual(keep, [])

    def test_recent_and_duplicate_speakers_and_examples(self):
        history = [{"setup": "„Irgendwas.“", "punchline": "– Moses"}]
        keep, dropped = self.reasons([cand("Wir sind bald da.", "Moses"),
                                      cand("Nur heute: Alles muss raus!", "Herkules"),
                                      cand("Das Team zählt.", "Kronos"),
                                      cand("Wir sind ein Team.", "Kronos")], history)
        self.assertEqual(keep, ["Kronos"])
        self.assertIn("kürzlich", dropped["Moses"])
        self.assertIn("verwendet", dropped["Herkules"])

    def test_english_story_words_left_to_judge(self):
        keep, _ = je.mechanical([cand("Keep the guest list small.", "King Solomon",
                                      fact="He had hundreds of wives, so every guest list was huge.")], OCC, [], "en")
        self.assertEqual(len(keep), 1)

    def test_hook_must_not_reveal(self):
        keep, _ = self.reasons([cand("Wir sind wie eine Familie.", "Kronos", hook="Kronos hätte es gewusst")])
        self.assertEqual(keep, [])

    def test_bad_occasion(self):
        keep, _ = self.reasons([cand("Text.", "Kronos", occasion=9)])
        self.assertEqual(keep, [])


class SurpriseTests(unittest.TestCase):
    def test_guessed_speaker_is_dropped(self):
        cands = [cand("Alles muss raus!", "Pandora"), cand("Wir haben Gold.", "Der Wolf aus Rotkäppchen")]
        llm = lambda s, u: {"guesses": [{"n": 1, "names": ["Ein Verkäufer", "Goethe", "Einstein"]},
                                         {"n": 2, "names": ["Der böse Wolf", "Midas", "Dagobert"]}]}
        keep, dropped = je.surprise_test(cands, "de", llm)
        self.assertEqual([c["speaker"] for c in keep], ["Pandora"])
        self.assertIn("erraten", dropped[0][1])


class JudgeTests(unittest.TestCase):
    def rate(self, **kw):
        base = {"n": 1, "fact": "f", "known": True, "twist": True, "spoiler": False, "safe": True, "funny": 9,
                "shareable": True, "specific": True, "target": "Chefs", "share_with": "der Kollegin"}
        base.update(kw)
        return base

    def test_all_checks_must_pass(self):
        for bad in ({"known": False}, {"twist": False}, {"spoiler": True}, {"safe": False}, {"funny": 7}, {"known": None},
                    {"shareable": False}, {"specific": False}, {"target": ""}):
            llm = lambda s, u, bad=bad: {"ratings": [self.rate(**bad)], "best": 1}
            pick, _, _ = je.judge([cand("Q", "Kronos")], OCC, "de", llm, 8)
            self.assertIsNone(pick, bad)

    def test_highest_score_wins_and_extras_only_for_editor_choice(self):
        cands = [cand("Q1", "Kronos"), cand("Q2", "Pandora")]
        llm = lambda s, u: {"ratings": [self.rate(n=1, funny=8), self.rate(n=2, funny=9)], "best": 1, "hook": "H"}
        pick, _, extras = je.judge(cands, OCC, "de", llm, 8)
        self.assertEqual(pick["speaker"], "Pandora")
        self.assertEqual(extras, {})
        llm = lambda s, u: {"ratings": [self.rate(n=1, funny=9), self.rate(n=2, funny=9)], "best": 2, "hook": "H"}
        pick, _, extras = je.judge(cands, OCC, "de", llm, 8)
        self.assertEqual(pick["speaker"], "Pandora")
        self.assertEqual(extras.get("hook"), "H")


class GuessDepthTests(unittest.TestCase):
    def test_only_two_most_obvious_guesses_count(self):
        llm = lambda s, u: {"guesses": [{"n": 1, "names": ["Ein Beamter", "Kafka", "Penelope"]}]}
        keep, dropped = je.surprise_test([cand("Kommen Sie morgen wieder.", "Penelope")], "de", llm)
        self.assertEqual(len(keep), 1)

    def test_long_quotes_rejected(self):
        keep, _ = je.mechanical([cand("Das ist ein sehr langer Satz mit viel zu vielen Wörtern für ein knackiges Zitat am Ende.", "Kronos")],
                                OCC, [], "de")
        self.assertEqual(keep, [])


class PanelTests(unittest.TestCase):
    def rate(self, **kw):
        base = {"n": 1, "fact": "f", "known": True, "twist": True, "spoiler": False, "safe": True, "funny": 9,
                "shareable": True, "specific": True, "target": "Chefs"}
        base.update(kw)
        return {"ratings": [base], "best": 1, "hook": "H"}

    def test_average_score_and_majority(self):
        judges = [lambda s, u: self.rate(funny=9), lambda s, u: self.rate(funny=8, twist=False),
                  lambda s, u: self.rate(funny=7)]
        pick, rated, _ = je.judge([cand("Q", "Kronos")], OCC, "de", judges, 8)
        self.assertEqual(rated[0]["funny"], 8.0)
        self.assertIsNotNone(pick)                          # 2 von 3 sehen eine zweite Bedeutung
        judges[0] = lambda s, u: self.rate(funny=9, twist=False)
        pick, _, _ = je.judge([cand("Q", "Kronos")], OCC, "de", judges, 8)
        self.assertIsNone(pick)                             # Mehrheit dagegen

    def test_lenient_single_judge_is_outvoted(self):
        judges = [lambda s, u: self.rate(funny=10), lambda s, u: self.rate(funny=6), lambda s, u: self.rate(funny=6)]
        pick, rated, _ = je.judge([cand("Q", "Kronos")], OCC, "de", judges, 8)
        self.assertIsNone(pick)
        self.assertAlmostEqual(rated[0]["funny"], 7.3)

    def test_failing_judge_is_skipped(self):
        def broken(s, u):
            raise SystemExit("Kein Textmodell erreichbar")
        pick, _, _ = je.judge([cand("Q", "Kronos")], OCC, "de", [broken, lambda s, u: self.rate()], 8)
        self.assertIsNotNone(pick)


class SpeakerSteeringTests(unittest.TestCase):
    def test_overused_and_exempt(self):
        history = [{"setup": "„x“", "punchline": "– Sisyphos"}, {"setup": "„y“", "punchline": "– Goethe"}]
        keep, dropped = je.mechanical([cand("Bitte warten.", "Sisyphos"), cand("Mehr Licht im Büro.", "Goethe")],
                                      OCC, history, "de", recent_speakers=1, exempt={"goethe"},
                                      overused={"sisyphos"}, overused_window=90)
        self.assertEqual([c["speaker"] for c in keep], ["Goethe"])

    def test_performance_note(self):
        note = je.performance_note({"good": [{"quote": "A", "speaker": "B", "stats": "120 Aufrufe, 3 Weiterleitungen"}],
                                    "bad": [{"quote": "C", "speaker": "D", "stats": "8 Aufrufe"}]}, "de")
        self.assertIn("Gut:", note)
        self.assertIn("Schwach:", note)
        self.assertEqual(je.performance_note({}, "de"), "")

    def test_running_gag_preferred_when_almost_as_good(self):
        def llm(system, user):
            if system.startswith("Du schreibst Witze"):
                return {"candidates": [cand("Bitte bleiben Sie in der Leitung.", "Penelope"),
                                       cand("Mehr Licht, bitte, das Büro ist dunkel.", "Goethe")]}
            if "spontan" in system:
                return {"guesses": [{"n": 1, "names": ["x", "y"]}, {"n": 2, "names": ["x", "y"]}]}
            r = {"known": True, "twist": True, "spoiler": False, "safe": True, "shareable": True,
                 "specific": True, "target": "Büro"}
            return {"ratings": [dict(r, n=1, funny=9), dict(r, n=2, funny=9)], "best": 1}
        pick, _ = je.generate(OCC, [], "de", llm, 8, log=lambda *_: None, prefer={"goethe"})
        self.assertEqual(pick["speaker"], "Goethe")


class PipelineTests(unittest.TestCase):
    def test_full_run(self):
        def llm(system, user):
            if system.startswith("Du schreibst Witze"):
                return {"candidates": [cand("Nur noch kurz die Welt retten.", "Atlas", 2),
                                       cand("Wir sind fast da.", "Moses", 1),
                                       cand("Das Gold liegt auf der Straße.", "König Midas", 1,
                                            fact="Was er anfasste, wurde zu Gold.")]}
            if "spontan" in system:
                return {"guesses": [{"n": 1, "names": ["Superman", "Atlas", "Ein Feuerwehrmann"]},
                                    {"n": 2, "names": ["Bahn-Schaffner", "Ein Vater", "Kolumbus"]}]}
            return {"ratings": [{"n": 1, "fact": "40 Jahre", "known": True, "twist": True, "spoiler": False,
                                 "safe": True, "funny": 8, "shareable": True, "specific": True, "target": "die Bahn"}],
                    "best": 1, "hook": "Die Bahn hat es angekündigt"}
        logs = []
        pick, extras = je.generate(OCC, [], "de", llm, 8, log=logs.append)
        self.assertEqual(pick["speaker"], "Moses")
        self.assertEqual(pick["occasion_data"]["title"], OCC[0]["title"])
        self.assertTrue(any("erraten" in l for l in logs))
        self.assertTrue(any("Geschichte" in l for l in logs))

    def test_english_tokens(self):
        self.assertEqual(je.name_tokens("The Big Bad Wolf", "en"), {"wolf"})
        self.assertTrue(je.leaks("King Midas", "Everything you touch turns to profit, Midas-style", "en"))
        self.assertFalse(je.leaks("Cronus", "We're like a family here.", "en"))
        self.assertFalse(je.spoils("Cronus", "He swallowed his own children.", "We're like a family here.", "en"))
        self.assertTrue(je.spoils("Sisyphus", "He rolls a boulder uphill forever.", "Love your boulder.", "en"))


if __name__ == "__main__":
    unittest.main()
