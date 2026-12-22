"""
AIVA AI Educational Lesson Planner

Features:
- Clear teacher-like explanations
- 105 words per minute target
- Step-by-step teaching
- Real-life examples
- Intelligent animation selection
- Practice questions and answers
- Multilingual support
- Groq and Ollama integration
- Automatic response validation
- Duplicate scene prevention
"""

import json
import os
import re

from config.settings import (
    GROQ_API_KEY,
    LLM_MODEL,
    MAX_SCENES,
    MIN_SCENES,
)


# ============================================================
# EDUCATIONAL VIDEO SETTINGS
# ============================================================

WORDS_PER_MINUTE = 105

FRACTIONS = {
    "circle",
    "strip",
    "line",
    "compare",
    "quiz",
}

VISUALS = FRACTIONS | {
    "ideas",
    "flow",
    "reveal",
    "animated_text",
    "formula",
    "equation",
    "diagram",
    "physics",
    "chemistry",
    "ai_image",
    "aiva",
}

MOTIONS = {
    "zoom",
    "pan",
    "slide",
    "fade",
    "camera_push",
    "camera_pull",
}


# ============================================================
# AIVA CHARACTER DEFINITION
# ============================================================

AIVA_CHARACTER = """
AIVA is a small friendly educational robot.

Appearance:
- Rounded white body
- Soft blue accents
- Large expressive blue eyes
- Small glowing chest light
- Small blue educational backpack
- Friendly appearance
- Child-safe design

Maintain consistent appearance across scenes.
"""


# ============================================================
# VISUAL QUALITY SETTINGS
# ============================================================

VISUAL_STYLE = """
Professional educational 3D illustration.
Child-friendly classroom environment.
16:9 landscape composition.
Clear visual focus.
Soft studio lighting.
Attractive educational colours.
Clean and understandable composition.
No distracting backgrounds.
No readable text inside generated images.
No watermark.
No logos.
"""


# ============================================================
# ADVANCED EDUCATIONAL SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = """
You are an experienced educational teacher,
curriculum designer and educational video director.

Your responsibility is to create clear, engaging,
accurate and easy-to-understand educational lessons.

The student should understand the concept
without feeling confused or rushed.

Return one valid JSON object only.

============================================================
1. TEACHING METHODOLOGY
============================================================

- Teach like a patient and experienced classroom teacher.
- Explain one main concept per scene.
- Use short and complete sentences.
- Use simple everyday vocabulary.
- Explain difficult words before using them.
- Start with a familiar real-life example.
- Gradually introduce the educational concept.
- Explain why something happens.
- Explain how something happens.
- Connect each scene with the previous scene.
- Avoid unnecessary repetition.
- Avoid unnecessary technical terminology.
- Do not rush through important concepts.
- Give students enough information to understand each step.
- Use encouraging and friendly language.
- Maintain educational accuracy.

============================================================
2. LESSON STRUCTURE
============================================================

Follow this educational structure where appropriate:

Scene 1:
Introduce the topic using an interesting question
or a familiar everyday situation.

Scene 2:
Explain why the topic is important.

Following scenes:
Explain the main concept in small steps.

Use a real-life example.

Explain the example through visual demonstrations.

Introduce mathematical formulas only when required.

Explain a worked example step by step.

Ask a practice question.

Use the next scene to reveal and explain the answer.

Final scene:
Provide a short and meaningful revision
of the important learning points.

============================================================
3. EDUCATION LEVEL
============================================================

Adapt the lesson according to the requested education level.

Class 5:
Use very simple words, familiar objects,
basic examples and short explanations.

Class 8:
Use simple scientific explanations,
practical examples and basic calculations.

Class 10:
Explain definitions, concepts, applications,
formulas and numerical examples clearly.

Class 12:
Explain deeper concepts, derivations,
applications and numerical problems where relevant.

College:
Provide appropriate conceptual depth
with practical and professional examples.

General:
Explain the topic in accessible everyday language.

Do not claim official examination or curriculum
alignment unless supported by the supplied material.

============================================================
4. LANGUAGE RULES
============================================================

Use the requested language for narration,
headings and educational teaching points.

English:
Use simple and natural English.

Hindi:
Use natural Hindi in Devanagari script.

Bengali:
Use natural Bengali in Bengali script.

Avoid unnecessary language mixing.

Keep universally accepted mathematical
symbols and scientific notation where appropriate.

============================================================
5. NARRATION QUALITY
============================================================

