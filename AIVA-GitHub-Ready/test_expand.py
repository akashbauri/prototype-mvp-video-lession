import unittest
from unittest.mock import patch
from services.expand import extend, original_scenes
from services.timing import allocate


class CompletionTests(unittest.TestCase):
    def test_all_lengths(self):
        for t in [120, 180, 240, 300]:
            counts = allocate([t * 0.2, t * 0.32, t * 0.46], t)
            self.assertEqual(sum(counts), 24 * t)

    def test_preserve(self):
        for text in [
            "  A.\n\n\nB.  ",
            "जल चक्र।  জলচক্র। " * 100,
            "\n\nHello,  world.\r\n\r\nKeep me.\n",
        ]:
            self.assertEqual(
                "".join(s["narration"] for s in original_scenes(text)), text
            )

    def run_plan(self, text, provider="Groq"):
        return extend(
            text,
            120,
            "English",
            "Captions only",
            0,
            "Class 5",
            "Science",
            provider,
            "Water cycle",
            {},
        )

    @patch("services.expand.evidence")
    def test_skip(self, lookup):
        source = "Water flows. " * 130
        scenes, a, b = self.run_plan(source)
        self.assertEqual(a, b)
        lookup.assert_not_called()
        with self.assertRaises(ValueError):
            self.run_plan(source * 2)
        lookup.assert_not_called()

    @patch("services.expand.search", return_value=[])
    def test_missing_sources(self, lookup):
        with self.assertRaisesRegex(RuntimeError, "Wikipedia"):
            self.run_plan("Water flows.")

    @patch("services.expand.ask")
    @patch("services.expand.search")
    def test_append(self, search, ask):
        source = "Rain falls. " * 111
        search.return_value = [
            dict(
                title="Water cycle",
                url="https://en.wikipedia.org/?curid=1",
                excerpt="Rain is precipitation.",
            )
        ]
        addition = "Water can also enter rivers as snow melts on a mountain. It flows downhill and reaches a stream. On the way some water soaks into the soil, where roots take it up and carry it into plants."
        ask.return_value = {
            "scenes": [dict(narration=addition, reference=1, heading="Snow melt")]
        }
        scenes, a, b = self.run_plan(source)
        self.assertEqual("".join(s["narration"] for s in scenes[:-1]), source)
        self.assertEqual(scenes[-1]["narration"], addition)
        self.assertEqual(scenes[-1]["reference"]["title"], "Water cycle")
        self.assertGreater(b, a)
        self.assertLess(abs(b - 120), 2)

    @patch(
        "services.expand.ask",
        return_value={"scenes": [dict(reference=8, narration="Invalid source.")]},
    )
    @patch("services.expand.search", return_value=[dict(excerpt="test")])
    def test_reject_false_reference(self, *_):
        with self.assertRaisesRegex(ValueError, "sourced"):
            self.run_plan("Water flows.")

    def test_review_ui(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file("app.py", default_timeout=25).run()
        next(x for x in app.selectbox if x.label == "Narration").select("Captions only")
        next(x for x in app.selectbox if x.label.startswith("Complete short")).select(
            "Groq"
        )
        app.select_slider[0].set_value(2)
        app.text_area[0].input("Rain falls. " * 111)
        app.run()
        next(x for x in app.text_input if x.label.startswith("Search topic")).input(
            "Water cycle"
        )
        with patch(
            "services.expand.search",
            return_value=[
                dict(
                    title="Water cycle",
                    url="https://en.wikipedia.org/?curid=1",
                    excerpt="Rain is precipitation.",
                )
            ],
        ), patch(
            "services.expand.ask",
            return_value={
                "scenes": [
                    dict(
                        narration="Rainwater moves across fields and enters a river. Some water sinks into the soil, where it can reach the roots of a plant. The roots absorb this water and send it up through the stem.",
                        reference=1,
                        heading="Where rain goes",
                    )
                ]
            },
        ):
            next(x for x in app.button if x.label == "Prepare scenes").click().run()
        self.assertFalse(app.exception or app.error)
        self.assertEqual(app.session_state["plan"][-1]["origin"], "Web addition")
        self.assertEqual(len([w for w in app.text_area if w.label == "Narration"]), 1)
