import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services.timing import with_voice_fallback, measure


class SpeechTests(unittest.TestCase):
    def test_move_prompt(self):
        app = AppTest.from_file("app.py").run()
        prompt = "Use approximately 550 spoken words and 10 scenes."
        app.text_area[0].input(prompt).run()
        next(
            b for b in app.button if b.label.startswith("Move instructions")
        ).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio[0].value, "AI planner")
        self.assertEqual(app.text_area[0].value, prompt)

    def test_outage(self):
        cache = {}
        with patch(
            "services.timing.generate_voice",
            side_effect=RuntimeError("Speech unavailable"),
        ) as edge:

            def run(voice):
                return [
                    measure(dict(narration=text), "English", voice, 5, cache)
                    for text in ["Force changes motion.", "Watch the ball roll."]
                ]

            tracks, voice = with_voice_fallback("Female Teacher", run, lambda msg: None)
            self.assertEqual(voice, "Offline voice")
            self.assertTrue(
                all(t[0].startswith(b"RIFF") and t[1] > 0.1 for t in tracks)
            )
            self.assertEqual(run(voice), tracks)
            edge.assert_called_once()

    def test_unrelated_error(self):
        with self.assertRaisesRegex(RuntimeError, "planning"):
            with_voice_fallback(
                "Male Teacher", lambda v: self.fail_planning(), lambda msg: None
            )

    def fail_planning(self):
        raise RuntimeError("planning")
