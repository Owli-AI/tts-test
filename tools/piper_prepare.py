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

ROOT = Path(__file__).resolve().parents[1]
MODELS = (
    ("piper_medium", "rhasspy/piper-voices", "de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx"),
    ("piper_cc0", "Thorsten-Voice/Piper-Thorsten-CC0", "onnx/de_DE-thorsten_cc0-medium.onnx"),
    ("piper_kerstin", "rhasspy/piper-voices", "de/de_DE/kerstin/medium/de_DE-kerstin-medium.onnx"),
)
LICENSE_FIELDS = (
    "software", "weights", "training_data", "reference_voice",
    "output_rights", "attribution", "checked_date",
)


def license_evidence_for_revision(voice, repo, revision, license_by_id):
    """Use register conclusions only for the exact revision they reviewed."""
    record = license_by_id.get(voice, {})
    registered_revision = record.get("revision")
    selected_revision = f"{repo}@{revision}"
    details = {field: record.get(field) for field in LICENSE_FIELDS}
    sources = record.get("evidence") or []
    if registered_revision == selected_revision:
        return record.get("status", "unverified"), {
            "reviewed_revision": registered_revision,
            **details,
            "sources": sources,
        }
    return "unverified", {
        "status_note": (
            f"The selected revision {selected_revision} has no matching license review. "
            f"The following register entry for {registered_revision or 'no recorded revision'} "
            "is historical and does not establish rights for it."
        ),
        "historical_reference": {
            "revision": registered_revision,
            "status": record.get("status", "unverified"),
            **details,
            "sources": sources,
        },
    }


def main():
    from huggingface_hub import HfApi, hf_hub_download

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--official-revision", help="Exact HF commit; omit for current main, resolved once")
    parser.add_argument("--cc0-revision", help="Exact HF commit; omit for current main, resolved once")
    parser.add_argument("--baseline-model", type=Path, help="Read-only path to the project's existing Thorsten baseline ONNX")
    parser.add_argument("--baseline-config", type=Path, help="Read-only path to its existing Piper JSON sidecar")
    parser.add_argument("--hardware", default="unknown")
    args = parser.parse_args()
    if bool(args.baseline_model) != bool(args.baseline_config):
        parser.error("--baseline-model and --baseline-config must be provided together")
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
    candidate_register = json.loads((ROOT / "data/candidates.json").read_text(encoding="utf-8"))
    license_by_id = {candidate["id"]: candidate.get("license", {})
                     for candidate in candidate_register["candidates"]}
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
        model_config = json.loads(Path(paths[1]).read_text(encoding="utf-8"))
        license_status, license_evidence = license_evidence_for_revision(
            voice, repo, revision, license_by_id)
        config["voices"].append({
            "id": voice, "engine": "piper", "engine_version": version, "revision": revision,
            "source_repo": repo, "command": [sys.executable, "-m", "piper_tts", "-m", paths[0],
                                             "-c", paths[1], "--input-file", "{input}", "-f", "{output}"],
            "model_files": paths, "parameters": model_config.get("inference", {}), "inference_seed": None,
            "license_status": license_status,
            "license_evidence": license_evidence,
        })
    if args.baseline_model:
        model = args.baseline_model.expanduser().resolve(strict=True)
        sidecar = args.baseline_config.expanduser().resolve(strict=True)
        if not model.is_file() or not sidecar.is_file():
            raise ValueError("Baseline ONNX and JSON sidecar must both be existing files")
        baseline_config = json.loads(sidecar.read_text(encoding="utf-8"))
        config["voices"].insert(0, {
            "id": "piper_baseline", "engine": "piper", "engine_version": version,
            "revision": "unresolved-local-copy", "source_repo": "local-installed-copy",
            "command": [sys.executable, "-m", "piper_tts", "-m", str(model), "-c", str(sidecar),
                        "--input-file", "{input}", "-f", "{output}"],
            "model_files": [str(model), str(sidecar)],
            "parameters": baseline_config.get("inference", {}), "inference_seed": None,
            "license_status": "restricted",
            "license_evidence": {
                "software": "Piper 1.9.0, installed only in this isolated test environment (GPL-3.0-or-later)",
                "weights": "Existing Thorsten High copy; upstream revision unresolved; SHA-256 recorded in run manifest",
                "training_data": "Thorsten data marked CC0 in model card; model is derived from Lessac High, whose data-use terms restrict use to research/exploration",
                "reference_voice": "Thorsten dataset; no separate consent or model-output grant verified",
                "output_rights": "Unclear/restricted due to Lessac ancestry; internal local comparison only; do not publish audio",
                "attribution": "No publication permitted on current evidence",
                "checked_date": "2026-12-12",
                "sources": [
                    "https://huggingface.co/rhasspy/piper-voices/tree/main/de/de_DE/thorsten/high",
                    "https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md",
                    "https://github.com/Owli-AI/owli-audio-description/blob/main/docs/experiments/M1_SERVER_INVENTORY.md",
                ],
            },
        })
    (out / "config.local.json").write_text(json.dumps(config, indent=2) + "\n")
    (out / "pip-freeze.txt").write_text(subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True))
    print("Resolved revisions:", json.dumps(revisions))
    if args.baseline_model:
        print("Prepared local configuration with the read-only existing AD baseline and three pinned public voices.")
    else:
        print("Prepared local configuration with three pinned public voices; pass both baseline paths for the AD reference.")
    print("License evidence is attached per voice; unresolved weight/output rights still block publication.")


if __name__ == "__main__":
    main()
