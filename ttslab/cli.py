"""Small offline benchmark. Only execute trusted local configuration."""
import argparse
import csv
import hashlib
import html
import json
import math
import os
import signal
import random
import re
import shutil
import subprocess
import sys
import time
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r"[a-z][a-z0-9_]{0,63}\Z")
LICENSE_STATES = {"unverified", "clear", "unclear", "restricted"}
RATINGS = ("naturalness", "intelligibility", "pronunciation", "ad_style", "consistency")
FIELDS = ("voice", "item", "take", "target_ms", "status", "reason", "audio", "duration_ms",
          "overrun_ms", "elapsed_s", "rtf", "peak_rss_mb", "peak_vram_mb", "audio_sha256",
          "sample_rate_hz", "channels", "sample_width_bits", "audio_encoding")


def load(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if value.get("schema_version") != 1:
        raise ValueError("Unsupported schema_version")
    return value


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def validate_id(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("Invalid identifier")
    return value


def validate_corpus(corpus):
    items = corpus["items"]
    if not items:
        raise ValueError("Empty corpus")
    ids = set()
    paired = {}
    for item in items:
        name = validate_id(item["id"])
        if name in ids or not isinstance(item["text"], str) or not item["text"].strip():
            raise ValueError("Duplicate or empty corpus item")
        if type(item["target_ms"]) is not int or item["target_ms"] <= 0:
            raise ValueError("Invalid target_ms")
        if "pair_id" in item:
            pair_id = validate_id(item["pair_id"])
            variant = item.get("category")
            prompt = item.get("canonical_prompt")
            if variant not in {"raw", "normalized"} or not isinstance(prompt, str) or not prompt.strip():
                raise ValueError("Paired items require raw/normalized category and canonical_prompt")
            paired.setdefault(pair_id, []).append((variant, prompt))
        elif "canonical_prompt" in item and (
                not isinstance(item["canonical_prompt"], str) or not item["canonical_prompt"].strip()):
            raise ValueError("Invalid canonical_prompt")
        ids.add(name)
    for pair_id, variants in paired.items():
        if len(variants) != 2 or {variant for variant, _ in variants} != {"raw", "normalized"}:
            raise ValueError(f"Pair {pair_id} must have exactly one raw and one normalized item")
        if variants[0][1] != variants[1][1]:
            raise ValueError(f"Pair {pair_id} items must share the same canonical_prompt")
    if not set(corpus["repeat_ids"]) <= ids:
        raise ValueError("Unknown repeat_id")
    if type(corpus["repeat_count"]) is not int or not 1 <= corpus["repeat_count"] <= 10:
        raise ValueError("Invalid repeat_count")


def validate_config(config):
    if not config["voices"]:
        raise ValueError("No voices")
    ids = set()
    timeout = config["timeout_s"]
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 600:
        raise ValueError("Invalid timeout")
    for voice in config["voices"]:
        name = validate_id(voice["id"])
        if name in ids:
            raise ValueError("Duplicate voice")
        ids.add(name)
        if voice["license_status"] not in LICENSE_STATES:
            raise ValueError("Invalid license status")
        if voice["license_status"] == "clear":
            evidence = voice.get("license_evidence")
            required = ("software", "weights", "training_data", "reference_voice",
                        "output_rights", "attribution", "checked_date", "sources")
            if not isinstance(evidence, dict) or any(not evidence.get(k) for k in required):
                raise ValueError("Clear status requires documented license evidence")
            if not isinstance(evidence["sources"], list) or not evidence["sources"]:
                raise ValueError("License evidence needs source URLs")
        cmd = voice["command"]
        if not isinstance(cmd, list) or not all(isinstance(x, str) for x in cmd):
            raise ValueError("Command must be an argv list")
        if not cmd or not Path(cmd[0]).is_absolute() or cmd.count("{input}") != 1 or cmd.count("{output}") != 1:
            raise ValueError("Use absolute executable and exact input/output placeholders")
        if not isinstance(voice["model_files"], list) or not all(isinstance(x, str) and Path(x).is_absolute() for x in voice["model_files"]):
            raise ValueError("Use absolute model paths")


def plan(corpus, voices, seed):
    validate_corpus(corpus)
    tasks = [(v, item, take) for v in voices for item in corpus["items"]
             for take in range(1, (corpus["repeat_count"] if item["id"] in corpus["repeat_ids"] else 1) + 1)]
    random.Random(seed).shuffle(tasks)
    return tasks


def wav_info(path):
    with wave.open(str(path), "rb") as f:
        frames, rate, width, channels = f.getnframes(), f.getframerate(), f.getsampwidth(), f.getnchannels()
        compression = f.getcomptype()
        if frames <= 0 or rate <= 0 or width <= 0 or channels <= 0:
            raise ValueError("Empty WAV")
        if len(f.readframes(frames)) != frames * width * channels:
            raise ValueError("Truncated WAV")
        return {"duration_ms": frames * 1000 / rate, "sample_rate_hz": rate, "channels": channels,
                "sample_width_bits": width * 8,
                "audio_encoding": f"WAV/PCM_{width * 8}LE" if compression == "NONE" else f"WAV/{compression}"}


def safe_run_dir(path):
    path = Path(path).expanduser().resolve()
    if path == ROOT or ROOT in path.parents:
        raise ValueError("Run must be outside repository")
    return path


def code_revision():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5,
                                       stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def provenance(voice):
    files = []
    error = None
    for i, path in enumerate(voice["model_files"]):
        try:
            files.append({"index": i, "sha256": sha(path)})
        except OSError:
            files.append({"index": i, "sha256": None})
            error = "missing_model"
    if not Path(voice["command"][0]).is_file():
        error = "missing_executable"
    return {"id": voice["id"], "engine": voice["engine"], "engine_version": voice["engine_version"],
            "source_repo": voice.get("source_repo"), "revision": voice["revision"],
            "model_files": files, "parameters": voice.get("parameters", {}),
            "inference_seed": voice.get("inference_seed"), "license_status": voice["license_status"],
            "license_evidence": voice.get("license_evidence"),
            "preflight_error": error}


def synthesize(voice, item, take, out, timeout, preflight_error=None):
    stem = f'{voice["id"]}__{item["id"]}__{take:02d}'
    target = out / "native" / (stem + ".wav")
    input_file = out / "inputs" / (item["id"] + ".txt")
    row = dict.fromkeys(FIELDS)
    row.update(voice=voice["id"], item=item["id"], take=take, target_ms=item["target_ms"], status="failed")
    if preflight_error:
        row["reason"] = preflight_error
        return row
    args = [str(input_file) if x == "{input}" else str(target) if x == "{output}" else x for x in voice["command"]]
    rss_file = out / "logs" / (stem + ".rss")
    if Path("/usr/bin/time").is_file():
        args = ["/usr/bin/time", "-f", "%M", "-o", str(rss_file), "--"] + args
    started = time.monotonic()
    try:
        with (out / "logs" / (stem + ".log")).open("wb") as log:
            with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                  cwd=out, start_new_session=True) as process:
                try:
                    code = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                    raise
                if code:
                    raise subprocess.CalledProcessError(code, args)
        elapsed = time.monotonic() - started
        audio_info = wav_info(target)
        duration = audio_info["duration_ms"]
        row.update(status="ok", audio=str(target.relative_to(out)), **audio_info,
                   overrun_ms=max(0, duration - item["target_ms"]), elapsed_s=elapsed,
                   rtf=elapsed / (duration / 1000), audio_sha256=sha(target))
    except subprocess.TimeoutExpired:
        row["reason"] = "timeout"
    except subprocess.CalledProcessError:
        row["reason"] = "nonzero_exit"
    except (OSError, wave.Error, EOFError, ValueError):
        row["reason"] = "missing_or_invalid_wav_or_io"
    if row["status"] != "ok":
        row["elapsed_s"] = time.monotonic() - started
    if row["status"] == "ok" and rss_file.is_file():
        try:
            rss = int(rss_file.read_text().strip())
            if rss > 0:
                row["peak_rss_mb"] = rss / 1024
        except (OSError, ValueError):
            pass
    return row


def write_results(out, rows):
    write_json(out / "results.json", {"schema_version": 1, "rows": rows})
    with (out / "results.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows):
    lines = ["# Pilot summary", "", "Cold subprocess time includes model load. No subjective quality claims.",
             "First takes only for comparable timing. Failures count all attempts.", "",
             "| Voice | OK / attempts | Failed | First takes over window / OK | Median cold RTF (first) |",
             "|---|---:|---:|---:|---:|"]
    import statistics
    for voice in sorted({r["voice"] for r in rows}):
        rr = [r for r in rows if r["voice"] == voice]
        ok = [r for r in rr if r["status"] == "ok"]
        first = [r for r in ok if r["take"] == 1]
        over = sum(r["overrun_ms"] > 0 for r in first)
        rtf = f'{statistics.median(r["rtf"] for r in first):.3f}' if first else "unknown"
        lines.append(f"| {voice} | {len(ok)}/{len(rr)} | {len(rr)-len(ok)} | {over}/{len(first)} | {rtf} |")
    return "\n".join(lines) + "\n"


def run(config_path, corpus_path, out):
    out = safe_run_dir(out)
    config, corpus = load(config_path), load(corpus_path)
    validate_config(config)
    validate_corpus(corpus)
    out.mkdir(parents=True, exist_ok=False)
    for folder in ("native", "inputs", "logs"):
        (out / folder).mkdir()
    shutil.copyfile(corpus_path, out / "corpus.json")
    shutil.copyfile(config_path, out / "local-config.json")  # local only; excluded from ZIP
    shutil.copyfile(ROOT / "data/candidates.json", out / "candidates.json")
    package_freeze = Path(config_path).expanduser().resolve().parent / "pip-freeze.txt"
    if package_freeze.is_file():
        shutil.copyfile(package_freeze, out / "pip-freeze.txt")
    for item in corpus["items"]:
        (out / "inputs" / (item["id"] + ".txt")).write_text(item["text"], encoding="utf-8")
    voices = {v["id"]: provenance(v) for v in config["voices"]}
    tasks = plan(corpus, config["voices"], config["execution_seed"])
    write_json(out / "manifest.json", {"schema_version": 1, "code_revision": code_revision(),
        "corpus_sha256": sha(corpus_path), "config_sha256": sha(config_path),
        "execution_seed": config["execution_seed"], "timeout_s": config["timeout_s"],
        "hardware": config.get("hardware"), "voices": list(voices.values()),
        "timing": "cold_process_wall", "peak_rss_unit": "MiB (GNU time max RSS, not process-tree sum)",
        "expected_attempts": len(tasks), "complete": False})
    rows = []
    for voice, item, take in tasks:
        rows.append(synthesize(voice, item, take, out, config["timeout_s"], voices[voice["id"]]["preflight_error"]))
        write_results(out, rows)
    manifest = load(out / "manifest.json")
    manifest["complete"] = True
    write_json(out / "manifest.json", manifest)
    (out / "summary.md").write_text(summarize(rows), encoding="utf-8")
    return 0 if all(r["status"] == "ok" for r in rows) else 2


def blind_order(rows, seed):
    ok = [r for r in rows if r["status"] == "ok"]
    def domain_rng(domain):
        material = f"owli-tts-blind-v2\0{domain}\0{seed}".encode("utf-8")
        derived_seed = int.from_bytes(hashlib.sha256(material).digest(), "big")
        return random.Random(derived_seed)

    assignment_rng = domain_rng("row-assignment")
    id_rng = domain_rng("opaque-clip-ids")
    order_rng = domain_rng("presentation-order")
    assignment_rows = list(ok)
    assignment_rng.shuffle(assignment_rows)
    ids, seen_ids = [], set()
    while len(ids) < len(assignment_rows):
        clip = f"clip_{id_rng.getrandbits(48):012x}"
        if clip not in seen_ids:
            ids.append(clip)
            seen_ids.add(clip)
    pairs = list(zip(ids, assignment_rows))
    order_rng.shuffle(pairs)
    # Group comparable texts; randomize clip order within each text.
    return sorted(pairs, key=lambda p: p[1]["item"])


def paired_review_groups(clip_rows, corpus, seed):
    """Build randomized prompt groups for paired stress items without exposing conditions."""
    validate_corpus(corpus)

    def domain_rng(domain):
        material = f"owli-tts-t2-paired-blind-v1\0{domain}\0{seed}".encode("utf-8")
        derived_seed = int.from_bytes(hashlib.sha256(material).digest(), "big")
        return random.Random(derived_seed)

    item_meta = {item["id"]: item for item in corpus["items"]}
    rows_by_pair = {}
    rows_by_item = {}
    for clip, row in clip_rows:
        item = item_meta[row["item"]]
        if "pair_id" in item:
            rows_by_pair.setdefault((row["voice"], item["pair_id"], row["take"]), []).append((clip, row, item))
        else:
            rows_by_item.setdefault(item["id"], []).append((clip, row, item))

    group_id_rng = domain_rng("group-ids")
    within_group_rng = domain_rng("within-group-order")
    group_order_rng = domain_rng("group-presentation-order")
    seen = set()

    def new_group_id():
        while True:
            value = f"group_{group_id_rng.getrandbits(48):012x}"
            if value not in seen:
                seen.add(value)
                return value

    groups = []
    clip_groups = {}
    for (voice, pair_id, take), entries in sorted(rows_by_pair.items()):
        entries = list(entries)
        within_group_rng.shuffle(entries)
        group_id = new_group_id()
        prompt = entries[0][2]["canonical_prompt"]
        group = {"group": group_id, "prompt": prompt,
                 "entries": [(clip, row["item"]) for clip, row, _ in entries]}
        groups.append(group)
        for clip, row, item in entries:
            clip_groups[clip] = {"group": group_id, "pair_id": pair_id,
                                 "variant": item["category"], "voice": voice, "take": take}

    for item_id, entries in sorted(rows_by_item.items()):
        entries = list(entries)
        within_group_rng.shuffle(entries)
        group_id = new_group_id()
        prompt = entries[0][2].get("canonical_prompt", entries[0][2]["text"])
        groups.append({"group": group_id, "prompt": prompt,
                       "entries": [(clip, row["item"]) for clip, row, _ in entries]})
        for clip, row, _ in entries:
            clip_groups[clip] = {"group": group_id, "pair_id": None,
                                 "variant": None, "voice": row["voice"], "take": row["take"]}

    group_order_rng.shuffle(groups)
    if set(clip_groups) != {clip for clip, _ in clip_rows}:
        raise ValueError("Every successful clip must appear in exactly one review group")
    return groups, clip_groups


def loudness(path):
    result = subprocess.run(["ffmpeg", "-nostdin", "-v", "info", "-i", str(path),
        "-af", "aformat=channel_layouts=mono,loudnorm=I=-23:TP=-1:LRA=7:print_format=json",
        "-f", "null", "-"], text=True, capture_output=True, check=True, timeout=60)
    match = re.findall(r'\{\s*"input_i".*?\}', result.stderr, re.S)
    if not match:
        raise ValueError("Missing loudness measurement")
    data = json.loads(match[-1])
    def finite(key):
        value = float(data[key])
        return value if math.isfinite(value) else None
    return {key: finite(key) for key in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")}


def listening_copy(source, target):
    # Prefer constant gain when feasible, with peak headroom. No compression,
    # stretching or denoising; short/silent clips can be unmeasurable.
    before = loudness(source)
    if before["input_i"] is None or before["input_tp"] is None:
        gain = 0.0
        status = "unmeasurable"
    else:
        gain = min(-23 - before["input_i"], -1.5 - before["input_tp"])
        status = "peak_limited" if gain < -23 - before["input_i"] else "gain_adjusted"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(source),
                    "-af", f"aformat=channel_layouts=mono,volume={gain:.6f}dB", "-ar", "24000", "-ac", "1",
                    "-c:a", "pcm_s16le", "-map_metadata", "-1", str(target)],
                   check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wav_info(target)
    after = loudness(target)
    return {"status": status, "gain_db": gain, "before_lufs": before["input_i"],
            "after_lufs": after["input_i"], "after_dbtp": after["input_tp"]}


def html_page(entries):
    cards = []
    labels = {"naturalness":"Natürlichkeit", "intelligibility":"Verständlichkeit", "pronunciation":"Aussprache",
              "ad_style":"Neutraler AD-Stil", "consistency":"Stimmkonsistenz"}
    for clip, item, prompt in entries:
        fields = []
        for key in RATINGS:
            options = '<option value="">Nicht bewertet</option>' + "".join(f'<option>{i}</option>' for i in range(1,6))
            fields.append(f'<label>{labels[key]} <select data-key="{key}">{options}</select></label>')
        cards.append(f'<fieldset data-clip="{clip}" data-item="{html.escape(item)}"><legend>{clip}</legend>'
                     f'<p class="prompt">{html.escape(prompt)}</p>'
                     f'<audio controls preload="none" src="audio/{clip}.wav"></audio>'
                     + "".join(fields) + '<label>Notizen <textarea data-key="notes"></textarea></label>'
                     '<label>Bevorzugt für diesen Text <input type="checkbox" data-key="preferred"></label></fieldset>')
    return """<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Owli TTS – Blindhörtest</title>
<style>body{font:1rem system-ui;max-width:48rem;margin:auto;padding:1rem}fieldset{margin:1rem 0;padding:1rem}label{display:block;margin:.7rem 0}audio{width:100%}button{padding:.8rem}textarea{display:block;width:95%}</style>
<h1>Owli TTS – Blindhörtest</h1><p>Höre die Clips desselben Textes nacheinander. 1 = sehr schlecht, 3 = ausreichend, 5 = ausgezeichnet. Stimmkonsistenz nur bewerten, wenn beurteilbar. Keine Identitätsvermutungen erforderlich. Bevorzugte Probe je Text optional markieren. Bewertungen sind nicht vorausgefüllt. Vor Schließen CSV exportieren.</p>
<label>Testpersonen-Code (frei wählbar, kein Klarname) <input id="person"></label>""" + "".join(cards) + r"""
<button id="save">Bewertungen als CSV exportieren</button>
<script>
document.getElementById('save').onclick = () => {
 const keys=['naturalness','intelligibility','pronunciation','ad_style','consistency','notes','preferred'];
 const rows=[['listener','item','clip',...keys]];
 for(const f of document.querySelectorAll('fieldset')) {
   rows.push([document.getElementById('person').value,f.dataset.item,f.dataset.clip,...keys.map(k=>{
    const e=f.querySelector('[data-key="'+k+'"]'); return e.type==='checkbox'?(e.checked?'yes':''):e.value;
   })]);
 }
 const esc=v=>{v=String(v); if(/^[\s]*[=+\-@]/.test(v))v="'"+v; return '"'+v.replace(/"/g,'""')+'"';};
 const url=URL.createObjectURL(new Blob([rows.map(r=>r.map(esc).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
 const a=document.createElement('a');a.href=url;a.download='ratings.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
</script></html>"""


def paired_html_page(groups):
    labels = {"naturalness": "Natürlichkeit", "intelligibility": "Verständlichkeit",
              "pronunciation": "Aussprache", "ad_style": "Neutraler AD-Stil",
              "consistency": "Stimmkonsistenz"}
    sections = []
    for group in groups:
        group_id = validate_id(group["group"])
        cards = []
        for clip, _item in group["entries"]:
            clip = validate_id(clip)
            fields = []
            for key in RATINGS:
                options = '<option value="">Nicht bewertet</option>' + "".join(
                    f'<option value="{i}">{i}</option>' for i in range(1, 6))
                fields.append(f'<label>{labels[key]} <select data-key="{key}">{options}</select></label>')
            cards.append(
                f'<fieldset data-clip="{clip}"><legend>{clip}</legend>'
                f'<audio controls preload="none" src="audio/{clip}.wav"></audio>'
                + "".join(fields)
                + '<label>Notizen <textarea data-key="notes"></textarea></label>'
                + f'<label>Bevorzugt innerhalb der Gruppe '
                  f'<input type="radio" name="preferred-{group_id}" value="{clip}" data-key="preferred"></label>'
                + '</fieldset>')
        sections.append(
            f'<section class="review-group" data-group="{group_id}">'
            f'<p class="prompt">{html.escape(group["prompt"])}</p>'
            + "".join(cards) + '</section>')
    return """<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Owli TTS – Blindhörtest</title>
<style>body{font:1rem system-ui;max-width:48rem;margin:auto;padding:1rem}.review-group{margin:1rem 0;padding:1rem;border:1px solid #888}fieldset{margin:1rem 0;padding:1rem}label{display:block;margin:.7rem 0}audio{width:100%}button{padding:.8rem}textarea{display:block;width:95%}</style>
<h1>Owli TTS – Blindhörtest</h1><p>Vergleiche die Proben innerhalb jeder Gruppe. Der Bezugstext ist für alle Proben einer Gruppe gleich. 1 = sehr schlecht, 3 = ausreichend, 5 = ausgezeichnet. Stimmkonsistenz nur bewerten, wenn beurteilbar. Bevorzugte Probe optional markieren. Bewertungen sind nicht vorausgefüllt. Vor Schließen CSV exportieren.</p>
<label>Testpersonen-Code (frei wählbar, kein Klarname) <input id="person"></label>""" + "".join(sections) + r"""
<button id="save">Bewertungen als CSV exportieren</button>
<script>
document.getElementById('save').onclick = () => {
 const keys=['naturalness','intelligibility','pronunciation','ad_style','consistency','notes','preferred'];
 const rows=[['listener','group','clip',...keys]];
 for(const g of document.querySelectorAll('.review-group')) {
   const group=g.dataset.group;
   const selected=g.querySelector('input[type="radio"][data-key="preferred"]:checked');
   for(const f of g.querySelectorAll('fieldset')) {
     rows.push([document.getElementById('person').value,group,f.dataset.clip,...keys.map(k=>{
       if(k==='preferred') return selected && selected.value===f.dataset.clip?'yes':'';
       const e=f.querySelector('[data-key="'+k+'"]'); return e.value===undefined?e.value:e.value;
     })]);
   }
 }
 const esc=v=>{v=String(v); if(/^[\s]*[=+\-@]/.test(v))v="'"+v; return '"'+v.replace(/"/g,'""')+'"';};
 const url=URL.createObjectURL(new Blob([rows.map(r=>r.map(esc).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
 const a=document.createElement('a');a.href=url;a.download='ratings.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
</script></html>"""


def blind(out, seed):
    out = safe_run_dir(out)
    manifest = load(out / "manifest.json")
    if not manifest["complete"]:
        raise ValueError("Run incomplete")
    rows = load(out / "results.json")["rows"]
    corpus = load(out / "corpus.json")
    prompts = {item["id"]: item.get("canonical_prompt", item["text"]) for item in corpus["items"]}
    paired = any("pair_id" in item for item in corpus["items"])
    order = blind_order(rows, seed)
    if not order:
        raise ValueError("No successful audio")
    folder = out / f"blind-{seed}"
    folder.mkdir(exist_ok=False)
    (folder / "audio").mkdir()
    blind_algorithm = "domain-separated-opaque-paired-v1" if paired else "domain-separated-opaque-ids-v2"
    manifest["blind_generation"] = {
        "algorithm": blind_algorithm,
        "code_revision": code_revision(),
        "seed": seed,
    }
    write_json(out / "manifest.json", manifest)
    mapping, entries, measurements = [], [], []
    for clip, row in order:
        source = out / "native" / f'{validate_id(row["voice"])}__{validate_id(row["item"])}__{row["take"]:02d}.wav'
        if sha(source) != row["audio_sha256"]:
            raise ValueError("Audio integrity mismatch")
        measured = listening_copy(source, folder / "audio" / (clip + ".wav"))
        measurements.append({"clip": clip, **measured})
        mapping.append({"clip": clip, "voice": row["voice"], "item": row["item"], "take": row["take"]})
        entries.append((clip, row["item"], prompts[row["item"]]))
    if paired:
        groups, clip_groups = paired_review_groups(order, corpus, seed)
        mapping_by_clip = {entry["clip"]: entry for entry in mapping}
        for clip, details in clip_groups.items():
            mapping_by_clip[clip].update({"group": details["group"], "pair_id": details["pair_id"],
                                          "condition": details["variant"]})
        page = paired_html_page(groups)
    else:
        page = html_page(entries)
    (folder / "index.html").write_text(page, encoding="utf-8")
    write_json(out / f"blind-key-{seed}.json", {
        "schema_version": 1, "seed": seed,
        "algorithm": blind_algorithm, "mapping": mapping,
    })
    write_json(out / f"blind-loudness-{seed}.json", {"schema_version": 1, "clips": measurements})
    print(folder / "index.html")


def bundle(out):
    out = safe_run_dir(out)
    if not load(out / "manifest.json")["complete"]:
        raise ValueError("Run incomplete")
    fixed = ["manifest.json", "results.json", "results.csv", "summary.md", "corpus.json", "candidates.json"]
    if (out / "pip-freeze.txt").is_file():
        fixed.append("pip-freeze.txt")
    if (out / "model-provenance.json").is_file():
        fixed.append("model-provenance.json")
    files = [out / name for name in fixed]
    for row in load(out / "results.json")["rows"]:
        if row["status"] == "ok":
            file = out / "native" / f'{validate_id(row["voice"])}__{validate_id(row["item"])}__{row["take"]:02d}.wav'
            if sha(file) != row["audio_sha256"]:
                raise ValueError("Audio integrity mismatch")
            files.append(file)
            trace = file.with_suffix(".trace.json")
            if trace.is_file():
                files.append(trace)
    for key in sorted(out.glob("blind-key-*.json")):
        files.append(key)
        data = load(key)
        folder = out / f'blind-{int(data["seed"])}'
        files.append(folder / "index.html")
        files.append(out / f'blind-loudness-{int(data["seed"])}.json')
        for entry in data["mapping"]:
            files.append(folder / "audio" / (validate_id(entry["clip"]) + ".wav"))
    for f in files:
        if not f.is_file() or f.is_symlink() or out not in f.resolve().parents:
            raise ValueError("Missing or unsafe bundle member")
    dest = out / "review.zip"
    with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(out))
    with zipfile.ZipFile(dest) as z:
        if z.testzip() is not None:
            raise ValueError("ZIP integrity failure")
    print(dest)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("run")
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--corpus", type=Path, default=ROOT / "data/corpus.json")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("blind")
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--seed", type=int, default=42)
    p = sub.add_parser("bundle")
    p.add_argument("--run", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "run":
            return run(args.config, args.corpus, args.out)
        if args.action == "blind":
            blind(args.run, args.seed)
        else:
            bundle(args.run)
        return 0
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        print(f"Error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
