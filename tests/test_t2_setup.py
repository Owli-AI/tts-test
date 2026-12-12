import hashlib
import tempfile
import unittest
from pathlib import Path
import sys

from tools.t2_config import environment_python, verify_artifact_records
from tools.t2_prepare import download, local_pocket_config


class T2SetupTests(unittest.TestCase):
    def test_environment_python_preserves_venv_entrypoint_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            link = Path(temp) / "bin" / "python"
            link.parent.mkdir()
            link.symlink_to(sys.executable)
            self.assertEqual(environment_python(link), str(link.absolute()))
            self.assertNotEqual(environment_python(link), sys.executable)

    def test_artifact_provenance_rejects_modified_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifact = root / "model.safetensors"
            artifact.write_bytes(b"verified weights")
            digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
            records = [{"path": "model.safetensors", "sha256": digest}]
            verify_artifact_records(root, records, {"model.safetensors": digest})
            artifact.write_bytes(b"changed weights")
            with self.assertRaisesRegex(ValueError, "pinned provenance"):
                verify_artifact_records(root, records, {"model.safetensors": digest})

    def test_pocket_config_rewrites_only_remote_weight_and_tokenizer_paths(self):
        source = (
            "weights_path: hf://gated/model.safetensors@abc\n"
            "weights_path_without_voice_cloning: hf://public/model.safetensors@def\n"
            "flow_lm:\n"
            "  lookup_table:\n"
            "    tokenizer_path: hf://public/tokenizer.json@def\n"
            "    tokenizer: tokenizers\n"
            "  transformer:\n"
            "    num_layers: 6\n"
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            result = local_pocket_config(source, root / "model.safetensors", root / "tokenizer.json")
        self.assertNotIn("hf://", result)
        self.assertNotIn("gated/model", result)
        self.assertIn('weights_path: "', result)
        self.assertIn('weights_path_without_voice_cloning: "', result)
        self.assertIn('tokenizer_path: "', result)
        self.assertIn("num_layers: 6", result)

    def test_download_rejects_bad_hash_without_leaving_partial_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.bin"
            source.write_bytes(b"pinned artifact")
            target = root / "out" / "artifact.bin"
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            download(source.as_uri(), target, source.stat().st_size, digest)
            self.assertEqual(target.read_bytes(), source.read_bytes())
            bad = root / "out" / "bad.bin"
            with self.assertRaisesRegex(ValueError, "verification failed"):
                download(source.as_uri(), bad, source.stat().st_size, "0" * 64)
            self.assertFalse(bad.exists())
            self.assertFalse(list(bad.parent.glob(".download-*")))


if __name__ == "__main__":
    unittest.main()
