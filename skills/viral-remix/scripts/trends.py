"""Daily charts. A supplied export is also usable without credentials."""

import json
import os
import re
import time
from datetime import date, datetime, timezone
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen


def tiktok(url):
    p = urlsplit(url)
    return (
        p.scheme == "https"
        and p.netloc
        in {
            "www.tiktok.com",
            "tiktok.com",
            "m.tiktok.com",
            "vm.tiktok.com",
            "vt.tiktok.com",
        }
        and bool(p.path.strip("/"))
    )


def request(key, path, body=None):
    req = Request(
        "https://api.socq.ai/v1/" + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urlopen(req, timeout=30) as response:
        return json.load(response)["data"]


def chart(key, market, limit):
    job = request(
        key,
        "tiktok-creative-center/top-videos",
        {
            "country": market,
            "period": "daily",
            "sort_by": "views",
            "results_limit": limit,
        },
    )
    path = "tasks/" + quote(str(job["task_id"]), safe="") + "?limit=100"
    for _ in range(60):
        task = request(key, path)
        if task["status"] == "succeeded":
            return [dict(row, market=market) for row in task["results"]["items"]]
        if task["status"] in ("failed", "cancelled"):
            break
        time.sleep(3)
    raise RuntimeError(f"SocQ-Auftrag prüfen: {job['task_id']}")


def live():
    key = os.getenv("SOCQ_API_KEY")
    limit = int(os.getenv("VIRAL_RESULTS_PER_MARKET", "0"))
    markets = list(
        dict.fromkeys(os.getenv("VIRAL_MARKETS", "US,GB,BR,JP").upper().split(","))
    )
    if not key or not 1 <= limit <= 100:
        raise ValueError(
            "Für Live-Charts SOCQ_API_KEY und VIRAL_RESULTS_PER_MARKET (1–100) setzen oder --feed verwenden."
        )
    if not all(re.fullmatch("[A-Z]{2}", m) for m in markets):
        raise ValueError("Ländercodes z. B. US,GB,BR,JP verwenden.")
    rows = []
    errors = {}
    for market in markets:
        try:
            rows.extend(chart(key, market, limit))
        except (OSError, KeyError, ValueError, RuntimeError) as e:
            errors[market] = str(e)
    return {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "items": rows,
        "errors": errors,
    }


def number(value):
    return int(str(value).replace(",", "").replace(" ", ""))


def rank(feed):
    """Prefer comparable daily views. If unavailable, compare reported ranks only."""
    now = datetime.now(timezone.utc)

    def fresh(stamp):
        dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        return dt.tzinfo is not None and -300 <= (now - dt).total_seconds() <= 86400

    if not fresh(feed["collected_at"]):
        raise ValueError(
            "Kein aktueller Chartabruf (max. 24 Stunden, UTC mit Zeitzone)."
        )
    candidates = []
    for row in feed["items"]:
        try:
            if not fresh(row.get("collected_at", feed["collected_at"])):
                continue
            if row.get("chart_date"):
                chart_day = date.fromisoformat(str(row["chart_date"])[:10])
                if not 0 <= (now.date() - chart_day).days <= 1:
                    continue
            url = row.get("video_url") or row.get("share_url") or row.get("url") or ""
            vid = str(row.get("video_id") or row.get("item_id") or "")
            if not tiktok(url) and vid.isdigit():
                url = f"https://www.tiktok.com/@_/video/{vid}"
            if not tiktok(url):
                continue
            views = number(
                row.get("period_views")
                or row.get("chart_views")
                or row.get("daily_views")
                or row.get("period_play_count")
                or row.get("views_in_period")
                or 0
            )
            pos = number(row.get("rank") or 0)
            if pos < 0 or views < 0:
                continue
            if views <= 0 and pos <= 0:
                continue
            candidates.append(
                {
                    "url": url,
                    "market": row.get("market") or row.get("country"),
                    "views": views,
                    "rank": pos or 9999,
                    "caption": row.get("caption", ""),
                    "date": row.get("chart_date"),
                    "collected_at": row.get("collected_at", feed["collected_at"]),
                }
            )
        except (TypeError, ValueError, AttributeError):
            continue
    if not candidates:
        raise ValueError(
            f"Keine verwertbaren TikTok-Tagesdaten. {feed.get('errors', {})}"
        )
    candidates.sort(
        key=lambda c: (-c["views"], c["rank"], c["market"] != "US", c["url"])
    )
    unique = {}
    for c in candidates:
        unique.setdefault(c["url"].split("?")[0].rstrip("/").split("/")[-1], c)
    return list(unique.values())
