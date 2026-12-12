"""Opt-in fal queue adapter. Never submit automatically after an uncertain submission."""

import hashlib
import json
import math
import os
import shutil
from urllib.request import urlopen

from produce import probe

MODEL = "minimax/h3-max/text-to-video"


def jobs(run, plan):
    result = []
    for i, beat in enumerate(plan["beats"]):
        if not beat.get("generate"):
            continue
        prompt = beat["visual"].strip()
        length = beat["end"] - beat["start"]
        if not prompt or not 0 < length <= 15 or beat.get("offset"):
            raise ValueError(
                f"Szene {i + 1}: Prompt fehlt, Offset gesetzt oder Dauer außerhalb von 0–15s"
            )
        settings = {
            "prompt": prompt,
            "duration": max(1, math.ceil(length)),
            "aspect_ratio": "9:16",
            "resolution": "768P",
            "prompt_expansion_mode": "disabled",
            "seed": 100 + i,
        }
        name = beat["file"]
        if name != f"shot-{i + 1:03}.mp4":
            raise ValueError(
                "Für generierte Szenen den ursprünglichen Dateinamen verwenden."
            )
        key = hashlib.sha256(json.dumps([MODEL, settings]).encode()).hexdigest()
        result.append((run / name, key, settings))
    return result


def generate(run, plan, save, read, execute=False):
    items = jobs(run, plan)
    if not items:
        raise ValueError("Keine mit generate=true markierten Szenen")
    path = run / "jobs.json"
    state = read(path) if path.exists() else {}
    pending = []
    for target, key, args in items:
        entry = state.get(key, {})
        if entry.get("status") == "submitting":
            raise ValueError(
                f"Unklarer Auftrag für {target.name}. fal-Verlauf prüfen und request_id ergänzen."
            )
        if target.exists():
            if entry.get("status") != "done":
                raise ValueError(
                    f"{target.name} existiert bereits. Bei neuem Prompt alte Datei archivieren."
                )
            continue
        pending.append((target, key, args))
    seconds = sum(a["duration"] for _, k, a in pending if k not in state)
    print(f"{MODEL}: {len(pending)} offene Szenen, {seconds} neue Generierungssekunden")
    if not execute or not pending:
        return
    cap = int(os.getenv("VIRAL_FAL_SECONDS", "0"))
    if seconds > cap or not os.getenv("FAL_KEY"):
        raise ValueError(
            "FAL_KEY fehlt oder VIRAL_FAL_SECONDS pro Aufruf überschritten"
        )
    import fal_client

    for target, key, args in pending:
        if key in state:
            handle = fal_client.sync_client.get_handle(MODEL, state[key]["request_id"])
        else:
            state[key] = {"file": target.name, "status": "submitting"}
            save(path, state)
            handle = fal_client.submit(MODEL, arguments=args)
            state[key].update(request_id=handle.request_id, status="queued")
            save(path, state)
        url = handle.get()["video"]["url"]
        if not url.startswith("https://"):
            raise ValueError("Unsichere Ausgabe-URL")
        temp = target.with_suffix(".part")
        with urlopen(url, timeout=120) as response, temp.open("wb") as file:
            shutil.copyfileobj(response, file)
        probe(temp)
        state[key]["status"] = "done"
        save(path, state)
        temp.replace(target)
