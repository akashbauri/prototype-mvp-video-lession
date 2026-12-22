def extend(
    text,
    target,
    language,
    voice,
    rate,
    level,
    subject,
    provider,
    topic,
    cache,
    progress=lambda msg: None,
):
    from services.timing import allocate

    # Supported video durations
    if target not in (120, 180, 240, 300):
        raise ValueError("Choose 2, 3, 4 or 5 minutes.")

    if provider not in ("Off", "Groq", "Ollama"):
        raise ValueError("Select Off, Groq or Ollama.")

    # Preserve the complete original script
    scenes = original_scenes(text)

    def duration(scene):
        seconds = measure(
            scene,
            language,
            voice,
            rate,
            cache,
        )[1]

        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("Invalid narration duration.")

        return seconds

    progress("Measuring your original narration")

    times = [duration(s) for s in scenes]
    original = sum(times)

    # Calculate available video frames at 24 FPS
    def remaining():
        return target * 24 - sum(
            math.ceil(t * 24) for t in times
        )

    def finish():
        allocate(times, target)
        return scenes, original, sum(times)

    # Prevent forced speech acceleration
    if remaining() < 0:
        required = math.ceil(target - remaining() / 24)

        raise ValueError(
            f"Your script needs {required} seconds "
            "at the selected speech speed. "
            "Choose a longer lesson or split the script. "
            "No original text was removed."
        )

    # Skip unnecessary web searches
    if remaining() <= 48 or provider == "Off":
        return finish()

    local = provider == "Ollama"

    progress("Searching Wikipedia for relevant information")

    query, refs = evidence(
        text,
        language,
        local,
        topic,
    )

    seen = set(sentences(text))

    # Retry expansion up to three times
    for attempt in range(3):

        gap = remaining() / 24

        if gap <= 2 or len(scenes) >= 16:
            break

        # Estimate words using measured narration speed
        wps = sum(
            len(s["narration"].split())
            for s in scenes
        ) / sum(times)

        words = max(
            1,
            int((gap - 0.5) * min(3, wps))
        )

        count = min(
            16 - len(scenes),
            math.ceil(words / 40)
        )

        progress(
            f"Preparing educational content "
            f"• {gap:.1f} seconds remaining"
        )

        result = ask(
            """
            You are an experienced school teacher and
            educational video script writer.

            Continue the existing lesson naturally.

            IMPORTANT RULES:

            1. Never replace or rewrite the original script.

            2. Generate only additional educational material.

            3. Maintain the original topic, story,
               language and teaching style.

            4. Explain concepts in simple language according
               to the student's education level.

            5. Introduce one concept at a time.

            6. Use short and clear sentences suitable
               for natural teacher narration.

            7. Include familiar real-life examples.

            8. Explain how and why each concept works.

            9. Explain mathematical formulas step by step
               whenever relevant.

            10. Avoid unnecessary repetition, greetings,
                complicated vocabulary and filler.

            11. Use only relevant information supported
                by the numbered Wikipedia extracts.

            12. Paraphrase the information naturally.

            13. Follow the supplied total word budget
                across all scenes.

            14. Use no more than the requested scene count.

            15. Use complete sentences with proper
                punctuation for natural speech pauses.

            16. Include a short practice question and
                explanation when space permits.

            17. Finish naturally when enough material
                has been provided.

            18. Never include animation instructions
                inside spoken narration.

            If the references do not support the topic,
            return {"scenes":[]}.

            Return valid JSON only.

            Required format:

            {
                "scenes": [
                    {
                        "heading": "Short educational title",
                        "narration": "Clear spoken explanation.",
                        "reference": 1,
                        "points": [
                            "Key concept",
                            "Simple example",
                            "Important result"
                        ],
                        "visual": "flow"
                    }
                ]
            }

            Use flow for step-by-step explanations.
            Use ideas for concepts and examples.
            """,

            dict(
                existing=[
                    s["narration"] for s in scenes
                ],
                language=language,
                level=level,
                subject=subject,
                words_total=words,
                scene_count=count,
                references={
                    i: r["excerpt"]
                    for i, r in enumerate(refs, 1)
                },
            ),

            local,
        )

        items = result.get("scenes")

        if not isinstance(items, list) or not items:
            break

        for item in items[:count]:

            if not isinstance(item, dict):
                break

            ref = item.get("reference")
            body = item.get("narration")

            # Validate Wikipedia reference
            if (
                type(ref) is not int
                or not 1 <= ref <= len(refs)
            ):
                break

            # Validate generated narration
            if (
                not isinstance(body, str)
                or not 0 < len(body.strip()) <= 1000
            ):
                break

            body = body.strip()

            # Prevent duplicate sentences
            keys = sentences(body)

            if (
                not all(keys)
                or seen.intersection(keys)
                or len(set(keys)) != len(keys)
            ):
                break

            points = item.get("points")

            scene = dict(
                origin="Web addition",

                narration=body,

                on_screen_text=str(
                    item.get("heading") or query
                )[:80],

                visual_type=(
                    "flow"
                    if item.get("visual") == "flow"
                    else "ideas"
                ),

                points=[
                    p.strip()
                    for p in points
                    if isinstance(p, str)
                    and 0 < len(p.strip()) <= 90
                ][:3]
                if isinstance(points, list)
                else [],

                reference=refs[ref - 1],

                query=query,
            )

            progress("Checking narration speed and timing")

            seconds = duration(scene)

            # Never force longer speech into shorter scenes
            if math.ceil(seconds * 24) > remaining():
                break

            scenes.append(scene)
            times.append(seconds)
            seen.update(keys)

            if remaining() <= 48:
                return finish()

    if sum(times) == original:
        raise ValueError(
            "Could not add suitable sourced content. "
            "Try a more specific search topic. "
            "Your original script is unchanged."
        )

    progress("Finalizing lesson timing")

    return finish()
