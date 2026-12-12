import json
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from ttslab import cli
from tools.piper_prepare import license_evidence_for_revision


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
        self.assertTrue(all((r["sample_rate_hz"], r["channels"], r["sample_width_bits"], r["audio_encoding"])
                            == (16000, 1, 16, "WAV/PCM_16LE") for r in rows))
        self.assertTrue(all(r["rtf"] > 0 and (r["peak_rss_mb"] is None or r["peak_rss_mb"] > 0) for r in rows))
        self.assertTrue(cli.load(out / "manifest.json")["complete"])
        cli.bundle(out)
        with zipfile.ZipFile(out / "review.zip") as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn("logs", z.namelist())
            self.assertFalse(any(n.startswith("logs/") for n in z.namelist()))
            self.assertIn("pip-freeze.txt", z.namelist())
            self.assertTrue(any(name.endswith(".trace.json") for name in z.namelist()))

    def test_run_preserves_utf8_text_for_adapter(self):
        text = "Mädchen, François, 21:07 Uhr und Nummer 007."
        self.corpus = {"schema_version": 1, "repeat_ids": [], "repeat_count": 1,
                       "items": [{"id": "unicode", "text": text, "target_ms": 4000}]}
        code, out, rows = self.execute()
        self.assertEqual(code, 0)
        self.assertEqual(len(rows), 1)
        self.assertEqual((out / "inputs/unicode.txt").read_text(encoding="utf-8"), text)
        log = next((out / "logs").glob("*.log")).read_text(encoding="utf-8")
        self.assertIn('INPUT_TEXT="Mädchen, François, 21:07 Uhr und Nummer 007."', log)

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

    def test_paired_corpus_requires_shared_canonical_prompt(self):
        corpus = {"schema_version": 1, "repeat_ids": [], "repeat_count": 1, "items": [
            {"id": "raw", "text": "Die Nummer 007.", "target_ms": 1000, "category": "raw",
             "pair_id": "number", "canonical_prompt": "Die Nummer 007."},
            {"id": "normalized", "text": "Die Nummer null null sieben.", "target_ms": 1000,
             "category": "normalized", "pair_id": "number", "canonical_prompt": "Die Nummer 007."},
        ]}
        cli.validate_corpus(corpus)
        corpus["items"][1]["canonical_prompt"] = "Die Nummer null null sieben."
        with self.assertRaisesRegex(ValueError, "same canonical_prompt"):
            cli.validate_corpus(corpus)

    def test_paired_presentation_hides_conditions_and_randomizes_each_pair(self):
        corpus = {"schema_version": 1, "repeat_ids": [], "repeat_count": 1, "items": []}
        for pair_id, raw, normalized in (
                ("time", "Die Uhr zeigt 21:07 Uhr.", "Die Uhr zeigt einundzwanzig Uhr sieben."),
                ("date", "Der 3. Mai steht im Kalender.", "Der dritte Mai steht im Kalender."),
                ("number", "Die Nummer ist 007.", "Die Nummer ist null null sieben.")):
            corpus["items"].extend([
                {"id": f"{pair_id}_raw", "text": raw, "target_ms": 1000, "category": "raw",
                 "pair_id": pair_id, "canonical_prompt": raw},
                {"id": f"{pair_id}_norm", "text": normalized, "target_ms": 1000,
                 "category": "normalized", "pair_id": pair_id, "canonical_prompt": raw},
            ])
        corpus["items"].append({"id": "name", "text": "Miriam reicht François die Schlüssel.",
                                "target_ms": 1000, "category": "name",
                                "canonical_prompt": "Miriam reicht François die Schlüssel."})
        voices = [dict(self.voice, id="mock_a"), dict(self.voice, id="mock_b")]
        tasks = cli.plan(corpus, voices, 42)
        rows = [{"voice": voice["id"], "item": item["id"], "take": take, "status": "ok"}
                for voice, item, take in tasks]
        order = cli.blind_order(rows, 42)
        groups, clip_groups = cli.paired_review_groups(order, corpus, 42)
        page = cli.paired_html_page(groups)

        self.assertEqual(groups, cli.paired_review_groups(order, corpus, 42)[0])
        self.assertEqual(len(clip_groups), len(rows))
        self.assertNotIn("data-item", page)
        self.assertNotIn("pair_id", page)
        self.assertNotIn("normalized", page)
        self.assertNotIn("number_norm", page)
        self.assertIn("Die Uhr zeigt 21:07 Uhr.", page)
        self.assertEqual(page.count("<fieldset data-clip="), len(rows))
        self.assertIn("data-key=\"preferred\"", page)
        orientations = {
            clip_groups[entries[0][0]]["variant"]
            for group in groups if len(group["entries"]) == 2
            for entries in [group["entries"]]
            if clip_groups[entries[0][0]]["pair_id"] is not None
        }
        self.assertEqual(orientations, {"raw", "normalized"})

    def test_blind_ids_do_not_form_voice_blocks_with_shared_seed(self):
        corpus = cli.load(cli.ROOT / "data/corpus.json")
        voices = [{"id": name} for name in ("baseline", "medium", "cc0", "kerstin")]
        tasks = cli.plan(corpus, voices, 42)
        rows = [{"voice": voice["id"], "item": item["id"], "take": take, "status": "ok"}
                for voice, item, take in tasks]
        order = cli.blind_order(rows, 42)
        self.assertEqual(len(order), 96)
        self.assertEqual(order, cli.blind_order(rows, 42))
        self.assertEqual(len({clip for clip, _ in order}), 96)
        self.assertTrue(all(re.fullmatch(r"clip_[0-9a-f]{12}", clip) for clip, _ in order))
        by_clip_id = sorted(order, key=lambda pair: pair[0])
        for start in range(0, 96, 24):
            self.assertEqual({row["voice"] for _, row in by_clip_id[start:start + 24]},
                             {voice["id"] for voice in voices})

    def test_license_evidence_must_match_selected_revision(self):
        old_revision = "a" * 40
        new_revision = "b" * 40
        register = {"voice": {
            "revision": f"example/voices@{old_revision}",
            "status": "clear", "weights": "historical grant",
            "evidence": ["https://example.test/card"],
        }}
        status, evidence = license_evidence_for_revision(
            "voice", "example/voices", old_revision, register)
        self.assertEqual(status, "clear")
        self.assertEqual(evidence["reviewed_revision"], f"example/voices@{old_revision}")
        status, evidence = license_evidence_for_revision(
            "voice", "example/voices", new_revision, register)
        self.assertEqual(status, "unverified")
        self.assertNotIn("weights", evidence)
        self.assertEqual(evidence["historical_reference"]["weights"], "historical grant")
        self.assertIn(old_revision, evidence["status_note"])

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
