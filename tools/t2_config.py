"""Build the external, pinned T2 run configuration from verified local assets."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIPER = {
    "piper_cc0": {
        "revision": "9beb8542b91ec176ad58adbf9f6085f96b6caa17",
        "source_repo": "Thorsten-Voice/Piper-Thorsten-CC0",
        "onnx": "piper_cc0/onnx/de_DE-thorsten_cc0-medium.onnx",
        "json": "piper_cc0/onnx/de_DE-thorsten_cc0-medium.onnx.json",
        "hashes": ("3fb6d89734bba7b995e398955722a1aae8ccd237bf64ed67f5256f79300fb62f",
                   "d5909431612ff35daa899ed89c26fffa0de037a64559a9e4aecd80c7fddb9c41"),
        "parameters": {"noise_scale": 0.667, "length_scale": 1.0, "noise_w_scale": 0.8},
    },
    "piper_kerstin": {
        "revision": "5e5cbfd83ff2692b1220d72e3effc4a4a62c6dd7",
        "source_repo": "rhasspy/piper-voices",
        "onnx": "piper_kerstin/de/de_DE/kerstin/medium/de_DE-kerstin-medium.onnx",
        "json": "piper_kerstin/de/de_DE/kerstin/medium/de_DE-kerstin-medium.onnx.json",
        "hashes": ("c56d70475fb99248a20e60dafbcd107475e60d7e01deec18ba65201d288d015d",
                   "cf620f4fa16400f7e49d16b08fda3979d50f12d245870c0657e3b2e7ebf05081"),
        "parameters": {"noise_scale": 0.5, "length_scale": 1.0, "noise_w_scale": 0.333},
    },
}


def license_snapshot(candidate):
    license_data = candidate["license"]
    result = {key: license_data[key] for key in (
        "software", "weights", "training_data", "reference_voice", "output_rights",
        "attribution", "checked_date")}
    result["sources"] = list(license_data["evidence"])
    return license_data["status"], result


def local(path):
    return str(Path(path).resolve())


def environment_python(path):
    # Keep the venv entry-point symlink; resolve() would escape to system Python.
    return str(Path(path).expanduser().absolute())


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def piper_voice(identifier, root, python, candidate):
    spec = PIPER[identifier]
    model_path, config_path = root / spec["onnx"], root / spec["json"]
    for path, digest in zip((model_path, config_path), spec["hashes"]):
        if not path.is_file() or sha256(path) != digest:
            raise ValueError(f"Piper reference does not match pinned SHA-256: {path}")
    params = spec["parameters"]
    command = [environment_python(python), "-m", "piper_tts", "-m", local(model_path), "-c", local(config_path),
               "--input-file", "{input}", "-f", "{output}", "--noise-scale", str(params["noise_scale"]),
               "--length-scale", str(params["length_scale"]), "--noise-w-scale", str(params["noise_w_scale"])]
    status, evidence = license_snapshot(candidate)
    return {"id": identifier, "engine": "piper", "engine_version": "1.9.0",
            "source_repo": spec["source_repo"], "revision": spec["revision"],
            "model_files": [local(model_path), local(config_path)], "command": command,
            "parameters": params, "inference_seed": None, "license_status": status,
            "license_evidence": evidence}


def kokoro_voice(identifier, root, python, adapter, candidate, checkpoint, voice_file,
                 epoch, workaround=False):
    model_path, voice_path = root / checkpoint, root / voice_file
    config_path = root / "kokoro/thorsten/config.json"
    files = [model_path, voice_path, config_path]
    if any(not p.is_file() for p in files):
        raise ValueError(f"Missing verified Kokoro asset for {identifier}")
    command = [environment_python(python), local(adapter), "--model", local(model_path), "--voice", local(voice_path),
               "--config", local(config_path), "--threads", "6", "{input}", "{output}"]
    params = {"checkpoint_epoch": epoch, "speed": 1.0, "torch_threads": 6}
    if workaround:
        params["g2p_workaround"] = "ʏ→y in phonemes only"
    status, evidence = license_snapshot(candidate)
    return {"id": identifier, "engine": "kokoro", "engine_version": "0.9.4",
            "source_repo": "semidark/kokoro", "revision": candidate["license"]["revision"],
            "model_files": [local(p) for p in files], "command": command,
            "parameters": params, "inference_seed": None, "license_status": status,
            "license_evidence": evidence}


def pocket_voice(identifier, root, python, adapter, candidate, variant):
    variant_root = root / "pocket" / variant
    config_path = variant_root / "pocket-local.yaml"
    model_path = variant_root / "model.safetensors"
    voice_path = variant_root / "embeddings/juergen.safetensors"
    tokenizer = root / "pocket/shared/tokenizer.json"
    files = [config_path, model_path, voice_path, tokenizer]
    if any(not p.is_file() for p in files):
        raise ValueError(f"Missing verified Pocket asset for {identifier}")
    command = [environment_python(python), local(adapter), "--config", local(config_path), "--voice", local(voice_path),
               "--threads", "1", "{input}", "{output}"]
    status, evidence = license_snapshot(candidate)
    return {"id": identifier, "engine": "pocket-tts", "engine_version": "4.0.1",
            "source_repo": "kyutai-labs/pocket-tts", "revision": candidate["license"]["revision"],
            "model_files": [local(p) for p in files], "command": command,
            "parameters": {"variant": variant, "quantized": False, "torch_threads": 1,
                           "voice_embedding": "juergen.safetensors", "voice_cloning_api_guard": "disabled"},
            "inference_seed": None, "license_status": status, "license_evidence": evidence}


def build(artifact_root, piper_root, env_pythons):
    candidates = {c["id"]: c for c in json.loads((ROOT / "data/candidates.json").read_text(encoding="utf-8"))["candidates"]}
    adapter_k = ROOT / "tools/t2_kokoro_infer.py"
    adapter_p = ROOT / "tools/t2_pocket_infer.py"
    voices = [
        piper_voice("piper_cc0", piper_root, env_pythons["piper"], candidates["piper_cc0"]),
        piper_voice("piper_kerstin", piper_root, env_pythons["piper"], candidates["piper_kerstin"]),
        kokoro_voice("kokoro_thorsten", artifact_root, env_pythons["kokoro"], adapter_k,
                     candidates["kokoro_thorsten"], "kokoro/thorsten/model_ep5.pth",
                     "kokoro/thorsten/voices/thorsten_ep5.pt", 5, True),
        kokoro_voice("kokoro_victoria", artifact_root, env_pythons["kokoro"], adapter_k,
                     candidates["kokoro_victoria"], "kokoro/victoria/model.pth",
                     "kokoro/victoria/voices/victoria.pt", 10),
        pocket_voice("pocket_de", artifact_root, env_pythons["pocket"], adapter_p,
                     candidates["pocket_de"], "german"),
        pocket_voice("pocket_de_24l", artifact_root, env_pythons["pocket"], adapter_p,
                     candidates["pocket_de_24l"], "german_24l"),
    ]
    return {"schema_version": 1, "execution_seed": 42, "timeout_s": 600,
            "hardware": "Set this to the actual local CPU and memory before running.", "voices": voices}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--piper-models", type=Path, required=True)
    parser.add_argument("--piper-python", type=Path, required=True)
    parser.add_argument("--kokoro-python", type=Path, required=True)
    parser.add_argument("--pocket-python", type=Path, required=True)
    parser.add_argument("--hardware", required=True, help="CPU, core/thread count, and installed RAM")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    out = args.out.expanduser().resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error("run config must be outside the repository")
    artifact_root, piper_root = args.artifacts.expanduser().resolve(), args.piper_models.expanduser().resolve()
    for env, path in (("piper", args.piper_python), ("kokoro", args.kokoro_python), ("pocket", args.pocket_python)):
        if not path.expanduser().resolve().is_file():
            parser.error(f"missing {env} environment executable")
    if not (artifact_root / "provenance.json").is_file():
        parser.error("artifact provenance.json is missing; run tools/t2_prepare.py first")
    config = build(artifact_root, piper_root,
                   {"piper": args.piper_python, "kokoro": args.kokoro_python, "pocket": args.pocket_python})
    config["hardware"] = args.hardware.strip()
    if not config["hardware"]:
        parser.error("hardware description cannot be empty")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(artifact_root / "provenance.json", out.parent / "model-provenance.json")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