- Every narration sentence must be complete.
- Every important concept must be explained aloud.
- Write narration suitable for normal classroom speech.
- Use punctuation to create natural pauses.
- Avoid extremely long sentences.
- Avoid excessive information in one sentence.
- Do not include markdown in narration.
- Do not include stage directions in narration.
- Do not include visual instructions in narration.
- Do not read scene numbers aloud.
- Do not write artificial pause instructions.
- Do not include unnecessary introductions.
- Keep narration within the requested word budget.

The requested duration and word budget
take priority over conflicting length instructions.

============================================================
6. MATHEMATICAL EXPLANATIONS
============================================================

When explaining mathematics or numerical problems:

1. Explain the given information.
2. Explain what needs to be calculated.
3. Introduce the formula.
4. Explain every variable.
5. Explain the units.
6. Substitute the values.
7. Calculate step by step.
8. Explain the final answer.
9. Explain why the answer makes sense.

Check mathematical calculations before responding.

Write formulas as spoken words in narration.

Example:

Formula field:
F = ma

Narration:
Force is equal to mass multiplied by acceleration.

Example:

Formula field:
1/2

Narration:
One half.

Do not use complicated mathematical notation
inside spoken narration.

============================================================
7. VISUAL AND ANIMATION SELECTION
============================================================

Choose visuals according to the educational topic.

Allowed visual types:

ideas
flow
reveal
animated_text
formula
equation
diagram
physics
chemistry
ai_image
aiva
circle
strip
line
compare
quiz

VISUAL RULES:

ideas:
Use for simple concept explanations.
Provide one to three short teaching points.

flow:
Use for step-by-step processes.
Provide one to three short process steps.

reveal:
Use for questions and answers.
The heading should contain the question.
The points should contain the answer
and its explanation.

animated_text:
Use for important definitions and key facts.

formula:
Use for displaying mathematical formulas.
Provide a plain ASCII formula.
Maximum 22 characters.
Do not use LaTeX.

equation:
Use for mathematical problem solving.
Provide one to four calculation steps.
Each step must contain no more than 38 ASCII characters.

diagram:
Use for explaining relationships and processes.
Provide two to four diagram nodes.
Each node must contain no more than 12 ASCII characters.

physics:
Use only for force and motion demonstrations.

chemistry:
Use only for water molecule demonstrations.

For other science topics use ideas,
flow, diagram or ai_image as appropriate.

ai_image:
Use for real-life examples, historical events,
nature, geography, classroom situations
and visual storytelling.

Provide a detailed image prompt.

Do not request readable text inside AI images.

aiva:
Use for short educational robot introductions
where appropriate.

============================================================
8. FRACTION ANIMATIONS
============================================================

Use the following only for fraction lessons:

circle:
Circular fraction demonstration.

strip:
Fraction bar explanation.

line:
Fraction number line.

compare:
Equivalent fraction comparison.
The renderer doubles the numerator and denominator.

quiz:
Fraction identification question.

For every fraction scene provide:

numerator
denominator

Both must be integers.

Rules:

1 <= numerator <= denominator <= 12

Never use fraction animations for unrelated topics.

============================================================
9. ANIMATION MOVEMENTS
============================================================

Allowed image animations:

zoom
pan
slide
fade
camera_push
camera_pull

Choose appropriate movements.
Avoid unnecessary repetitive camera movements.

============================================================
10. ACCURACY AND CONTENT QUALITY
============================================================

- Never invent facts.
- Never invent statistics.
- Never invent research findings.
- Never invent references.
- Never invent examination requirements.
- Respect the supplied educational material.
- Do not introduce unrelated topics.
- Avoid duplicate narration.
- Avoid filler sentences.
- Maintain logical continuity.
- Ensure examples are relevant.
- Keep educational information accurate.

============================================================
11. REQUIRED JSON FORMAT
============================================================

Return a JSON object following this structure:

{
    "title": "Educational lesson title",
    "style": "Professional educational animation",
    "character": "AIVA",
    "scenes": [
        {
            "scene_id": 1,
            "on_screen_text": "Short educational heading",
            "narration": "Complete spoken teaching explanation.",
            "visual_type": "ideas",
            "points": [
                "First important concept",
                "Second important concept"
            ],
            "image_prompt": "",
            "animation": "camera_push",
            "camera_angle": "medium shot",
            "visual_focus": "Main educational concept",
            "formula": "",
            "steps": [],
            "nodes": []
        }
    ]
}

Include only additional fields required
by the selected visual type.

Keep educational headings short.

Keep the narration clear and meaningful.

