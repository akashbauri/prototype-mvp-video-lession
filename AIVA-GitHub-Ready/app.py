import shutil
import json
from demo import demo
from services.motion import TYPES, painter
import streamlit as st
from config.settings import GROQ_API_KEY, HF_TOKEN
from services.llm_service import generate_scene_plan
from services.studio import render
from services.expand import extend
from services.timing import allocate, measure, with_voice_fallback

st.set_page_config(page_title="AIVA • Lesson Studio", layout="wide")
st.caption("AIVA   /   EDUCATIONAL VIDEO STUDIO")
st.title("Turn a lesson into a video")
state = st.session_state
with st.sidebar:
    st.header("Lesson settings")
    language = st.selectbox("Language", ["English", "Hindi", "Bengali"])
    level = st.selectbox(
        "Education level",
        ["Class 5", "Class 8", "Class 10", "Class 12", "College", "General"],
    )
    subject = st.selectbox(
        "Subject",
        [
            "General",
            "Mathematics",
            "Physics",
            "Chemistry",
            "Biology",
            "Computer Science",
            "History",
            "Geography",
        ],
    )
    st.header("Export settings")
    mode = st.selectbox(
        "Visuals", ["Smart automatic", "Lesson cards", "AI images", "Animation only"]
    )
    if mode in ("AI images", "Smart automatic"):
        st.caption(
            "Image prompts go to Hugging Face."
            if HF_TOKEN
            else "No HF_TOKEN. Lesson cards replace AI images."
        )
    voice = st.selectbox(
        "Narration",
        ["Female Teacher", "Male Teacher", "Offline voice", "Captions only"],
    )
    silent = voice == "Captions only"
    if silent:
        st.caption("Captions stay visible throughout the lesson.")
    elif voice == "Offline voice":
        st.caption("Local narration with Flite or eSpeak NG.")
    else:
        st.caption(
            "Microsoft Edge TTS receives the narration. If unavailable, "
            "the whole lesson switches to a generic offline voice."
        )
    speeds = {
        0: "1.00x — Normal (recommended)",
        -5: "0.95x — Relaxed",
        -10: "0.90x — Slow teaching",
        -15: "0.85x — Very slow",
        5: "1.05x — Slightly faster",
        10: "1.10x — Fast",
        15: "1.15x — Very fast",
    }
    speed = st.selectbox(
        "Speech speed", list(speeds), format_func=speeds.get, disabled=silent
    )
    rate = 0 if silent else speed
    if not silent:
        st.caption("1.00x uses the voice’s default teaching rate. Try 0.90x for difficult concepts.")
    burn = True if silent else st.checkbox("Show captions in video", True)
    music = st.checkbox("Soft background tones")
    hd = st.selectbox("Resolution", ["720p HD", "1080p Full HD"]) == "1080p Full HD"
    st.caption("2–5 minutes  ·  24 fps  ·  MP4")
    with st.expander("Deployment checks"):
        for tool in ("ffmpeg", "ffprobe", "espeak-ng"):
            st.text(f"{tool} · {'installed' if shutil.which(tool) else 'missing'}")
        for service, value in (("Groq", GROQ_API_KEY), ("Hugging Face", HF_TOKEN)):
            st.text(f"{service} · {'key present' if value else 'no key'}")
        st.caption("Checks local installation and key presence only. For missing tools, put packages.txt in the repository root and reboot.")
    if st.button("Clear project"):
        state.clear()
        st.rerun()
choice = st.radio(
    "1   Choose a starting point",
    ["My script", "Fractions demo", "AI planner", "Local AI (Ollama)"],
    horizontal=True,
    key="entry_mode",
)
sample = choice == "Fractions demo"
ai = choice in ("AI planner", "Local AI (Ollama)")
local = choice == "Local AI (Ollama)"
target = 60 * st.select_slider(
    "Lesson duration in minutes",
    options=[2, 3, 4, 5],
    value=4 if sample else 3,
    disabled=sample,
    key="demo_minutes" if sample else "lesson_minutes",
)
st.caption(
    f"Target {target // 60} min · About {target // 60 * 105} words at 105 words/min. "
    "The timing check uses measured scene lengths."
)
provider = "Off"
topic = ""
if sample:
    source = "Fractions demo"
    st.info("This 4-minute English demo works best with Offline voice at 1.00x.")
