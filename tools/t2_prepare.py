"""Download pinned T2 model artifacts into an external, hash-verified workspace."""
import argparse
import hashlib
import json
import os
import re
import tempfile
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KOKORO_REV = "734e593d320a3d876bede7020f773dfd481a0cc7"
VICTORIA_REV = "ce81e200ff9203e1a3b042cd678c48e3ffb85cef"
POCKET_GERMAN_REV = "1e08e6a23401048648a9fdcfde2f89348215c2a7"
POCKET_24L_REV = "4e1e0a3e611c51c0b4ed8174fc10f32a54644303"
POCKET_CODE_REV = "a922b912dfa366975294afb568d815b305acde5d"

ARTIFACTS = (
    ("kokoro/thorsten/config.json", "https://huggingface.co/Thorsten-Voice/Kokoro/resolve/" + KOKORO_REV + "/config.json", 2351,
     "5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f", "Thorsten-Voice/Kokoro", KOKORO_REV, "config.json"),
    ("kokoro/thorsten/model_ep5.pth", "https://huggingface.co/Thorsten-Voice/Kokoro/resolve/" + KOKORO_REV + "/model_ep5.pth", 327231582,
     "0bbe3f8d6a97b74352aae58f344531eb291bb8b4738bf3c9476e97ec63d68ded", "Thorsten-Voice/Kokoro", KOKORO_REV, "model_ep5.pth"),
    ("kokoro/thorsten/voices/thorsten_ep5.pt", "https://huggingface.co/Thorsten-Voice/Kokoro/resolve/" + KOKORO_REV + "/voices/thorsten_ep5.pt", 523445,
     "63ead702015953db38cf5640bb19b1d32fed6a5e9e597372388cc17498f0eccd", "Thorsten-Voice/Kokoro", KOKORO_REV, "voices/thorsten_ep5.pt"),
    ("kokoro/victoria/model.pth", "https://huggingface.co/kikiri-tts/kikiri-german-victoria/resolve/" + VICTORIA_REV + "/kikiri_german_victoria_ep10.pth", 327231582,
     "128d1c4a4184a459f23cb307a6cbbb8e9c076c2526f86e18594c1b320a81e00c", "kikiri-tts/kikiri-german-victoria", VICTORIA_REV, "kikiri_german_victoria_ep10.pth"),
    ("kokoro/victoria/voices/victoria.pt", "https://huggingface.co/kikiri-tts/kikiri-german-victoria/resolve/" + VICTORIA_REV + "/voices/victoria.pt", 523445,
     "18dbcf0afa7b737e450e6ba769ee898a5aae1d90218265ff4c95422f4693da50", "kikiri-tts/kikiri-german-victoria", VICTORIA_REV, "voices/victoria.pt"),
    ("pocket/shared/tokenizer.json", "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/" + POCKET_24L_REV + "/languages/german/tokenizer.json", 245966,
     "2d77849811e3d1b6ae80e5b11b203f57e1847901104d8a0573b34f46f8dddb53", "kyutai/pocket-tts-without-voice-cloning", POCKET_24L_REV, "languages/german/tokenizer.json"),
    ("pocket/german/model.safetensors", "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/" + POCKET_GERMAN_REV + "/languages/german/model.safetensors", 219029196,
     "9fe42605604832349e3f495177bde56b77ae8fee73b2ed4b63236092ccde7621", "kyutai/pocket-tts-without-voice-cloning", POCKET_GERMAN_REV, "languages/german/model.safetensors"),
    ("pocket/german/embeddings/juergen.safetensors", "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/" + POCKET_GERMAN_REV + "/languages/german/embeddings/juergen.safetensors", 6096696,
     "65104a25b2aa797c50b2cee555cb75deb6abba10169168b95857227a054126d1", "kyutai/pocket-tts-without-voice-cloning", POCKET_GERMAN_REV, "languages/german/embeddings/juergen.safetensors"),
    ("pocket/german_24l/model.safetensors", "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/" + POCKET_24L_REV + "/languages/german_24l/model.safetensors", 672178676,
     "78d0155b017a6d1222989af521c60d7df5b4a179fa70ef65ce0379b5a1a59312", "kyutai/pocket-tts-without-voice-cloning", POCKET_24L_REV, "languages/german_24l/model.safetensors"),
    ("pocket/german_24l/embeddings/juergen.safetensors", "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/" + POCKET_24L_REV + "/languages/german_24l/embeddings/juergen.safetensors", 24976728,
     "da0d8a03789ef661bc8c19cd0e6f248dd56ad237041a13a0f1bb0bc8a5d338d7", "kyutai/pocket-tts-without-voice-cloning", POCKET_24L_REV, "languages/german_24l/embeddings/juergen.safetensors"),
)

