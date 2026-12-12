# Piper preparation / hosted smoke

Sources checked on 2026-12-12:
- [Piper 1.9.0](https://pypi.org/project/piper-tts/1.9.0/) and [CLI](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md). Version 1.9 uses the piper_tts module. The official updated Thorsten card requires at least Piper 1.5.
- [Official commercial-use documentation](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md), [licensing caveats](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md). The new Thorsten Medium has a CC0 RDH base. Kerstin Medium is listed with CC0 target recordings and a CC BY 4.0 Hi-Fi TTS base; attribution required. The old Thorsten High is still listed as Lessac-derived; verify actual baseline and do not publish its output on this evidence alone. The engine is GPL-3.0-or-later; individual model/output rights must be separately assessed, not inferred from engine or repository tags.
- [Independent Thorsten CC0](https://huggingface.co/Thorsten-Voice/Piper-Thorsten-CC0): author explicitly releases model under CC0, describes CC0-only recording/training chain and permits commercial use without attribution. The model card documents an informal single-listener comparison, not independent evidence. The official Thorsten Medium and CC0 are distinct models.
- [Official Thorsten card](https://huggingface.co/rhasspy/piper-voices/blob/main/de/de_DE/thorsten/medium/MODEL_CARD), [official index](https://huggingface.co/rhasspy/piper-voices/blob/main/voices.json) (Kerstin paths listed). The actual pinned Thorsten and Kerstin cards are linked in [the candidate register](../data/candidates.json).
- The Owli Audio Description M1 inventory identifies its installed fallback as `de_DE-thorsten-high`, but did not record its upstream commit. The local copy is hashed into each run manifest and treated as an internal-only baseline: the High card is Lessac-derived, and Piper's licensing guide says that branch does not have commercial-use clearance. Do not substitute the unrelated `Piper-Scratch` model used by another Owli application.
- Piper's license pages distinguish engine code, voice model weights, training data and output rights. Piper's GPL-3.0-or-later applies to the engine; it does not itself grant rights in model weights. A permissive dataset chain is not treated as an independent model/output license. `piper_cc0` has the clearest grant: its author releases the model and training chain as CC0 and allows use without attribution. `piper_kerstin` includes the CC BY 4.0 Hi-Fi TTS reader-92 base and requires attribution. Generated audio remains local until the project lead approves publication.

## Setup on Ubuntu 24.04

In the repo root, after reviewing source and selecting external paths:

```bash
python3 -m venv "$HOME/tts-test-piper-env"
source "$HOME/tts-test-piper-env/bin/activate"
python -m pip install -r requirements/piper.txt
python tools/piper_prepare.py --out "$HOME/tts-pilot-models" \
  --official-revision 5e5cbfd83ff2692b1220d72e3effc4a4a62c6dd7 \
  --cc0-revision 9beb8542b91ec176ad58adbf9f6085f96b6caa17 \
  --baseline-model "$OWLI_AD_PIPER_MODEL" \
  --baseline-config "$OWLI_AD_PIPER_CONFIG"
python -m ttslab run --config "$HOME/tts-pilot-models/config.local.json" \
  --corpus data/smoke.json --out "$HOME/tts-runs/smoke-01"
```

Preparation uses only the explicitly pinned revisions above, downloads the three public model/config pairs and source cards, records the full package freeze and generates a local config. When the paired baseline arguments are provided, it adds the installed Owli AD Thorsten High model read-only; it does not copy or alter that installation. Its exact upstream commit remains unknown, while its local model and sidecar hashes are recorded in the run manifest. Keep baseline audio local. For a deliberate upstream refresh, change and document the revision flags together; do not silently mix revisions. See [integration evidence](experiments/T0_HOSTED_SMOKE.md). Run directories must be new. No upload. Candidate rights are summarized in the register; do not publish audio until each voice's open weight/output questions and attribution are cleared. Prefer the same Piper version across voices for a controlled model comparison. Record configuration and package freeze.

License conclusions in `config.local.json` are reused only when the resolved model revision exactly matches the revision recorded for that voice in `data/candidates.json`. If a different revision is selected, its status is `unverified`; the prior register text and sources are retained only under `historical_reference` and do not clear rights for the new model.

The hosted smoke uses the three public candidates and one short original text. It is an integration check, not a local-hardware benchmark, hearing test or release clearance. CI never publishes WAVs or weights and must not run on the trusted local self-hosted runner.
