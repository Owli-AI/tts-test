# T0 hosted integration evidence — 2026-12-12

Not a local-host quality experiment. No audio was uploaded or listened to. This report is based on actual GitHub Actions job logs, not expected outcomes.

## Synthetic CI

[Run 48981449693](https://github.com/Owli-AI/tts-test/actions/runs/48981449693), commit 322de17a1099cef1b1ed61f6ade131c186639a32: Ubuntu 24.04, Python 3.12.3, FFmpeg 6.1.1-3ubuntu5. 11 tests executed, 11 passed, none skipped; duration 1.317 s. Includes synthetic tone pipeline, WAV duration, RTF, missing model, failure, timeout, invalid WAV, license evidence validation, blind order, normalization, HTML generation and ZIP integrity. Browser playback and ratings export have not been tested manually.

## Public model integration

[Run 48981681689](https://github.com/Owli-AI/tts-test/actions/runs/48981681689), commit 75fd19c79926b8245b908b5fad6afcaf78156ac1: successful isolated installation, downloads and CPU synthesis. Piper 1.9.0, huggingface-hub 0.36.0, ONNX Runtime 1.32.0, NumPy 2.5.5 as reported by pip installation. Full local dependency freeze still required.

Model revisions resolved during successful run:
- rhasspy/piper-voices: `5e5cbfd83ff2692b1220d72e3effc4a4a62c6dd7`
- Thorsten-Voice/Piper-Thorsten-CC0: `9beb8542b91ec176ad58adbf9f6085f96b6caa17`

Input: data/smoke.json, one original text, 4000 ms synthetic window. Cold-process RTF includes startup/model loading, one take only.

| Candidate | OK / attempts | Window overrun | Cold RTF |
|---|---:|---:|---:|
| Piper Thorsten Medium | 1/1 | no | 0.277 |
| Piper Thorsten CC0 | 1/1 | no | 0.352 |
| Piper Kerstin Medium | 1/1 | no | 0.277 |

These values are smoke evidence only; no speed ranking from one trial. CI hardware is not the local AD server. No actual historical AD baseline (must be identified locally), no naturalness or intelligibility rating, no full corpus run and no output-rights clearance. CI did not publish WAVs, weights or private data. Exact model file hashes are measured by the tool in local runs; CI summary did not expose them. No self-hosted runner used.

## Next
Review pinned model cards and candidate rights, add actual baseline, run the full 16-text/24-attempt-per-voice corpus on approved local Ubuntu host, generate verified blind package, human review and independent PR review. Further candidates in later phases.
