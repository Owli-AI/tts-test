# T2 lokale Einrichtung

T2 führt sechs Stimmen lokal auf CPU aus: Piper Thorsten CC0 und Kerstin Medium als Referenzen, Kokoro Thorsten, Kokoro Victoria, Pocket TTS `german` und die getrennt ausgewertete Pocket-Variante `german_24l`. Die zwei Piper-Modelle stammen aus dem bereits geprüften T1-Arbeitsbereich. T2-Modellgewichte und Audiodateien liegen ausschließlich in einem externen Review-Verzeichnis.

## Isolierte Umgebungen

Voraussetzungen sind Python 3.12, Git, FFmpeg und die vorhandene T1-Piper-Umgebung. Kein Paket wird systemweit installiert. Die Python-Abhängigkeiten werden in zwei neuen venvs installiert:

```bash
python3.12 -m venv ~/tts-test-t2-kokoro-venv
~/tts-test-t2-kokoro-venv/bin/pip install -r requirements/t2-kokoro.txt

python3.12 -m venv ~/tts-test-t2-pocket-venv
~/tts-test-t2-pocket-venv/bin/pip install -r requirements/t2-pocket.txt
```

Beide Requirements pinnen PyTorch `2.9.1+cpu` und NumPy `2.5.5`; Kokoro und Misaki sind auf Git-Commits fixiert, Pocket TTS auf `4.0.1`. Die komplette Auflösung wird pro lokalem Lauf in `pip-freeze.txt` festgehalten. Kokoro nutzt `phonemizer-fork` (GPL-3.0-or-later) und das `espeakng-loader`-Rad in seiner venv; letzteres bringt eSpeak-NG-Bibliothek und -Daten isoliert mit, ohne Systeminstallation. Diese Softwarelizenzen bleiben getrennt von Modell-, Datensatz-, Sprecher- und Ausgaberechten.

## Modellartefakte

Der Downloader verlangt externe Speicherung und prüft für jedes Modell, Voicepack, Tokenizer und jede Konfiguration sowohl exakte Größe als auch SHA-256. Er verwendet keine HF-Anmeldung und greift nicht auf das gated Pocket-Modell zu:

```bash
python3 tools/t2_prepare.py --out ~/tts-test-t2-models
```

Die Quellen und Revisionen stehen in `data/candidates.json` und im erzeugten `provenance.json`. Kokoro Thorsten verwendet `model_ep5.pth` und `voices/thorsten_ep5.pt`; im gepinnten Repository ist `model.pth` tatsächlich identisch zu `model_ep10.pth`, daher ist dieser explizite Paarbezug wichtig. Kokoro-Checkpoints und Voicepacks werden mit `torch.load(..., weights_only=True)` geladen. Pocket verwendet lokale SafeTensors aus `kyutai/pocket-tts-without-voice-cloning`; beide Modellpfade und der Tokenizer werden in lokalen YAML-Kopien überschrieben, damit kein Remote- oder gated Fallback möglich ist.

`tools/t2_config.py` baut die externe Ausführungskonfiguration, verifiziert zusätzlich beide Piper-Referenzmodelle gegen ihre festgehaltenen SHA-256-Werte und übernimmt die Lizenznotizen aus dem Kandidatenregister:

```bash
python3 tools/t2_config.py \
  --artifacts ~/tts-test-t2-models \
  --piper-models /path/to/verified-t1-piper-models \
  --piper-python /path/to/t1-piper-venv/bin/python \
  --kokoro-python ~/tts-test-t2-kokoro-venv/bin/python \
  --pocket-python ~/tts-test-t2-pocket-venv/bin/python \
  --hardware 'CPU, Kerne/Threads, RAM; CPU-only' \
  --out ~/tts-test-t2-review/config/t2.json
```

Der Befehl erzeugt `config/t2.json` und kopiert die Modellprovenienz daneben. Die Run-Konfiguration enthält absolute lokale Modellpfade und wird daher nicht eingecheckt oder in die Review-ZIPs übernommen. Vor dem Lauf werden die drei Umgebungen eingefroren und in einer gemeinsamen Datei dokumentiert.

## Läufe

Der Core-Lauf bleibt auf `data/corpus.json` mit 16 Texten und den vorab festgelegten Wiederholungen. Der Aussprache-Stresstest ist ein separater Lauf auf `data/pronunciation_t2.json`:

```bash
python3 -m ttslab run --config ~/tts-test-t2-review/config/t2.json \
  --corpus data/corpus.json --out ~/tts-test-t2-review/runs/core
python3 -m ttslab blind --run ~/tts-test-t2-review/runs/core --seed 42
python3 -m ttslab bundle --run ~/tts-test-t2-review/runs/core

python3 -m ttslab run --config ~/tts-test-t2-review/config/t2.json \
  --corpus data/pronunciation_t2.json --out ~/tts-test-t2-review/runs/pronunciation
python3 -m ttslab blind --run ~/tts-test-t2-review/runs/pronunciation --seed 42
python3 -m ttslab bundle --run ~/tts-test-t2-review/runs/pronunciation
```

Core- und Stresstest-Ergebnisse bleiben getrennt. Die Paarbedingungen erscheinen nicht im Hörtest-HTML, sondern nur im separaten, lokalen Blind-Key. Der Hörtest zeigt pro Paar denselben kanonischen Bezugstext und mischt innerhalb jedes Paares raw/normalized zufällig. Bewertungen werden nicht vorausgefüllt. Die Review-ZIPs enthalten die Zuordnung für die spätere Analyse; Hörende erhalten nur den jeweiligen `blind-42/`-Ordner.

## Rechte und Verteilung

Die T2-Stimmen werden lokal verglichen, aber alle vier neu zu prüfenden Sprecherketten bleiben im Lizenzregister `unclear`: Apache-2.0- oder CC-BY-Modelllabels klären Sprecherzustimmung und Ausgaberechte nicht. Auch für die beiden Piper-Referenzen wird keine Audiodistribution freigegeben. Keine Audiodatei oder Modellgewichte werden in Git oder CI hochgeladen. Die gehostete CI führt synthetische Unit- und UI-Infrastrukturtests aus; sie lädt keine T2-Gewichte und erzeugt keine T2-Audios.
