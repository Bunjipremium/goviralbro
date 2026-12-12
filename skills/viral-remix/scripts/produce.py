"""Frame-accurate 9:16 assembly of new footage. Never use the reference as footage."""

import hashlib
import json
import re
import subprocess
import textwrap
import wave

import numpy as np

FPS = 30


def probe(path):
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(path),
            ]
        )
    )


def ffmpeg(run, *args):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)],
        cwd=run,
        check=True,
    )


def asset(run, name):
    path = (run / name).resolve()
    if not path.is_relative_to(run.resolve()) or not path.is_file():
        raise ValueError(f"Lokale Datei im Lauf fehlt: {name}")
    return path


def soundtrack(path, seconds, bpm, cuts):
    """Original instrumental with a pitched accent on each edit."""
    rate = 44100
    y = np.zeros(round(seconds * rate))
    rng = np.random.default_rng(42)

    def hit(start, hz, length, gain, kind):
        i = round(start * rate)
        t = np.arange(min(round(length * rate), len(y) - i)) / rate
        phase = 2 * np.pi * hz * t
        if kind == "kick":
            sig = np.sin(phase + 12 * (1 - np.exp(-65 * t)))
        elif kind == "hat":
            sig = rng.normal(size=len(t))
        else:
            sig = (
                np.sin(phase) + 0.23 * np.sin(phase * 2.002) + 0.10 * np.sin(3 * phase)
            )
        y[i : i + len(t)] += (
            gain * sig * np.exp(-4 * t / length) * np.minimum(1, t * 400)
        )

    step = 60 / min(200, max(60, float(bpm or 108)))
    for n, start in enumerate(np.arange(0, seconds, step)):
        bass = [110, 87.307, 130.81, 98][(n // 4) % 4]
        hit(start, 54, 0.36, 0.48, "kick")
        hit(start, bass, step * 1.6, 0.24, "bass")
        hit(start + step * 0.5, 0, 0.09, 0.055, "hat")
        if n % 2:
            hit(start, 0, 0.16, 0.09, "hat")
    for n, start in enumerate(cuts):
        hit(start, [660, 784, 880, 1174, 988, 784][n % 6], 0.42, 0.21, "bell")
    tail = min(len(y), 4410)
    y[-tail:] *= np.linspace(1, 0, tail)
    with wave.open(str(path), "wb") as file:
        file.setparams((1, 2, rate, 0, "NONE", ""))
        file.writeframes((np.tanh(y) * 30000).astype("<i2").tobytes())


def stamp(ms):
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def subtitles(run, rows, duration, config):
    if not rows:
        raise ValueError("Deutsche Untertitel fehlen")
    size = int(config.get("size", 68))
    y = float(config.get("position", 0.70))
    color = config.get("color", "#ffffff")
    if not (
        42 <= size <= 90
        and 0.15 <= y <= 0.76
        and re.fullmatch("#[0-9a-fA-F]{6}", color)
    ):
        raise ValueError("Untertitel außerhalb der sicheren Grenzen")
    bgr = color[5:7] + color[3:5] + color[1:3]
    srt = []
    last = 0
    for i, c in enumerate(rows, 1):
        a, b = round(c["start"] * 1000), round(c["end"] * 1000)
        lines = textwrap.wrap(c["text"], width=int(1500 / size))
        if not (last <= a < b <= round(duration * 1000) + 20 and 1 <= len(lines) <= 2):
            raise ValueError(f"Untertitel {i} kürzen oder Timing korrigieren")
        last = b
        srt.append(f"{i}\n{stamp(a)} --> {stamp(b)}\n" + "\n".join(lines) + "\n")
    (run / "de.srt").write_text("\n".join(srt), encoding="utf-8")
    # libass uses 384x288 for SRT.
    return (
        "subtitles=de.srt:force_style='FontName=DejaVu Sans,Bold=1,"
        f"Fontsize={size * 288 / 1920:.2f},PrimaryColour=&H00{bgr},Outline=0.8,Shadow=0,"
        f"MarginL=26,MarginR=32,MarginV={round((1 - y) * 288)},Alignment=2'"
    )


def assemble(run, plan):
    parts = []
    cursor = 0
    for b in plan["beats"]:
        asset(run, b["file"])
    for i, b in enumerate(plan["beats"]):
        src = asset(run, b["file"])
        end = round(b["end"] * FPS)
        frames = end - cursor
        if round(b["start"] * FPS) != cursor or frames <= 0:
            raise ValueError(f"Lücke oder Überlappung bei Szene {i + 1}")
        cursor = end
        offset = float(b.get("offset", 0))
        if (
            offset < 0
            or float(probe(src)["format"]["duration"]) - offset < (frames - 1) / FPS
        ):
            raise ValueError(f"Clip {i + 1} zu kurz")
        key = hashlib.sha256(
            src.read_bytes() + f"-{offset}-{frames}-{FPS}".encode()
        ).hexdigest()[:20]
        name = f"cut-{key}.mp4"
        if not (run / name).exists():
            ffmpeg(
                run,
                "-ss",
                offset,
                "-i",
                src,
                "-an",
                "-vf",
                f"fps={FPS},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,tpad=stop_mode=clone:stop=1",
                "-frames:v",
                frames,
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                16,
                "cut.tmp.mp4",
            )
            (run / "cut.tmp.mp4").replace(run / name)
        parts.append(f"file '{name}'")
    if not cursor:
        raise ValueError("Szenen fehlen")
    (run / "cuts.txt").write_text("\n".join(parts) + "\n")
    return cursor


def render(run, plan):
    style = plan["style"]
    frames = assemble(run, plan)
    duration = frames / FPS
    sub = subtitles(run, plan["captions"], duration, plan["direction"]["captions"])
    if plan.get("audio"):
        audio = asset(run, plan["audio"])
        if float(probe(audio)["format"]["duration"]) > duration + 0.1:
            raise ValueError("Tonspur zu lang")
    else:
        audio = run / "soundtrack.wav"
        soundtrack(
            audio, duration, style.get("bpm"), [b["start"] for b in plan["beats"]]
        )
    tmp = run / "preview.mp4"
    ffmpeg(
        run,
        "-f",
        "concat",
        "-safe",
        "1",
        "-i",
        "cuts.txt",
        "-i",
        audio,
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-vf",
        sub,
        "-af",
        "apad,loudnorm=I=-16:TP=-1.5:LRA=11",
        "-t",
        duration,
        "-c:v",
        "libx264",
        "-crf",
        17,
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        48000,
        "-movflags",
        "+faststart",
        tmp,
    )
    streams = {s["codec_type"]: s for s in probe(tmp)["streams"]}
    v, a = streams["video"], streams["audio"]
    if (
        (v["width"], v["height"], v["codec_name"], a["codec_name"])
        != (1080, 1920, "h264", "aac")
        or int(v["nb_frames"]) != frames
        or abs(float(a["duration"]) - duration) > 0.08
    ):
        raise ValueError("Technische Prüfung fehlgeschlagen")
    ffmpeg(
        run,
        "-i",
        tmp,
        "-vf",
        f"fps=9/{duration},scale=216:384,tile=3x3",
        "-frames:v",
        1,
        "review.jpg",
    )
    tmp.replace(run / "final.mp4")
    delta = [
        round((b["start"] - s["start"]) * 1000)
        for b, s in zip(plan["beats"], style["shots"])
    ]
    return {
        "seconds": duration,
        "frames": frames,
        "reference_seconds": style["duration"],
        "cuts_delta_ms": delta,
        "shot_count_delta": len(plan["beats"]) - len(style["shots"]),
        "captions": len(plan["captions"]),
        "audio": "aac",
        "picture": "1080x1920 H.264",
    }
