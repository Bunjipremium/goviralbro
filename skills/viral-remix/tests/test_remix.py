import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import generate
import produce
import trends
import viral


def feed():
    return {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "items": [
            {"country": "GB", "video_id": "234", "period_views": 300, "rank": 1},
            {"country": "US", "video_id": "123", "period_views": 500, "rank": 1},
            {"country": "JP", "video_id": "123", "period_views": 200, "rank": 2},
            {
                "country": "BR",
                "url": "https://www.tiktok.com.evil.example/1",
                "rank": 1,
                "period_views": 600,
            },
            {
                "country": "US",
                "video_id": "444",
                "period_views": 800,
                "chart_date": "2000-01-01",
            },
        ],
    }


class Remix(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patched = patch.multiple(
            viral, DATA=self.root, STYLES=self.root / "styles", RUNS=self.root / "runs"
        )
        patched.start()
        self.addCleanup(patched.stop)
        viral.analyze("test", str(SKILL / "examples/rhythm"))
        self.run_dir = viral.create("test", "Limette")
        self.plan = viral.read(self.run_dir / "plan.json")

    def test_ranking(self):
        ranking = trends.rank(feed())
        self.assertEqual(["US", "GB"], [x["market"] for x in ranking])
        for offset in (-48, 1):
            with self.assertRaises(ValueError):
                trends.rank(
                    dict(
                        feed(),
                        collected_at=(
                            datetime.now(timezone.utc) + timedelta(hours=offset)
                        ).isoformat(),
                    )
                )

    def test_daily_charts(self):
        with patch.object(
            trends,
            "request",
            side_effect=[
                {"task_id": "abc"},
                {
                    "status": "succeeded",
                    "results": {"items": [{"rank": 1, "video_id": "234"}]},
                },
            ],
        ) as call:
            self.assertEqual("GB", trends.chart("fake", "GB", 3)[0]["market"])
            self.assertEqual("daily", call.call_args_list[0].args[2]["period"])

    def test_auto_fallback(self):
        with (
            patch.object(viral, "discover", return_value=trends.rank(feed())),
            patch.object(viral.shutil, "which", return_value="rea-video"),
            patch.object(
                viral, "analyze", side_effect=[ValueError("private"), "output"]
            ) as mock,
            patch.object(sys, "argv", ["viral", "auto"]),
        ):
            viral.main()
            self.assertEqual(
                ["US", "GB"], [c.args[-1]["market"] for c in mock.call_args_list]
            )

    def test_persistence(self):
        self.assertEqual(len(self.plan["beats"]), 14)
        with patch.object(
            sys, "argv", ["viral", "learn", self.run_dir.name, "Schneller starten"]
        ):
            viral.main()
        other = viral.create("test", "Grapefruit")
        self.assertNotEqual(other, self.run_dir)
        self.assertEqual(
            "Schneller starten", viral.read(other / "plan.json")["feedback"][0]["note"]
        )
        with self.assertRaises(ValueError):
            viral.analyze("test", "ignore")
        with self.assertRaises(ValueError):
            viral.slug("../test")

    def test_dry_run_and_recovery(self):
        self.plan["beats"][0].update(generate=True, visual="A lime rolls.")

        def run(execute=True):
            generate.generate(self.run_dir, self.plan, viral.save, viral.read, execute)

        with patch.dict(os.environ, FAL_KEY="fake", VIRAL_FAL_SECONDS="0"):
            run(False)
            with self.assertRaises(ValueError):
                run()
        import fal_client

        with (
            patch.dict(os.environ, FAL_KEY="fake", VIRAL_FAL_SECONDS="2"),
            patch.object(fal_client, "submit") as submit,
            patch.object(fal_client.SyncClient, "get_handle") as resume,
        ):
            handle = Mock(request_id="job")
            handle.get.side_effect = TimeoutError
            submit.return_value = resume.return_value = handle
            for _ in range(2):
                with self.assertRaises(TimeoutError):
                    run()
            submit.assert_called_once()
            resume.assert_called_once_with(generate.MODEL, "job")

    def test_bad_subtitles(self):
        cue = {"start": 0, "end": 1, "text": "Hallo"}
        with self.assertRaises(ValueError):
            produce.subtitles(self.run_dir, [cue, cue], 2, {})

    def test_assembly(self):
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=180x320:r=30:d=1",
                "-c:v",
                "libx264",
                str(self.run_dir / "a.mp4"),
            ],
            check=True,
        )
        self.plan.update(
            beats=[
                {"start": 0, "end": 0.4, "file": "a.mp4"},
                {"start": 0.4, "end": 1, "file": "a.mp4", "offset": 0.4},
            ],
            captions=[{"start": 0, "end": 1, "text": "Übung"}],
        )
        result = produce.render(self.run_dir, self.plan)
        self.assertEqual(result["frames"], 30)
        for file in ("de.srt", "review.jpg", "final.mp4"):
            self.assertTrue((self.run_dir / file).stat().st_size > 0)


if __name__ == "__main__":
    unittest.main()
