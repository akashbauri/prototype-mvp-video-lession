import unittest, tempfile, subprocess
from pathlib import Path
from unittest.mock import patch
from services.studio import render, script_plan
from services.llm_service import clean_scene, extract_json
from services.tts_service import generate_voice
from streamlit.testing.v1 import AppTest


class TestStudio(unittest.TestCase):
    def test_validation(self):
        for item in ("", "x" * 1001, "x\n\n" * 17):
            with self.assertRaises(ValueError):
                script_plan(item)
        with self.assertRaises(ValueError):
            clean_scene({"narration": None}, 1)
        self.assertEqual(extract_json('```json\n{"a":1}\n```'), {"a": 1})

    @patch("services.studio.MIN_SECONDS", 0)
    def test_voice(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "audio.mp3"
            with patch("edge_tts.Communicate") as communicate:

                async def save(path):
                    subprocess.run(
                        [
                            "ffmpeg",
                            "-v",
                            "error",
                            "-f",
                            "lavfi",
                            "-i",
                            "sine=duration=0.8",
                            path,
                        ],
                        check=True,
                    )

                communicate.return_value.save = save
                render(
                    script_plan("A test."),
                    voice="Male Teacher",
                    language="Hindi",
                    rate=10,
                    burn=False,
                )
                communicate.assert_called_once_with(
                    text="A test.", voice="hi-IN-MadhurNeural", rate="+10%"
                )

    @patch("services.studio.MIN_SECONDS", 0)
    def test_multilingual(self):
        mp4, srt, report = render(script_plan("जल चक्र\n\nজলচক্র"), music=True)
        self.assertIn(b"ftyp", mp4[:20])
        self.assertIn("জলচক্র", srt.decode())
        self.assertIn(b"00:00:06,000", srt)
        self.assertEqual(len(report), 2)

    @patch("services.studio.MIN_SECONDS", 0)
    def test_animation(self):
        scenes = script_plan("Force.\n\nSteps.\n\nDiagram.")
        scenes[0].update(visual_type="formula", formula="F = ma")
        scenes[1].update(visual_type="equation", steps=["x + 1 = 3", "x = 2"])
        scenes[2].update(visual_type="diagram", nodes=["A", "B"])
        self.assertEqual(
            [x["Visual"] for x in render(scenes, mode="Smart automatic")[2]],
            ["Formula", "Equation", "Diagram"],
        )

    @patch("services.studio.MIN_SECONDS", 0)
    def test_ui(self):
        app = AppTest.from_file("app.py", default_timeout=240).run()
        app.radio[0].set_value("My script").run()
        next(x for x in app.selectbox if x.label == "Narration").select("Captions only")
        app.text_area[0].input("Clouds form. " * 195).run()
        next(x for x in app.selectbox if x.label == "Visuals").select("Lesson cards")
        next(x for x in app.selectbox if x.label == "Resolution").select("720p HD")
        app.run()
        for label in ["Prepare scenes", "Render video"]:
            next(x for x in app.button if x.label == label).click().run()
            self.assertFalse(app.exception or app.error)
        app.run()
        self.assertTrue(app.session_state["result"][0])

    def test_short(self):
        with self.assertRaisesRegex(ValueError, "2 to 5 minutes"):
            render(script_plan("One small sentence."))

    def test_demo(self):
        from demo import demo
        from services.motion import painter

        for i, s in enumerate(demo(), 1):
            self.assertEqual(painter(s, i, 8)(0.78).size, (1920, 1080))

    def test_local_planner(self):
        import io, json
        from services.llm_service import generate_scene_plan
        from demo import demo

        answer = json.dumps({"message": {"content": json.dumps({"scenes": demo()})}})
        with patch(
            "urllib.request.urlopen", return_value=io.BytesIO(answer.encode())
        ) as call:
            plan = generate_scene_plan(
                "fractions", "English", "Class 5", 180, local=True
            )
            self.assertEqual(len(plan["scenes"]), 8)
            self.assertEqual(
                call.call_args.args[0].full_url, "http://127.0.0.1:11434/api/chat"
            )
