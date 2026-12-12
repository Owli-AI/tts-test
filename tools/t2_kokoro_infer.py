"""CPU-only, offline adapter for the pinned German Kokoro forks."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import sys
import unicodedata
from pathlib import Path


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def word_tokens(text):
    normalized = unicodedata.normalize("NFC", text).casefold()
    return re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--voice", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    if not 1 <= args.threads <= 6:
        parser.error("--threads must be between 1 and 6 on this test host")
    for path in (args.model, args.voice, args.config, args.input):
        if not path.is_file():
            parser.error(f"required local file is missing: {path}")
    if args.output.exists():
        parser.error("output must be a new file")

    text = args.input.read_text(encoding="utf-8")
    if not text.strip() or text != text.strip():
        raise ValueError("input must be non-empty and have no leading/trailing whitespace")

    # Fail closed if a dependency tries to resolve a model or voice online.
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["OMP_NUM_THREADS"] = str(args.threads)
    os.environ["MKL_NUM_THREADS"] = str(args.threads)

    import numpy as np
    import soundfile as sf
    import torch
    from kokoro import KModel, KPipeline

    if torch.version.cuda is not None or torch.cuda.is_available():
        raise RuntimeError("CPU-only PyTorch is required")
    torch.set_num_threads(args.threads)
    torch.set_num_interop_threads(1)

    # KModel's pinned implementation loads model.pth with weights_only=True.
    # Voice packs are loaded explicitly with the same restricted loader.
    model = KModel(repo_id="hexgrad/Kokoro-82M", config=str(args.config), model=str(args.model))
    model = model.to("cpu").eval()
    voice = torch.load(args.voice, map_location="cpu", weights_only=True)
    if not isinstance(voice, torch.Tensor):
        raise TypeError("voice pack must contain one safe tensor")

    pipeline = KPipeline(lang_code="d", repo_id="hexgrad/Kokoro-82M", model=model, device="cpu")
    original_g2p = pipeline.g2p
    workaround = {"short_u_phoneme_replacements": 0}

    def compatible_g2p(value):
        phonemes, tokens = original_g2p(value)
        workaround["short_u_phoneme_replacements"] += phonemes.count("ʏ")
        return phonemes.replace("ʏ", "y"), tokens

    pipeline.g2p = compatible_g2p
    chunks = []
    emitted_graphemes = []
    chunk_lengths = []
    with torch.inference_mode():
        for result in pipeline(text, voice=voice, speed=1.0):
            if not result.graphemes or not result.phonemes or result.audio is None:
                raise ValueError("Kokoro returned an empty text or audio chunk")
            if len(result.phonemes) >= 510:
                raise ValueError("phoneme chunk reached the upstream 510-character truncation boundary")
            chunk = result.audio.detach().to(device="cpu", dtype=torch.float32).numpy().reshape(-1)
            if chunk.size == 0 or not np.isfinite(chunk).all():
                raise ValueError("Kokoro returned empty or non-finite audio")
            chunks.append(chunk)
            emitted_graphemes.append(result.graphemes)
            chunk_lengths.append({"grapheme_chars": len(result.graphemes), "phoneme_chars": len(result.phonemes),
                                  "samples": int(chunk.size)})

    actual_words = word_tokens(text)
    emitted_words = word_tokens(" ".join(emitted_graphemes))
    if not chunks or actual_words != emitted_words:
        raise ValueError("Kokoro text coverage check failed; output was not accepted")
    audio = np.concatenate(chunks).astype(np.float32, copy=False)
    if not np.isfinite(audio).all() or float(np.max(np.abs(audio))) == 0:
        raise ValueError("Kokoro produced silent or non-finite audio")
    clipped_fraction = float(np.count_nonzero(np.abs(audio) > 1.0) / audio.size)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sf.write(args.output, audio, 24000, format="WAV", subtype="PCM_16")
    trace = {
        "adapter": "t2_kokoro_safe_cpu_v1",
        "engine": "semidark/kokoro@b96fef95e6a746495f92443fac7c688f90fc57fc",
        "g2p": "semidark/misaki@6d252a2e02f3b030f22f56686f1a73786c16ffc8",
        "kokoro_package_version": importlib.metadata.version("kokoro"),
        "input_sha256": sha256(args.input),
        "input_word_count": len(actual_words),
        "processed_word_count": len(emitted_words),
        "text_coverage_check": "exact Unicode word-token sequence from returned grapheme chunks",
        "processed_chunks": chunk_lengths,
        "short_u_phoneme_replacements": workaround["short_u_phoneme_replacements"],
        "voice_pack_sha256": sha256(args.voice),
        "model_sha256": sha256(args.model),
        "config_sha256": sha256(args.config),
        "device": "cpu",
        "torch_threads": args.threads,
        "speed": 1.0,
        "sample_rate_hz": 24000,
        "audio_encoding": "WAV/PCM_16LE",
        "pre_pcm16_clipped_sample_fraction": clipped_fraction,
        "inference_seed": None,
        "acoustic_lexical_completeness": "not machine-transcribed; human check remains necessary",
    }
    args.output.with_suffix(".trace.json").write_text(
        json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "samples": int(audio.size), "trace": str(args.output.with_suffix('.trace.json'))}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"t2-kokoro: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1)
