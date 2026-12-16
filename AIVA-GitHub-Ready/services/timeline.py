from services.subtitle_service import create_srt


def captions(scenes, clips, segments, path):
    cues = []
    times = []
    for scene, clip, parts in zip(scenes, clips, segments, strict=True):
        length = clip[2] / 24
        if parts:
            for sentence, duration in parts:
                cues.append({"narration": sentence})
                times.append(duration)
            times[-1] += length - sum(d for _, d in parts)
        else:
            cues.append(scene)
            times.append(length)
    return create_srt(cues, times, path)
