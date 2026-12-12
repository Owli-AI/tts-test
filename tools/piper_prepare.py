"""Download three public pilot voices to a NEW external directory; prepare local config.

Run with an isolated Python environment containing requirements/piper.txt.
Download is opt-in. No credentials, uploads or inference calls.
"""
import argparse
import importlib.metadata
import json
import re
import subprocess
import sys
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download

ROOT = Path(__file__).resolve().parents[1]
MODELS = (
    ("piper_medium", "rhasspy/piper-voices", "de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx"),
    ("piper_cc0", "Thorsten-Voice/Piper-Thorsten-CC0", "onnx/de_DE-thorsten_cc0-medium.onnx"),
    ("piper_kerstin", "rhasspy/piper-voices", "de/de_DE/kerstin/medium/de_DE-kerstin-medium.onnx"),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--official-revision", help="Exact HF commit; omit for current main, resolved once")
    parser.add_argument("--cc0-revision", help="Exact HF commit; omit for current main, resolved once")
    parser.add_argument("--hardware", default="unknown")
    args = parser.parse_args()
    out = args.out.expanduser().resolve()
    if out == ROOT or ROOT in out.parents:
        raise ValueError("Use external directory")
    out.mkdir(parents=True, exist_ok=False)
    api = HfApi(token=False)
    repos = {
        "rhasspy/piper-voices": args.official_revision,
        "Thorsten-Voice/Piper-Thorsten-CC0": args.cc0_revision,
    }
    revisions = {}
    for repo, revision in repos.items():
        if revision is not None and not re.fullmatch(r"[a-f0-9]{40}", revision):
            raise ValueError("Use full lowercase 40-character commit SHA")
        resolved = revision or api.model_info(repo, revision="main", token=False, timeout=30).sha
        if not resolved or not re.fullmatch(r"[a-f0-9]{40}", resolved):
            raise ValueError("Cannot resolve exact revision")
        revisions[repo] = resolved
    config = {"schema_version": 1, "execution_seed": 42, "timeout_s": 180,
              "hardware": args.hardware, "voices": []}
    version = importlib.metadata.version("piper-tts")
    for voice, repo, filename in MODELS:
        directory = out / voice
        directory.mkdir()
        revision = revisions[repo]
        paths = []
        for remote in (filename, filename + ".json"):
            path = hf_hub_download(repo_id=repo, filename=remote, revision=revision,
                                   local_dir=directory, token=False)
            paths.append(str(Path(path).resolve()))
        # Store upstream model card separately from runtime config.
        card = "README.md" if voice == "piper_cc0" else str(Path(filename).parent / "MODEL_CARD")
        hf_hub_download(repo_id=repo, filename=card, revision=revision, local_dir=directory, token=False)
        config["voices"].append({
            "id": voice, "engine": "piper", "engine_version": version, "revision": revision,
            "source_repo": repo, "command": [sys.executable, "-m", "piper_tts", "-m", paths[0],
                                             "--input-file", "{input}", "-f", "{output}"],
            "model_files": paths, "parameters": {}, "inference_seed": None,
            "license_status": "unverified",
            "license_evidence": {"sources": ["https://huggingface.co/" + repo + "/blob/" + revision + "/" + card]},
        })
    (out / "config.local.json").write_text(json.dumps(config, indent=2) + "\n")
    (out / "pip-freeze.txt").write_text(subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True))
    print("Resolved revisions:", json.dumps(revisions))
    print("Prepared local configuration; verify licenses before publication and add actual AD baseline separately.")


if __name__ == "__main__":
    main()
