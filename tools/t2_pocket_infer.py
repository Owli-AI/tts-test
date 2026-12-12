"""CPU-only, offline adapter for pinned public Pocket TTS no-cloning weights."""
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--voice", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    if args.threads != 1:
        parser.error("Pocket TTS v4.0.1 fixes CPU inference to one PyTorch thread")
    for path in (args.config, args.voice, args.input):
        if not path.is_file():
            parser.error(f"required local file is missing: {path}")
    if args.output.exists():
        parser.error("output must be a new file")
    config_text = args.config.read_text(encoding="utf-8")
    if any(prefix in config_text for prefix in ("hf://", "https://", "http://")):
        raise ValueError("local config still contains a remote model, tokenizer, or voice URL")

    text = args.input.read_text(encoding="utf-8")
    if not text.strip() or text != text.strip():
        raise ValueError("input must be non-empty and have no leading/trailing whitespace")
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"

    import numpy as np
    import soundfile as sf
    import torch
    from pocket_tts import TTSModel
    from pocket_tts.models.text_chunking import split_into_best_sentences

    if torch.version.cuda is not None or torch.cuda.is_available():
        raise RuntimeError("CPU-only PyTorch is required")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model = TTSModel.load_model(config=str(args.config), quantize=False)
    if model.sample_rate != 24000:
        raise ValueError(f"unexpected Pocket sample rate: {model.sample_rate}")
    # The config points exclusively to kyutai/pocket-tts-without-voice-cloning.
    # Set the API guard explicitly so this adapter cannot accept prompt audio.
    model.has_voice_cloning = False
    voice_state = model.get_state_for_audio_prompt(args.voice)
    text_chunks = split_into_best_sentences(
        model.flow_lm.conditioner.tokenizer,
        text,
        max_tokens=50,
        pad_with_spaces_for_short_inputs=model.pad_with_spaces_for_short_inputs,
        remove_semicolons=model.remove_semicolons,
        append_terminal_punctuation=model.append_terminal_punctuation,
        capitalize_first_letter=model.capitalize_first_letter,
        replace_characters=model.replace_characters,
    )
    source_words = re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold(), re.UNICODE)
    chunk_words = re.findall(
        r"[^\W_]+", unicodedata.normalize("NFC", " ".join(text_chunks)).casefold(), re.UNICODE)
    chunk_token_counts = [len(model.flow_lm.conditioner.tokenizer(chunk)[0]) for chunk in text_chunks]
    if not text_chunks or source_words != chunk_words or max(chunk_token_counts) > 50:
        raise ValueError("Pocket text chunking failed exact word coverage or exceeded 50 tokens")
    # Pocket TTS performs autoregressive generation in a worker thread. PyTorch's
    # inference-mode tensors are thread-local, so tensors created under
    # inference_mode can fail when that worker mutates cached state. The pinned
    # upstream API is already decorated with no_grad on its generation methods.
    with torch.no_grad():
        audio_tensor = model.generate_audio(voice_state, text)
    audio = np.asarray(audio_tensor.detach().to(device="cpu", dtype=torch.float32).reshape(-1).numpy())
    if audio.size == 0 or not np.isfinite(audio).all() or float(np.max(np.abs(audio))) == 0:
        raise ValueError("Pocket TTS produced empty, silent, or non-finite audio")
    clipped_fraction = float(np.count_nonzero(np.abs(audio) > 1.0) / audio.size)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sf.write(args.output, audio, model.sample_rate, format="WAV", subtype="PCM_16")

    trace = {
        "adapter": "t2_pocket_no_cloning_cpu_v1",
        "engine": "kyutai-labs/pocket-tts@a922b912dfa366975294afb568d815b305acde5d",
        "pocket_tts_package_version": importlib.metadata.version("pocket-tts"),
        "input_sha256": sha256(args.input),
        "input_char_count": len(text),
        "input_word_count": len(re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text), re.UNICODE)),
        "input_text_passed_to_library_unchanged": True,
        "processed_text_chunks": text_chunks,
        "processed_chunk_token_counts": chunk_token_counts,
        "max_tokens_per_chunk": 50,
        "text_chunk_word_coverage": "exact Unicode word-token sequence before acoustic generation",
        "model_config_sha256": sha256(args.config),
        "voice_embedding_sha256": sha256(args.voice),
        "weights_path_source": "kyutai/pocket-tts-without-voice-cloning, local safetensors only",
        "voice_cloning_api_guard": "disabled",
        "device": "cpu",
        "torch_threads": 1,
        "model_temperature": model.temp,
        "sampler_decode_steps": model.sampler_decode_steps,
        "eos_threshold": model.eos_threshold,
        "quantized": False,
        "sample_rate_hz": model.sample_rate,
        "output_samples": int(audio.size),
        "output_duration_s": audio.size / model.sample_rate,
        "audio_encoding": "WAV/PCM_16LE",
        "pre_pcm16_clipped_sample_fraction": clipped_fraction,
        "inference_seed": None,
        "acoustic_lexical_completeness": "text chunks passed exact word coverage; API returned complete tensor; no ASR or human transcription was run",
    }
    args.output.with_suffix(".trace.json").write_text(
        json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "samples": int(audio.size), "trace": str(args.output.with_suffix('.trace.json'))}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"t2-pocket: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1)
