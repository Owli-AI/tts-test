# Protocol v1 — T0/T1 pilot

## Research questions
H1: newer Piper models may improve naturalness/noise compared to actual AD baseline; H2: female voice can be equally intelligible; H3: engine differences may affect timing and resources. No assumed winner; exploratory within-listener comparison, not a population study.

## Corpus and design
16 original German texts in data/corpus.json, synthetic target windows (not derived from any film). Freeze hash before synthesis. All candidates run same text at native defaults, one cold process per take; ad01, ad06, ad09, ad15 each three takes total. Randomized execution order, seed 42. Record stochastic seed only if actually supported; run-order seed does not imply deterministic inference. No retry selection; record every failure. An optional separately labeled tempo-adjusted run is not part of primary comparison.

## Objective measurements
Raw unmodified PCM WAV, duration from frames/sample rate including silence, elapsed wall time including startup/model load, cold-process RTF = elapsed/duration, overrun ms and share of successful segments exceeding window; failure rate denominator all attempts. GNU time max RSS in MiB if available (not aggregate process-tree memory); peak VRAM/warm timing unknown until measured with validated instrumentation, never zero-fill. Record exact engine version, model revision and hashes, config hash, corpus hash, code revision and hardware description. For comparison report first take separately from repeated subset. ASR WER optional, not substitute for listener intelligibility. Report missing audio and incomplete candidate coverage.

## Listening
Create separate normalized mono 24 kHz PCM16 listening copies, target -23 LUFS integrated using constant gain with -1.5 dBTP input-based headroom; measure achieved loudness and true peak after resampling. Report deviations (short clips can be unmeasurable or peak-limited); no limiting or dynamic compression. No time-stretch or denoising. Blind clip IDs must be opaque and non-ordinal. Use independent domain-separated deterministic streams for row-to-ID assignment, ID generation, and within-text presentation order; never reuse the synthesis-order PRNG stream. Add a four-voice × 24-take regression check using the same nominal seed. Do not expose engine names, raw filenames or mapping. Same prompt across voices; ratings 1–5, 1=very poor, 3=adequate, 5=excellent. Rate naturalness, intelligibility, pronunciation, neutral AD style, and perceived consistency where repeated items allow; optional preference and notes. No automatic score defaults. A/B preference for old/new after primary listening, hidden mapping. Familiar voices may remain recognizable. Do not claim blinding eliminates recognition. Report sample size and missing responses; no inferential population claims from n=1. Use target-group listeners later. First-pass human transcription without visible reference text is a separate task, not the same as rating. Keep target-window measurement objective.

## Decision
License gate separate from quality: clear output rights and required credits documented before publication. Compare Pareto trade-offs rather than arbitrary aggregate score; AD timing, intelligibility and artifacts take precedence over speed for offline film. Report per voice and text, paired differences and failure rates. Film-context round only later, with same AD text/mix and authorized media.

## Evidence
Run manifest + results JSON/CSV + summary + native WAV + separate blind folder and hidden key + license snapshot; verified local ZIP. Blind listeners receive only blind folder. No upload of raw runs. Synthetic mock is infrastructure test, not quality evidence.