elif ai:
    st.info(
        "Topic mode creates a new script from instructions. To keep every word of an existing lesson, choose My script."
    )
    source = st.text_area(
        "Topic or instructions", key="instructions", height=140, max_chars=18000
    )
else:
    st.caption(
        "Paste the exact words to narrate in the chosen language. Use blank lines between scenes. Your words stay first and are locked during review."
    )
    source = st.text_area("Script", height=175, max_chars=16000, key="source")
    if "spoken words" in source.lower() or (
        "scenes" in source.lower() and "include" in source.lower()
    ):
        st.warning(
            "This looks like lesson instructions. My script will read them aloud. Move them to AI planner to generate a lesson instead."
        )

        def use_prompt():
            state.instructions = state.source
            state.entry_mode = "AI planner"

        st.button("Move instructions to AI planner", on_click=use_prompt)
    provider = st.selectbox(
        "Complete short scripts with Wikipedia",
        ["Groq", "Ollama", "Off"],
        index=0 if GROQ_API_KEY else 2,
    )
    if provider != "Off":
        topic = st.text_input(
            "Search topic (optional)",
            placeholder="For example, Newton’s laws of motion",
            max_chars=90,
        ).strip()
        st.caption(
            "When short, your script goes to "
            + provider
            + " and a topic query goes to Wikipedia. Only the continuation is generated. Check the facts and sources before exporting."
        )
        if provider == "Ollama":
            st.caption(
                "Ollama must run on the app host. Wikipedia requires internet access."
            )
    else:
        st.caption("Web search is off. Choose Groq or Ollama for automatic additions.")
    st.caption(
        f"{len(source.split())} words • {len(source)} characters • target {target//60} min"
    )
signature = (
    source,
    choice,
    target,
    provider,
    topic,
    language,
    level,
    subject,
    voice,
    rate,
)
if "audio_cache" not in state:
    state.audio_cache = {}
if st.button("Prepare scenes", type="primary"):
    status = st.empty()
    state.pop("inputs", None)
    try:
        if not source.strip():
            raise ValueError("Enter your lesson first.")
        if sample or ai:
            status.info("Preparing the lesson")
            scenes = (
                demo()
                if sample
                else generate_scene_plan(
                    source, language, f"{level}, subject {subject}", target, local=local
                )["scenes"]
            )

            def prepare(selected):
                seconds = sum(
                    measure(scene, language, selected, rate, state.audio_cache)[1]
                    for scene in scenes
                )
                return scenes, seconds, seconds

        else:

            def prepare(selected):
                return extend(
                    source,
                    target,
                    language,
                    selected,
                    rate,
                    level,
                    subject,
                    provider,
                    topic,
                    state.audio_cache,
                    status.info,
                )

        (scenes, original, total), state.actual_voice = with_voice_fallback(
            voice, prepare, st.warning
        )
        state.version = state.get("version", 0) + 1
        state.plan = scenes
        state.inputs = signature
        state.timing = (original, total)
    except (ValueError, RuntimeError) as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(
            f"Preparation failed ({type(exc).__name__}). Check voice availability, model and connection."
        )
    finally:
        status.empty()
if "plan" in state and state.get("inputs") != signature:
    st.warning("Prepare scenes again to apply the current settings.")