CONFIGS = (
    ("pocket/german/pocket-local.yaml", "german.yaml", "6e871faf965703751273b6b7878867dd40dd5796991f868742607741bcb78df9",
     "pocket/german/model.safetensors"),
    ("pocket/german_24l/pocket-local.yaml", "german_24l.yaml", "086a0acd5010e4475cde8224ec3d73b147dd5d6eb36a0ddbdcab64fe8346d000",
     "pocket/german_24l/model.safetensors"),
)


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(url, target, size, expected_sha):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if target.is_file() and target.stat().st_size == size and sha256(target) == expected_sha:
            return
        raise ValueError(f"existing artifact does not match pinned checksum: {target}")
    fd, temp_name = tempfile.mkstemp(prefix=".download-", dir=target.parent)
    os.close(fd)
    temp = Path(temp_name)
    digest = hashlib.sha256()
    count = 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Owli-TTS-T2-preparer/1.0"})
        with urllib.request.urlopen(request, timeout=120) as response, temp.open("wb") as stream:
            declared = response.headers.get("Content-Length")
            if declared and int(declared) != size:
                raise ValueError(f"unexpected Content-Length for {target}")
            while chunk := response.read(1024 * 1024):
                count += len(chunk)
                if count > size:
                    raise ValueError(f"artifact exceeded pinned size: {target}")
                digest.update(chunk)
                stream.write(chunk)
        if count != size or digest.hexdigest() != expected_sha:
            raise ValueError(f"size/hash verification failed for {target}")
        temp.replace(target)
    finally:
        if temp.exists():
            temp.unlink()


def fetch_text(url, expected_sha):
    request = urllib.request.Request(url, headers={"User-Agent": "Owli-TTS-T2-preparer/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != expected_sha:
        raise ValueError(f"pinned configuration hash mismatch for {url}")
    return data.decode("utf-8")


def local_pocket_config(source, model, tokenizer):
    replacements = {
        "weights_path": str(model.resolve()),
        "weights_path_without_voice_cloning": str(model.resolve()),
        "tokenizer_path": str(tokenizer.resolve()),
    }
    seen = set()
    output = []
    pattern = re.compile(r"^(\s*)(weights_path|weights_path_without_voice_cloning|tokenizer_path):.*$")
    for line in source.splitlines():
        match = pattern.match(line)
        if match:
            indent, key = match.groups()
            line = f"{indent}{key}: {json.dumps(replacements[key], ensure_ascii=False)}"
            seen.add(key)
        output.append(line)
    if seen != set(replacements):
        raise ValueError(f"unexpected upstream Pocket config keys: {sorted(seen)}")
    result = "\n".join(output) + "\n"
    if any(prefix in result for prefix in ("hf://", "https://", "http://")):
        raise ValueError("local Pocket config retained a remote path")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    out = args.out.expanduser().resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error("model artifacts must be stored outside the repository")
    out.mkdir(parents=True, exist_ok=True)
    artifact_manifest = []
    for relative, url, size, expected_sha, repo, revision, filename in ARTIFACTS:
        target = out / relative
        download(url, target, size, expected_sha)
        artifact_manifest.append({"path": relative, "repo": repo, "revision": revision,
                                  "filename": filename, "size_bytes": size, "sha256": expected_sha,
                                  "url": url})

    pocket_tokenizer = out / "pocket/shared/tokenizer.json"
    for relative, source_name, source_sha, model_relative in CONFIGS:
        code_config = f"https://raw.githubusercontent.com/kyutai-labs/pocket-tts/{POCKET_CODE_REV}/pocket_tts/config/{source_name}"
        source = fetch_text(code_config, source_sha)
        config_path = out / relative
        content = local_pocket_config(source, out / model_relative, pocket_tokenizer)
        content_sha = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if config_path.exists():
            if not config_path.is_file() or sha256(config_path) != content_sha:
                raise ValueError(f"existing derived config differs from pinned input: {config_path}")
        else:
            config_path.parent.mkdir(parents=True, exist_ok=True)
            config_path.write_text(content, encoding="utf-8")
        artifact_manifest.append({"path": relative, "repo": "kyutai-labs/pocket-tts",
                                  "revision": POCKET_CODE_REV, "filename": f"pocket_tts/config/{source_name}",
                                  "source_sha256": source_sha, "sha256": content_sha,
                                  "derived_from": code_config,
                                  "path_rewrites": "both weight keys point to the public no-cloning artifact; tokenizer path is local"})
    manifest = {"schema_version": 1, "artifacts": artifact_manifest}
    manifest_path = out / "provenance.json"
    serialized = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    if manifest_path.exists() and manifest_path.read_text(encoding="utf-8") != serialized:
        raise ValueError(f"existing provenance differs: {manifest_path}")
    manifest_path.write_text(serialized, encoding="utf-8")
    print(manifest_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