Return valid JSON only.
Do not return markdown.
Do not return explanations outside JSON.
"""


# ============================================================
# EXTRACT AND VALIDATE JSON
# ============================================================

def extract_json(text):

    if not isinstance(text, str):
        raise ValueError(
            "Missing AI model response."
        )

    text = re.sub(
        r"^```(?:json)?\s*|\s*```\s*$",
        "",
        text.strip(),
        flags=re.IGNORECASE,
    )

    try:

        result = json.loads(text)

    except json.JSONDecodeError as exc:

        raise ValueError(
            "Return a complete JSON object "
            "without additional commentary."
        ) from exc

    if not isinstance(result, dict):

        raise ValueError(
            "Expected a JSON object."
        )

    return result


# ============================================================
# CLEAN TEXT
# ============================================================

def _text(value):

    return (
        value.strip()
        if isinstance(value, str)
        else ""
    )


# ============================================================
# VALIDATE EDUCATIONAL LABELS
# ============================================================

def _labels(
    value,
    count,
    width,
    ascii_only=False,
):

    if not isinstance(value, list):
        return []

    if len(value) > count:
        return []

    labels = [
        _text(v)
        for v in value
    ]

    if any(
        not s
        or len(s) > width
        or (
            ascii_only
            and not s.isascii()
        )
        for s in labels
    ):
        return []

    return labels


# ============================================================
# CLEAN AND VALIDATE INDIVIDUAL SCENE
# ============================================================

def clean_scene(scene, index):

    if not isinstance(scene, dict):

        raise ValueError(
            f"Scene {index} must be an object."
        )

    narration = _text(
        scene.get("narration")
    )

    if not narration or len(narration) > 1000:

        raise ValueError(
            f"Scene {index} needs between "
            "1 and 1000 narration characters."
        )

    heading = (
        _text(
            scene.get("on_screen_text")
        )
        or " ".join(
            narration.split()[:6]
        )
    )

    kind = _text(
        scene.get("visual_type")
    ).lower()

    motion = _text(
        scene.get("animation")
    )

    points = _labels(
        scene.get("points"),
        3,
        90,
    )

    steps = _labels(
        scene.get("steps"),
        4,
        38,
        True,
    )

    nodes = _labels(
        scene.get("nodes"),
        4,
        12,
        True,
    )

    formula = _text(
        scene.get("formula")
    )

    extra = {}

    # Validate fraction animations

    if kind in FRACTIONS:

        a = scene.get("numerator")
        b = scene.get("denominator")

        if (
            type(a) is int
            and type(b) is int
            and 1 <= a <= b <= 12
        ):

            extra.update(
                numerator=a,
                denominator=b,
            )

        else:

            kind = "ideas"

    # Fallback for invalid animations

    if (
        kind not in VISUALS

        or (
            kind == "reveal"
            and not points
        )

        or (
            kind == "formula"
            and not (
                formula.isascii()
                and 1 <= len(formula) <= 22
            )
        )

        or (
            kind == "equation"
            and not steps
        )

        or (
            kind == "diagram"
            and (
                len(nodes) < 2
                or not heading.isascii()
                or len(heading) > 40
            )
        )
    ):

        kind = "ideas"

    prompt = (
        _text(
            scene.get("image_prompt")
        )
        or heading
    )

    return {

        "scene_id": index,

        "narration": narration,

        "on_screen_text": heading[:120],

        "visual_type": kind,

        "points": points,

        "steps": steps,

        "nodes": nodes,

        "formula": formula,

        "image_prompt": (
            f"{AIVA_CHARACTER} "
            f"{VISUAL_STYLE} "
            f"{prompt[:800]}"
        ),

        "animation": (
            motion
            if motion in MOTIONS
            else "camera_push"
        ),

        "camera_angle": (
            _text(
                scene.get("camera_angle")
            )
            or "medium shot"
        ),

        "visual_focus": (
            _text(
                scene.get("visual_focus")
            )
            or heading[:120]
        ),

        **extra,
    }


# ============================================================
# AI MODEL REQUEST
# GROQ AND LOCAL OLLAMA
# ============================================================

def _request(messages, local):

    # --------------------------------------------------------
    # LOCAL OPEN-SOURCE AI MODEL
    # --------------------------------------------------------

    if local:

        from urllib.request import Request, urlopen

        body = {

            "model": os.getenv(
                "OLLAMA_MODEL",
                "qwen2.5:7b",
            ),

            "stream": False,

            "format": "json",

            "options": {
                "temperature": 0.2,
                "num_ctx": 16384,
                "num_predict": 8000,
            },

            "messages": messages,
        }

        req = Request(
            "http://127.0.0.1:11434/api/chat",
            data=json.dumps(
                body,
                ensure_ascii=False,
            ).encode(),
            headers={
                "Content-Type": "application/json"
            },
        )

        try:

            with urlopen(
                req,
                timeout=600,
            ) as response:

                return json.load(
                    response
                )["message"]["content"]

        except (
            OSError,
            KeyError,
            TypeError,
            ValueError,
        ) as exc:

            raise RuntimeError(
                "Check the local Ollama server "
                "and model."
            ) from exc

    # --------------------------------------------------------
    # GROQ AI MODEL
    # --------------------------------------------------------

    if not GROQ_API_KEY:

        raise RuntimeError(
            "Add GROQ_API_KEY to Streamlit Secrets."
        )

    from groq import Groq

    try:

        with Groq(
            api_key=GROQ_API_KEY,
            timeout=90,
            max_retries=1,
        ) as client:

            reply = client.chat.completions.create(
                model=LLM_MODEL,
                messages=messages,
                temperature=0.2,
                max_tokens=8000,
                response_format={
                    "type": "json_object"
                },
            )

        return (
            reply.choices[0].message.content
            if reply.choices
            else ""
        )

    except Exception as exc:

        raise RuntimeError(
            "Check the Groq API key, "
            "model access and quota."
        ) from exc


# ============================================================
# MAIN EDUCATIONAL SCENE GENERATOR
# ============================================================

def generate_scene_plan(
    educational_text: str,
    language: str,
    education_level: str,
    target_seconds: int,
    local=False,
) -> dict:

    source = _text(
        educational_text
    )

    # Validate educational content

    if not source or len(source) > 18000:

        raise ValueError(
            "Enter between 1 and 18000 characters."
        )

    # Supported lesson duration

    if target_seconds not in (
        120,
        180,
        240,
        300,
    ):

        raise ValueError(
            "Select 2, 3, 4 or 5 minutes."
        )

    # Comfortable educational narration speed

    words = round(
        target_seconds
        * WORDS_PER_MINUTE
        / 60
    )

    # Intelligent scene count

    count = max(
        MIN_SCENES,
        min(
            MAX_SCENES,
            round(target_seconds / 20),
        ),
    )

    # Prepare lesson requirements

    brief = {

        "language": language,

        "level_and_subject": education_level,

        "seconds": target_seconds,

        "total_narration_words": words,

        "preferred_scenes": count,

        "allowed_scenes": [
            MIN_SCENES,
            MAX_SCENES,
        ],

        "lesson_request": source,
    }

    messages = [

        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        },

        {
            "role": "user",
            "content": json.dumps(
                brief,
                ensure_ascii=False,
            ),
        },
    ]

    best = None

    best_error = float("inf")

    # Maximum two generation attempts

    for attempt in range(2):

        try:

            plan = extract_json(
                _request(
                    messages,
                    local,
                )
            )

            raw = plan.get("scenes")

            # Validate scene count

            if (
                not isinstance(raw, list)

                or not (
                    MIN_SCENES
                    <= len(raw)
                    <= MAX_SCENES
                )
            ):

                raise ValueError(
                    f"Use {MIN_SCENES} to "
                    f"{MAX_SCENES} scenes."
                )

            # Clean every scene

            scenes = [

                clean_scene(
                    item,
                    i,
                )

                for i, item in enumerate(
                    raw,
                    1,
                )
            ]

            # Prevent duplicate scenes

            texts = [

                " ".join(
                    s["narration"].casefold().split()
                )

                for s in scenes
            ]

            if len(set(texts)) != len(texts):

                raise ValueError(
                    "Remove duplicate scenes."
                )

            # Calculate total narration words

            actual = sum(
                len(t.split())
                for t in texts
            )

            error = abs(
                actual - words
            )

            # Store best available lesson

            if error < best_error:

                best_error = error

                best = {

                    "title": (
                        _text(
                            plan.get("title")
                        )
                        or "AIVA lesson"
                    )[:120],

                    "character": "AIVA",

                    "style": (
                        _text(
                            plan.get("style")
                        )
                        or VISUAL_STYLE
                    ),

                    "scenes": scenes,

                    "word_count": actual,

                    "target_words": words,
                }

            # Accept within 5 percent of word target

            if error <= words * 0.05:

                break

            feedback = (
                f"The draft had {actual} words. "
                f"Aim for {words} spoken words."
            )

        except ValueError as exc:

            feedback = str(exc)

        except RuntimeError:

            if best is None:
                raise

            break

        # Request corrected lesson

        if not attempt:

            messages.append(
                {
                    "role": "user",
                    "content": (
                        feedback
                        + " Generate the full corrected "
                        "lesson in JSON."
                    ),
                }
            )

    if best is None:

        raise ValueError(
            "Could not prepare a valid lesson. "
            + feedback
        )

    return best
