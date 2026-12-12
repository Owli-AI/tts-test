import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from ttslab import cli


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = Path(__file__).with_name("mock_engine.py").resolve()
        self.corpus = {"schema_version": 1, "repeat_ids": ["ad01"], "repeat_count": 3,
                       "items": [{"id": "ad01", "text": "Test.", "target_ms": 500}]}
        self.voice = {"id": "mock", "engine": "synthetic", "engine_version": "test",
                      "revision": "fixture", "model_files": [],
                      "command": [sys.executable, str(self.fixture), "ok", "{input}", "{output}"],
                      "license_status": "unverified"}
        self.config = {"schema_version": 1, "execution_seed": 42, "timeout_s": 2, "voices": [self.voice]}

    def execute(self):
        cli.write_json(self.root / "config.json", self.config)
        cli.write_json(self.root / "corpus.json", self.corpus)
        (self.root / "pip-freeze.txt").write_text("mock-package==1.0\n", encoding="utf-8")
        out = self.root / "run"
        code = cli.run(self.root / "config.json", self.root / "corpus.json", out)
        return code, out, cli.load(out / "results.json")["rows"]

    def test_primary_corpus(self):
        corpus = cli.load(cli.ROOT / "data/corpus.json")
        self.assertEqual(len(cli.plan(corpus, [self.voice], 42)), 24)

    def test_success_and_duration(self):
        code, out, rows = self.execute()
        self.assertEqual(code, 0)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r["duration_ms"] == 1000 and r["overrun_ms"] == 500 for r in rows))
        self.assertTrue(all(r["rtf"] > 0 and (r["peak_rss_mb"] is None or r["peak_rss_mb"] > 0) for r in rows))
        self.assertTrue(cli.load(out / "manifest.json")["complete"])
        cli.bundle(out)
        with zipfile.ZipFile(out / "review.zip") as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn("logs", z.namelist())
            self.assertFalse(any(n.startswith("logs/") for n in z.namelist()))
            self.assertIn("pip-freeze.txt", z.namelist())

    def test_failure(self):
        self.voice["command"][2] = "fail"
        code, _, rows = self.execute()
        self.assertEqual(code, 2)
        self.assertTrue(all(r["reason"] == "nonzero_exit" and r["duration_ms"] is None for r in rows))

    def test_timeout(self):
        self.voice["command"][2] = "timeout"
        self.config["timeout_s"] = 0.1
        code, _, rows = self.execute()
        self.assertEqual(code, 2)
        self.assertTrue(all(r["reason"] == "timeout" for r in rows))

    def test_invalid_wav(self):
        self.voice["command"][2] = "bad"
        code, _, rows = self.execute()
        self.assertEqual(code, 2)
        self.assertTrue(all(r["reason"] == "missing_or_invalid_wav_or_io" for r in rows))

    def test_missing_model(self):
        self.voice["model_files"] = [str(self.root / "missing.onnx")]
        code, _, rows = self.execute()
        self.assertEqual(code, 2)
        self.assertTrue(all(r["reason"] == "missing_model" for r in rows))

    def test_license_validation(self):
        self.voice["license_status"] = "made_up"
        with self.assertRaises(ValueError):
            cli.validate_config(self.config)

    def test_clear_license_requires_evidence(self):
        self.voice["license_status"] = "clear"
        with self.assertRaises(ValueError):
            cli.validate_config(self.config)

    def test_plan_reproducibility(self):
        self.assertEqual(cli.plan(self.corpus, [self.voice], 42), cli.plan(self.corpus, [self.voice], 42))

    def test_unsafe_id(self):
        self.voice["id"] = "../escape"
        with self.assertRaises(ValueError):
            cli.validate_config(self.config)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_blind_bundle(self):
        _, out, rows = self.execute()
        self.assertEqual(cli.blind_order(rows, 42), cli.blind_order(rows, 42))
        cli.blind(out, 42)
        page = (out / "blind-42/index.html").read_text()
        self.assertIn('<p class="prompt">Test.</p>', page)
        self.assertIn('data-item="ad01"', page)
        self.assertNotIn("mock__", page)
        self.assertEqual(len(list((out / "blind-42/audio").glob("*.wav"))), 3)
        metrics = cli.load(out / "blind-loudness-42.json")["clips"]
        self.assertEqual(len(metrics), 3)
        self.assertTrue(all(m["after_lufs"] is not None for m in metrics))
        cli.bundle(out)
        with zipfile.ZipFile(out / "review.zip") as z:
            self.assertIn("blind-loudness-42.json", z.namelist())
            self.assertNotIn("local-config.json", z.namelist())
            self.assertIn("blind-key-42.json", z.namelist())
            self.assertIn("blind-42/index.html", z.namelist())
            self.assertIsNone(z.testzip())


if __name__ == "__main__":
    unittest.main()
