# Piper preparation / hosted smoke

Sources checked on 2026-12-12:
- [Piper 1.9.0](https://pypi.org/project/piper-tts/1.9.0/) and [CLI](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md). Version 1.9 uses the piper_tts module. The official updated Thorsten card requires at least Piper 1.5.
- [Official commercial-use documentation](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md), [licensing caveats](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md). The new Thorsten Medium has a CC0 RDH base. Kerstin Medium is listed with CC0 target recordings and a CC BY 4.0 Hi-Fi TTS base; attribution required. The old Thorsten High is still listed as Lessac-derived; verify actual baseline and do not publish its output on this evidence alone. The engine is GPL-3.0-or-later; individual model/output rights must be separately assessed, not inferred from engine or repository tags.
- [Independent Thorsten CC0](https://huggingface.co/Thorsten-Voice/Piper-Thorsten-CC0): author explicitly releases model under CC0, describes CC0-only recording/training chain and permits commercial use without attribution. The model card documents an informal single-listener comparison, not independent evidence. The official Thorsten Medium and CC0 are distinct models.
- [Official Thorsten card](https://huggingface.co/rhasspy/piper-voices/blob/main/de/de_DE/thorsten/medium/MODEL_CARD), [official index](https://huggingface.co/rhasspy/piper-voices/blob/main/voices.json) (Kerstin paths listed). Kerstin individual card and exact revisions must be verified during download; no publication grant inferred.

## Setup on Ubuntu 24.04

In the repo root, after reviewing source and selecting external paths:

```bash
python3 -m venv "$HOME/tts-test-piper-env"
source "$HOME/tts-test-piper-env/bin/activate"
python -m pip install -r requirements/piper.txt
python tools/piper_prepare.py --out "$HOME/tts-pilot-models" \
  --official-revision 5e5cbfd83ff2692b1220d72e3effc4a4a62c6dd7 \
  --cc0-revision 9beb8542b91ec176ad58adbf9f6085f96b6caa17
python -m ttslab run --config "$HOME/tts-pilot-models/config.local.json" \
  --corpus data/smoke.json --out "$HOME/tts-runs/smoke-01"
```

Preparation resolves the public upstream revision once, downloads only the three model/config pairs and source cards, records package freeze and generates a usable local config. The command above reproduces the model revisions actually resolved by the successful hosted smoke on 2026-12-12. For a deliberate upstream refresh, omit revision flags and record the newly resolved hashes; do not silently mix revisions. See [integration evidence](experiments/T0_HOSTED_SMOKE.md). Run directories must be new. No upload. The three candidates remain license-unverified for publication until exact copies reviewed. The actual AD baseline is deliberately not substituted: add its verified local model/config and executable to the generated config. Prefer same Piper version across voices for a controlled model comparison; optionally test actual deployed baseline separately. Record configuration and package freeze.

The hosted smoke uses the three public candidates and one short original text. It is an integration check, not a local-hardware benchmark, hearing test or release clearance. CI never publishes WAVs or weights and must not run on the trusted local self-hosted runner.
