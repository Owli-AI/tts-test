# T1 local Piper pilot — 2026-12-12

## Scope and baseline

The Owli Audio Description M1 inventory names its installed fallback as
`de_DE-thorsten-high`. I used that exact existing ONNX and sidecar read-only as
`piper_baseline`; I did not use the different `Piper-Scratch` voice configured
by another Owli application. The local baseline files have SHA-256
`9df1c43c61149ef9b39e618e2b861fbe41e1fcea9390b2dac62e8761573ea4f1` (ONNX)
and `6de734444e4c3f9e33b7ebe2746dbc19b71e85f613e79c65acf623200b99a76a`
(sidecar). A focused review also matched the ONNX hash against the Spring and
Tears of Steel V2 manifests in the Owli AD repository ([Spring V2](https://github.com/Owli-AI/owli-audio-description/blob/main/docs/experiments/M2_4_SPRING_V2_MANIFEST.json), [Tears of Steel V2](https://github.com/Owli-AI/owli-audio-description/blob/main/docs/experiments/M2_5_TEARS_V2_MANIFEST.json)).
Its original upstream commit could not be recovered. The M1
inventory reports Piper 1.8.0 for the existing runtime; for controlled model
comparison all four voices were run with the isolated Piper 1.9.0 engine. The
baseline therefore represents the installed AD-project reference voice, not an
exact replay of its earlier engine version or a production service.

The three public models use the same pinned revisions as the successful hosted
smoke. Their downloaded model and sidecar hashes are recorded in the run
manifest:

| Voice | Revision | ONNX SHA-256 | Sidecar SHA-256 |
|---|---|---|---|
| Thorsten Medium | `rhasspy/piper-voices@5e5cbfd83ff2692b1220d72e3effc4a4a62c6dd7` | `fd270eb3d1ebf91d763f8a0f949b1b1bebdfefaea18c3aaf8577dd34536e064f` | `e5bb7410dcbbcc0be6f4544f6bc66612b315ab5cb3099ec44bb46d860bc7cca9` |
| Thorsten CC0 | `Thorsten-Voice/Piper-Thorsten-CC0@9beb8542b91ec176ad58adbf9f6085f96b6caa17` | `3fb6d89734bba7b995e3989557221a1aae8ccd237bf64ed67f5256f79300fb62f` | `d5909431612ff35daa899ed89c26fffa0de037a64559a9e4aecd80c7fddb9c41` |
| Kerstin Medium | `rhasspy/piper-voices@5e5cbfd83ff2692b1220d72e3effc4a4a62c6dd7` | `c56d70475fb99248a20e60dafbcd107475e60d7e01deec18ba65201d288d015d` | `cf620f4fa16400f7e49d16b08fda3979d50f12d245870c0657e3b2e7ebf05081` |

## License review

The engine and model rights are separate. Piper's runtime is GPL-3.0-or-later;
that does not itself license voice weights. The corpus contains 16 original
German test descriptions and no film, third-party media, or external speech
dataset.

| Voice | Dataset/provenance evidence | Local status |
|---|---|---|
| Thorsten High baseline | The voice card marks Thorsten recordings CC0, but says the High model was fine-tuned from Lessac High. The Lessac source is limited to research/exploration use. | Restricted to this internal research comparison. Keep output local. Upstream model commit remains unknown. |
| Thorsten Medium | Thorsten target recordings and the RDH base are documented as CC0. Piper's licensing guide does not itself grant model-weight or generated-output rights. | Dataset chain documented; weight/output publication rights remain unresolved. |
| Thorsten CC0 | The author releases the model and documented Thorsten-Voice training chain under CC0 and permits use for any purpose. Generated output is not separately licensed in the card. | Most permissive candidate; output publication still pending project review. |
| Kerstin Medium | Kerstin target recordings are CC0; the model is fine-tuned from Hi-Fi TTS reader 92 under CC BY 4.0. Credit the target dataset and Hi-Fi TTS base if distribution is later authorized. | Attribution obligation recorded; weight/output publication rights remain unresolved. |

Source links, checked date, attribution and per-voice status are in
[`data/candidates.json`](../../data/candidates.json) and the run manifest.
No model weights or audio were added to Git. No project-code license was
selected.

## Execution and measurements

- Code commit: `145e979df4016d73db9e447e204186eb1a340b47`.
- Host class: Ubuntu 24.04 x86_64, AMD Ryzen 5 5600G, CPU inference; GPU unused.
- Runtime: Python 3.12.3, Piper 1.9.0, huggingface-hub 0.36.0, ONNX Runtime
  1.32.0, NumPy 2.5.5. The full isolated `pip freeze` is in the local review
  ZIP.
- The three model/config pairs occupied 189,986,836 bytes. The existing
  baseline was referenced read-only and not copied or reinstalled.
- Four-voice smoke: 4/4 successful syntheses of the original smoke sentence.
- Frozen full corpus: 16 texts, three takes for each of four repeated IDs,
  24 attempts per voice, 96 total. Result: 96/96 successful, zero failed rows.
- Cold-process timing includes startup and model loading. Overruns are shown
  for all takes and first takes separately; median RTF uses first takes only:

| Voice | Successful | Overruns, all takes | Overruns, first takes | Median cold RTF (first take) |
|---|---:|---:|---:|---:|
| Thorsten High baseline | 24/24 | 3/24 | 1/16 | 0.383 |
| Thorsten CC0 | 24/24 | 3/24 | 1/16 | 0.239 |
| Kerstin Medium | 24/24 | 6/24 | 2/16 | 0.163 |
| Thorsten Medium | 24/24 | 4/24 | 1/16 | 0.190 |

These are timing and target-window measurements, not voice-quality rankings.
Only ad01, ad06, ad09, and ad15 have repeated takes, so the 24-take counts
weight those four texts three times. They are descriptive; first-take counts
show the one-per-text view. Every voice's first-take overruns include ad06
(numbers); Kerstin also overruns ad15 (time/date).

Median GNU `time` maximum RSS across 24 takes, recomputed from `results.csv`,
was 240.7 MiB (baseline), 198.7 MiB (Thorsten CC0), 193.0 MiB (Kerstin
Medium), and 191.0 MiB (Thorsten Medium). These are per-process maxima, not
process-tree RSS; peak VRAM was not measured. An exploratory spectral-centroid calculation over the 16 first
native takes (Welch estimate, Hann window, 1024-sample segments, 50% overlap;
per-clip centroid `sum(f × power) / sum(power)`, then median) gave 301 Hz
(baseline), 664 Hz (Thorsten CC0), 808 Hz (Kerstin), and 288 Hz (Thorsten
Medium). This signal descriptor is not a psychoacoustic quality metric; it is
included only as a check related to the reported brightness impression.

No numerical listening ratings/MOS, complete listening study, ASR scoring, or
population-level conclusion is included.

## Human listening note

On 2026-12-12 the project lead [reported](https://github.com/Owli-AI/tts-test/pull/2#issuecomment-7655649467)
a qualitative listening impression (n=1, no numerical MOS, incomplete clip
coverage). Differences among Piper
voices seemed small. Thorsten CC0 sounded brighter than baseline/Medium; the
suggestion that it resembled a higher sample rate is unverified, and every
listening copy is 24 kHz. All voices showed weaknesses with times, dates, and
foreign names such as François. Prosody varied but remained acceptable to the
listener. Kerstin was described as a pleasant, usable female alternative.
Compared with modern high-end TTS, the Piper voices were judged lower in
quality but pleasant and broadly usable, with foreign-word pronunciation
limits.

The project lead's interpretation was that no quality leap within Piper has
been shown; Thorsten CC0 is the preferred male candidate for its clearer
documented rights basis and timing, Kerstin remains the female candidate, and
the baseline is a reference only. This is not a professional AD-quality
approval and says nothing about Qwen.

The [review-bundle audit](https://github.com/Owli-AI/tts-test/pull/2#issuecomment-7655942988)
found a blind-ID defect in the original review bundle: same-seed PRNG streams
caused ordinal clip-ID ranges to correspond to voice groups. This note
therefore remains an exploratory, non-blinded impression; no claim is made
that the listener identified the mapping. The replacement bundle below reuses
the same native takes with corrected independent ID assignment. The original
note was not rescored or rewritten.

## Listening interface and review ZIP

The replacement blind page shows the original prompt text, non-ordinal opaque
clip IDs, neutral labels, native browser audio controls, five unrated scales,
notes, and optional preference. It does not show voice IDs. Chromium loaded
the local page and started muted automation playback of the first WAV (media
readyState 4; `playing` event observed; 1.196 s). The export handler produced
96 data rows; a test rating, preference, and a formula-like note survived
correctly, with spreadsheet formula escaping applied. QA values were entered only in a separate test copy;
the replacement page remains unrated. Blind-ID assignment and presentation
order now use separate domain-derived PRNG streams; the manifest records the
algorithm and code revision (`9bd94293c5e71cb1057f0c00ec0e9b94179787e3`).
This checks browser decoding, playback and export paths; it is not a human
listening acceptance.

The bundle contains 96 native WAVs, 96 separate 24 kHz listening copies,
ratings HTML/CSV inputs, the hidden mapping key outside the blind folder,
results, corpus, manifest, candidate/license register, and package freeze.
`zipfile.testzip()` passed. The replacement local archive's SHA-256 is
`f675c213fadf353806bc1793e0bd093b3b0f1d054cdd5dbbb96aff374b8ff9e6`.
The bundle remains local and includes the restricted baseline audio for
internal evaluation only.

## Optional Qwen3-TTS smoke

The existing Qwen CPU binary and pinned Q8/Q8 files were used read-only through
the existing guarded launcher. One German smoke sentence, seed 42, fixed
VoiceDesign instruction, and `max-new=256` completed on CPU: 6.163 s process
wall time including model load, 2.8 s audio, end-to-end RTF 2.2011; engine RTF
1.3745. No build, download, package install, service change, or repeat occurred.
The upstream safetensors model reference is
[`Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign),
whose model page declares Apache-2.0. This run did not load that repository's
safetensors. The actual converted GGUF artifact source was
[`Serveurperso/Qwen3-TTS-GGUF@b7ee2e8c7459c3bea99da23e3d178125a7d1713c`](https://huggingface.co/Serveurperso/Qwen3-TTS-GGUF/tree/b7ee2e8c7459c3bea99da23e3d178125a7d1713c),
whose pinned model card also declares Apache-2.0. These are Q8_0 VoiceDesign
Talker and 12 Hz tokenizer/codec artifacts. The M1 inventory did not establish
the exact source-model commit used to produce this conversion, so the two
repositories and revisions are recorded separately. Their SHA-256 values were
`575610ab1ddcca4dca6bd9a64bcd859d93bbad8764f9cab24e1dbc0c51f62276` and
`1883beeed99348fc35e23dd225e9082f93f6f8c109330a33d935baa8acdbfd94`. The
existing qwentts.cpp and GGML commits were
`5916bf7c79dbb4e66fc059cdc507a79a23a28bb4` and
`cc5df49a6b878db2b68b9a7b45976e279594627d`. This separate exploratory sample
is not part of the four-voice T1 comparison or its blind ZIP; it received no
human quality rating, and no generated-audio rights conclusion is made.