if "plan" in state and state.get("inputs") == signature:
    st.subheader("2   Review your scenes")
    if state.actual_voice != voice:
        st.info(
            "Offline voice is active for all scenes. Prepare again to retry the online voice."
        )
    original, total = state.timing
    st.caption("Measured before edits")
    first, second, third = st.columns(3)
    first.metric("Original duration", f"{original:.1f} sec")
    second.metric("Additional content", f"{max(0, total-original):.1f} sec")
    third.metric("Target duration", f"{target // 60} min")
    st.progress(min(1.0, total / target))
    if total > target:
        st.warning(f"Over target by {total-target:.1f}s. Shorten editable scenes or choose a longer lesson.")
    elif total < target * 0.90:
        st.warning("Consider adding an example or a short practice question.")
    else:
        st.caption("Check the edited narration below to verify the final timing.")
    refs = {
        s["reference"]["url"]: s["reference"] for s in state.plan if "reference" in s
    }
    if refs:
        with st.expander("Review Wikipedia sources", expanded=True):
            for url, ref in refs.items():
                st.link_button(ref["title"], url)
                st.text(ref["excerpt"][:550])
            st.caption(
                "References are suggested by the model. Check each added claim. Edited text may no longer match its source."
            )
    edited = []
    for i, original in enumerate(state.plan, 1):
        scene = original.copy()
        key = f"{state.version}-{i}"
        with st.expander(
            f"Scene {i}  ·  {scene.get('origin','Storyboard')}  ·  {scene['visual_type'].replace('_',' ').title()}",
            expanded=i == 1,
        ):
            scene["on_screen_text"] = st.text_input(
                "Heading", scene["on_screen_text"], key="h" + key, max_chars=120
            )
            if scene.get("origin") == "Original":
                st.text(scene["narration"])
            else:
                if "reference" in scene:
                    st.caption("Source • " + scene["reference"]["title"])
                scene["narration"] = st.text_area(
                    "Narration", scene["narration"], key="n" + key, max_chars=1000
                )
            if mode in ("Smart automatic", "Animation only"):
                types = list(TYPES) + [
                    "animated_text",
                    "ai_image",
                    "aiva",
                    "formula",
                    "diagram",
                    "equation",
                    "physics",
                    "chemistry",
                ]
                labels = {
                    **TYPES,
                    "physics": "Force and motion",
                    "chemistry": "Water molecule",
                    "animated_text": ("Guided explanation (auto)"),
                    "ai_image": (
                        "AI image"
                        if mode == "Smart automatic"
                        else "Guided explanation (image disabled)"
                    ),
                }
                scene["visual_type"] = st.selectbox(
                    "Visual",
                    types,
                    index=types.index(scene["visual_type"]) if scene["visual_type"] in types else types.index("animated_text"),
                    format_func=lambda t: labels.get(t, t.title()),
                    key="v" + key,
                )
                kind = scene["visual_type"]
                if kind in ("ideas", "flow", "reveal", "animated_text"):
                    scene["points"] = [
                        p.strip()
                        for p in st.text_area(
                            "Visual text • up to 3 lines. For a quiz, use the heading for the question and enter the answer here.",
                            "\n".join(scene.get("points", [])),
                            key="pts" + key,
                        ).splitlines()
                        if p.strip()
                    ]
                    if len(scene["points"]) > 3:
                        st.warning("Only the first three lines appear.")
                elif kind in TYPES:
                    scene["denominator"] = st.number_input(
                        "Equal parts",
                        1,
                        12,
                        scene.get("denominator", 4),
                        key="den" + key,
                    )
                    scene["numerator"] = st.number_input(
                        "Shaded parts",
                        1,
                        12,
                        scene.get("numerator", 1),
                        key="num" + key,
                    )
                if kind in TYPES or kind == "animated_text":
                    if st.checkbox("Preview animation frames", key="preview" + key):
                        try:
                            paint = painter(
                                dict(
                                    scene,
                                    visual_type=kind if kind in TYPES else "ideas",
                                ),
                                i,
                                len(state.plan),
                            )
                            st.image(
                                [
                                    paint(t).resize((480, 270))
                                    for t in (0.18, 0.55, 0.95)
                                ],
                                width=240,
                            )
                        except (RuntimeError, ValueError) as exc:
                            st.warning(str(exc))
            if mode == "AI images" or (
                mode == "Smart automatic" and scene["visual_type"] == "ai_image"
            ):
                scene["image_prompt"] = st.text_area(
                    "Image prompt",
                    scene.get("image_prompt", ""),
                    key="p" + key,
                    placeholder="Uses narration if blank",
                )
            if mode in ("Smart automatic", "Animation only"):
                for kind, field in [
                    ("formula", "formula"),
                    ("diagram", "nodes"),
                    ("equation", "steps"),
                ]:
                    if scene["visual_type"] == kind:
                        value = scene.get(field, "")
                        value = (
                            "\n".join(map(str, value))
                            if isinstance(value, list)
                            else str(value)
                        )
                        raw = st.text_area(
                            field.title() + " (one per line)", value, key=field + key
                        )
                        scene[field] = (
                            raw.strip() if field == "formula" else raw.splitlines()
                        )
        edited.append(scene)
    words = sum(len(item["narration"].split()) for item in edited)
    st.subheader("3   Check lesson quality")
    a, b, c = st.columns(3)
    a.metric("Total words", words)
    b.metric("Estimated duration", f"{words / 105:.1f} min")
    c.metric("Total scenes", len(edited))
    st.caption("The estimate assumes 105 words per minute. Check timing after editing.")

    def check_timing(selected):
        times = [
            measure(scene, language, selected, rate, state.audio_cache)[1]
            for scene in edited
        ]
        allocate(times, target)
        return sum(times)

    if st.button("Check narration timing"):
        try:
            with st.spinner("Checking scene lengths and pauses..."):
                seconds, state.actual_voice = with_voice_fallback(
                    state.actual_voice, check_timing, st.warning
                )
            st.success(
                f"{state.actual_voice} · {seconds:.1f}s of content · "
                f"{max(0, target-seconds):.1f}s of extra pauses"
            )
        except (ValueError, RuntimeError) as exc:
            st.error(str(exc))

    script = json.dumps(edited, ensure_ascii=False, indent=2)
    transcript = source if choice == "My script" else ""
    for scene in edited:
        if scene.get("origin") != "Original":
            transcript += ("\n\n" if transcript else "") + scene["narration"]
    st.download_button(
        "Download complete script",
        transcript,
        "lesson.txt",
        "text/plain",
        on_click="ignore",
    )
    st.download_button(
        "Save storyboard",
        script,
        "storyboard.json",
        "application/json",
        on_click="ignore",
    )
    if st.button("Render video", type="primary"):
        bar = st.progress(0)
        try:

            def export(selected):
                check_timing(selected)
                return render(
                    edited,
                    language,
                    selected,
                    rate,
                    mode,
                    burn,
                    music,
                    bar.progress,
                    hd,
                    target=target,
                    cache=state.audio_cache,
                )

            state.result, state.actual_voice = with_voice_fallback(
                state.actual_voice, export, st.warning
            )
            state.export_voice = state.actual_voice
            state.export_script = script
            st.success("Export verified")
        except (RuntimeError, ValueError) as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(
                f"Export failed ({type(exc).__name__}). Try Lesson cards with Captions only. Check FFmpeg and fonts."
            )
        finally:
            bar.empty()
if "result" in state:
    st.subheader("Last successful export")
    st.caption("Exported narration • " + state.export_voice)
    video, captions, report = state.result
    st.video(video)
    a, b, c = st.columns(3)
    a.download_button(
        "Download MP4", video, "lesson.mp4", "video/mp4", on_click="ignore"
    )
    b.download_button(
        "Download SRT",
        captions,
        "lesson.srt",
        "application/x-subrip",
        on_click="ignore",
    )
    c.download_button(
        "Exported storyboard",
        state.export_script,
        "lesson.json",
        "application/json",
        on_click="ignore",
    )
    st.table(report)
