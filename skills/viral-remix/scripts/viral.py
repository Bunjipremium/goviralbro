"""CLI for the agent-driven Viral Remix skill. All private state stays under DATA."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import trends
from dotenv import load_dotenv
from generate import generate
from PIL import Image
from produce import render

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
DATA = ROOT / "data/viral-remix"
SPRITZ = Path(__file__).resolve().parents[1] / "examples/rhythm"
STYLES = DATA / "styles"
RUNS = DATA / "runs"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def slug(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,80}", value):
        raise ValueError("Name nur aus Buchstaben, Ziffern, - und _")
    return value


def new_id():
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]


def profile(package):
    b = read(package / "breakdown.json")
    shots = []
    for s in b["shots"]:
        features = s.get("features", {})
        aspects = s.get("aspects", {})
        shot = {k: s[k] for k in ("start", "end", "transition_in")}
        shot.update(
            {
                k: features.get(k)
                for k in (
                    "camera",
                    "camera_traj",
                    "net_zoom_pct",
                    "luma",
                    "contrast",
                    "saturation",
                )
            }
        )
        shot["framing"] = aspects.get("framing", {}).get("result")
        shot["route"] = s.get("replication", {}).get("route", [])
        frame = package / "shots" / (s["id"] + "_first.jpg")
        if frame.is_file() and frame.parent == package / "shots":
            with Image.open(frame) as img:
                colors = (
                    img.convert("RGB")
                    .resize((64, 64))
                    .quantize(5)
                    .convert("RGB")
                    .getcolors()
                )
                shot["palette"] = [
                    "#{:02x}{:02x}{:02x}".format(*rgb)
                    for _, rgb in sorted(colors, reverse=True)
                ]
        shots.append(shot)
    if not shots or any(s["end"] <= s["start"] for s in shots):
        raise ValueError("Keine gültige Timeline")
    audio = b.get("audio") or {}
    return {
        "version": 1,
        "engine": "rea-video",
        "language": "de",
        "duration": shots[-1]["end"],
        "bpm": audio.get("tempo_bpm"),
        "beat_sync": audio.get("beat_synced_edit"),
        "shots": shots,
    }


def download(url, folder):
    if not trends.tiktok(url):
        raise ValueError("Öffentliche TikTok-URL oder lokale Datei verwenden.")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "yt_dlp",
            "--ignore-config",
            "--no-playlist",
            "--retries",
            "1",
            "--max-filesize",
            "250M",
            "--print",
            "after_move:filepath",
            "-o",
            str(folder / "reference.%(ext)s"),
            "--",
            url,
        ],
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )
    if not result.stdout.strip():
        raise ValueError("Kein Video oder über 250 MB")
    path = Path(result.stdout.strip().splitlines()[-1])
    if not path.is_file() or path.parent != folder:
        raise ValueError("Download nicht gefunden")
    return path


def analyze(name, source, full=False, winner=None):
    dest = STYLES / slug(name)
    if dest.exists():
        raise ValueError(f"Stil {name} existiert bereits. Neuen Namen wählen.")
    work = DATA / "work" / new_id()
    work.mkdir(parents=True)
    package = work / "rea"
    if source.startswith("https://"):
        video = download(source, work)
    else:
        video = Path(source).expanduser().resolve()
        if not video.exists():
            raise ValueError("Quelle nicht gefunden")
    if video.is_dir():
        package = video
    else:
        flags = [] if full else ["--no-stems", "--no-asr", "--no-ocr"]
        env = dict(os.environ, REA_VIDEO_MODELS=str(DATA / "models"))
        subprocess.run(
            [
                "rea-video",
                "decompose",
                str(video),
                "-o",
                str(package),
                "--lang",
                "en",
                "--no-vlm",
                *flags,
            ],
            env=env,
            check=True,
        )
    style = profile(package)
    style.update(
        name=name,
        package=str(
            package.relative_to(DATA) if package.is_relative_to(DATA) else package
        ),
        trend=winner,
    )
    save(dest / "profile.json", style)
    save(
        dest / "direction.json",
        read(SPRITZ / "direction.json")
        if package == SPRITZ
        else {
            "hook": "",
            "visuals": "",
            "sound": "",
            "loop": "",
            "captions": {"position": 0.70, "color": "#ffffff", "size": 68},
        },
    )
    return dest


def discover(feed):
    data = read(Path(feed)) if feed else trends.live()
    if data.get("errors"):
        print("Fehlende Märkte:", data["errors"], file=sys.stderr)
    ranking = trends.rank(data)
    save(DATA / "charts" / (new_id() + ".json"), ranking)
    return ranking


def create(name, topic):
    folder = STYLES / slug(name)
    if name == "spritz" and not folder.exists():
        analyze(name, str(SPRITZ))
    style = read(folder / "profile.json")
    run = RUNS / new_id()
    history = folder / "feedback.jsonl"
    lessons = history.read_text().splitlines()[-10:] if history.exists() else []
    beats = [
        {"start": s["start"], "end": s["end"], "visual": "", "file": f"shot-{n:03}.mp4"}
        for n, s in enumerate(style["shots"], 1)
    ]
    plan = {
        "topic": topic,
        "style": style,
        "direction": read(folder / "direction.json"),
        "feedback": [json.loads(line) for line in lessons],
        "beats": beats,
        "captions": [],
        "audio": None,
    }
    save(run / "plan.json", plan)
    return run


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for op in (
        "auto",
        "trends",
        "remix",
        "styles",
        "create",
        "batch",
        "generate",
        "render",
        "learn",
    ):
        p = sub.add_parser(op)
        if op in ("trends", "auto"):
            p.add_argument("--feed")
        if op in ("auto", "remix"):
            p.add_argument(
                "--full",
                action="store_true",
                help="Mit OCR, ASR und Stems (separate Installation)",
            )
        if op == "remix":
            p.add_argument("source")
        if op in ("remix", "create", "batch"):
            p.add_argument("name")
        if op in ("batch", "create"):
            p.add_argument("topic", nargs="+" if op == "batch" else None)
        if op in ("learn", "render", "generate"):
            p.add_argument("run")
        if op == "generate":
            p.add_argument("--execute", action="store_true")
        if op == "learn":
            p.add_argument("note")
            p.add_argument("--metrics", type=json.loads, default={})
    args = parser.parse_args()
    op = args.command
    if op in ("trends", "auto"):
        ranking = discover(args.feed)
        if op == "trends":
            print(json.dumps(ranking[:5], ensure_ascii=False, indent=2))
            return
        if not shutil.which("rea-video"):
            raise ValueError("rea-video fehlt")
        for winner in ranking[:5]:
            name = "trend-" + new_id()
            try:
                print(analyze(name, winner["url"], args.full, winner))
                print("Ausgewählt:", json.dumps(winner, ensure_ascii=False))
                return
            except (subprocess.SubprocessError, ValueError) as e:
                print("Übersprungen:", winner["url"], str(e)[:250], file=sys.stderr)
        raise ValueError(
            "Kein Top-5-Video abrufbar. Lokale Datei mit remix analysieren."
        )
    elif op == "remix":
        print(analyze(args.name, args.source, args.full))
    elif op == "styles":
        if not (STYLES / "spritz").exists():
            print("spritz 20.7 s 14 Shots (mitgeliefert)")
        for path in sorted(STYLES.glob("*/profile.json")):
            s = read(path)
            print(s["name"], s["duration"], "s", len(s["shots"]), "Shots")
    elif op in ("create", "batch"):
        for topic in args.topic if op == "batch" else [args.topic]:
            print(create(args.name, topic))
    else:
        run = RUNS / slug(args.run)
        plan = read(run / "plan.json")
        if op == "generate":
            generate(run, plan, save, read, args.execute)
        elif op == "render":
            result = render(run, plan)
            save(run / "quality.json", result)
            print(run / "final.mp4")
        else:
            folder = STYLES / slug(plan["style"]["name"])
            with (folder / "feedback.jsonl").open("a", encoding="utf-8") as f:
                print(
                    json.dumps(
                        {
                            "run": run.name,
                            "note": args.note,
                            "metrics": args.metrics,
                            "time": datetime.now(timezone.utc).isoformat(),
                        },
                        ensure_ascii=False,
                    ),
                    file=f,
                )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        KeyError,
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
    ) as error:
        sys.exit(f"Viral Remix: {error}")
