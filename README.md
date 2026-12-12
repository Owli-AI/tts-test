# Owli TTS Test

Lokales Vergleichslabor für deutschsprachige TTS-Stimmen, insbesondere für Audiodeskription (AD).

**Status:** T0/T1 – Pilot. Drei öffentliche Piper-Modelle im GitHub-hosted Smoke-Test erfolgreich synthetisiert; noch kein lokaler AD-Hörvergleich oder Lizenzfreigabe. [Issue #1](https://github.com/Owli-AI/tts-test/issues/1) bleibt bis lokaler Ausführung und Review offen.

## Einstieg
- [AGENTS.md](AGENTS.md): Arbeitsregeln.
- [Versuchsprotokoll](docs/PROTOCOL.md): Forschungsfragen, Korpus, Messung, Hörtest.
- [T0 CI-Testnachweise](docs/experiments/T0_HOSTED_SMOKE.md): echte Integration und synthetische Tests.
- [Piper-Setup und Smoke-Test](docs/PIPER_SETUP.md): isolierte Installation und drei öffentliche Modelle.
- [Lokaler Arbeitsauftrag](docs/LOCAL_HANDOFF.md): Installation und Versuchsablauf.
- [Kandidaten und Lizenzregister](data/candidates.json): Recherchehypothesen, keine Freigaben.
- [Korpus](data/corpus.json): 16 eigene AD-Texte; keine Filmmedien.

## Ausführung

Python >= 3.12, FFmpeg für die Hörkopien. Das Benchmark-Werkzeug benötigt keine Python-Fremdpakete. TTS-Engines in getrennten lokalen Umgebungen installieren; kein Modell oder Audio im Git.

```bash
python3 -m unittest discover -s tests -v
cp config/example.json "$HOME/tts-test-local.json"
# Konfiguration auf lokale Modellpfade und geprüfte Revisionen anpassen.
python3 -m ttslab run --config "$HOME/tts-test-local.json" --out "$HOME/tts-runs/pilot-01"
python3 -m ttslab blind --run "$HOME/tts-runs/pilot-01" --seed 42
python3 -m ttslab bundle --run "$HOME/tts-runs/pilot-01"
```

Der Run-Pfad muss neu sein und außerhalb des Checkouts liegen. Lokale Konfigurationsdateien nicht committen. Das Blindpaket ist separat vom Reviewpaket zu verwenden. Keine automatische Veröffentlichung.

## Roadmap

T0 Protokoll und Labor; T1 Piper-Referenz und neue Stimmen; T2 Kokoro/Pocket TTS; T3 Qwen3-TTS, CosyVoice3 und optional VoxCPM2; T4 Filmkontext; T5 Auswertung. Weitere Engines erst nach Review des Piloten.

Die Projektcode-Lizenz ist noch nicht entschieden. Öffentliche Sichtbarkeit ist keine Lizenzfreigabe.
