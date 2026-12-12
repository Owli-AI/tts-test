# T2 lokale CPU-Ergebnisse

## Ergebnisumfang

Am 12. Dezember 2026 liefen die T2-Modelle lokal auf CPU. Die primäre T1-Versuchsreihe blieb auf `data/corpus.json` unverändert (SHA-256 `01ee25559b60faf445b1a8d6f270e794fe1cae4dbc7ecb21b015537078563ac4`). Der neue Aussprachekorpus ist separat als `data/pronunciation_t2.json` mit SHA-256 `b2c4eaeac8325a546ccef78ea57c755f8d098670aef34180fb15588c47e2ec4f` eingefroren.

| Lauf | Stimmen | Geplant | Erfolgreich | Fehler |
|---|---:|---:|---:|---:|
| Core: T1-Korpus | 6 | 144 (120 erforderlich + 24 explorativ) | 144 | 0 |
| Aussprache-Stresstest | 6 | 90 | 90 | 0 |

Die sechs Stimmen waren Piper Thorsten CC0 und Kerstin Medium als Referenzen, Kokoro Thorsten, Kokoro Victoria, Pocket TTS `german` und Pocket TTS `german_24l`. Jede Stimme erhielt im Core 24 Versuche: 16 erste Takes und acht vorab vorgesehene Wiederholungen. Der Stresstest verwendete 15 einzelne Texte je Stimme. `german_24l` ist separat als explorative Variante ausgewiesen und nicht in die erforderlichen 120 Core-Versuche eingerechnet.

Der in T1 identifizierte installierte Owli-AD-Ausgangspunkt ist `de_DE-thorsten-high` (siehe [T1-Bericht](T1_LOCAL.md)). Er wurde hier nicht als siebte Stimme erneut ausgeführt: Für T2 waren Piper CC0 Thorsten und Kerstin Medium die festgelegten Referenzen.

## Laufumgebung und Reproduzierbarkeit

- Ubuntu 24.04 x86_64, AMD Ryzen 5 5600G (6 Kerne/12 Threads), 30 GiB RAM; alle Läufe seriell, ohne GPU.
- Python 3.12.3. Kokoro- und Pocket-venvs verwendeten PyTorch `2.9.1+cpu`, NumPy `2.5.5`; `torch.version.cuda` war `None`, CUDA war nicht verfügbar. Piper 1.9.0 lief in der vorhandenen T1-venv, nur lesend.
- Kokoro: `Thorsten-Voice/Kokoro@734e593d320a3d876bede7020f773dfd481a0cc7`, explizit `model_ep5.pth` samt `thorsten_ep5.pt`; `semidark/kokoro@b96fef95e6a746495f92443fac7c688f90fc57fc`, `semidark/misaki@6d252a2e02f3b030f22f56686f1a73786c16ffc8`. Die im Modellkarten-Text als Epoche 5 bezeichnete Standarddatei `model.pth` ist beim gepinnten Stand bytegleich zu `model_ep10.pth`; sie wurde nicht verwendet.
- Victoria: `kikiri-tts/kikiri-german-victoria@ce81e200ff9203e1a3b042cd678c48e3ffb85cef`, ep10-Checkpoint und passende Voice-Datei.
- Pocket TTS: Software `4.0.1` aus Commit `a922b912dfa366975294afb568d815b305acde5d`; deutsche 6-layer-Gewichte und Juergen-Embedding bei `1e08e6a23401048648a9fdcfde2f89348215c2a7`; `german_24l`-Gewichte, Embedding und Tokenizer bei `4e1e0a3e611c51c0b4ed8174fc10f32a54644303`. Es wurden ausschließlich öffentliche `pocket-tts-without-voice-cloning`-SafeTensors geladen; das gated Modell wurde nicht abgerufen.
- Piper CC0: `Thorsten-Voice/Piper-Thorsten-CC0@9beb8542b91ec176ad58adbf9f6085f96b6caa17`. Kerstin Medium: `rhasspy/piper-voices@5e5cbfd83ff2692b1220d72e3effc4a4a62c6dd7`.

`tools/t2_prepare.py` prüft Revision, Dateigröße und SHA-256; `tools/t2_config.py` verifiziert alle vorbereiteten Dateien erneut und zusätzlich beide Piper-Referenzdateien. Die tatsächlichen Hashes, Parameter, Stimmenlizenzen, Hardware, Korpus- und Code-Hashes liegen in den Run-Manifests und `model-provenance.json` der lokalen Review-ZIPs. Exakte venv-Paketstände stehen in deren `pip-freeze.txt`. Das Modellpaket und Audio wurden nicht ins Repository übernommen.

Der Synthesecode-Stand ist Commit `35525396457c3529e5d4907f1eda8e1a3e5d8443`. GitHub-hosted [Synthetic CI](https://github.com/Owli-AI/tts-test/actions/runs/49014558557) bestand. CI führte nur Unit- und synthetische Infrastrukturtests aus; keine Modellgewichte oder T2-Audios wurden in CI geladen oder hochgeladen.

## CPU-Messwerte

Cold-RTF enthält Prozessstart und Modellladen. Werte sind Median der ersten 16 Core-Takes je Stimme; Wiederholungstakes bleiben in der Erfolgsquote, nicht in dieser Vergleichsspalte. Ein RTF über 1 bedeutet, dass die jeweilige kalte CPU-Synthese länger dauerte als die erzeugte Audiodauer. Das ist keine Messung warmer oder gestreamter Echtzeit.

| Stimme | Core | Median Cold-RTF | Core-Fensterüberschreitungen | p95 Peak-RSS | Stress Cold-RTF | Stress-Fensterüberschreitungen |
|---|---:|---:|---:|---:|---:|---:|
| Piper Thorsten CC0 | 24/24 | 0,218 | 1/16 | 247 MiB | 0,278 | 0/15 |
| Piper Kerstin Medium | 24/24 | 0,164 | 2/16 | 243 MiB | 0,210 | 0/15 |
| Kokoro Thorsten | 24/24 | 1,521 | 1/16 | 1007 MiB | 2,052 | 0/15 |
| Kokoro Victoria | 24/24 | 1,352 | 5/16 | 1007 MiB | 1,798 | 0/15 |
| Pocket TTS `german` | 24/24 | 1,227 | 4/16 | 989 MiB | 1,594 | 1/15 |
| Pocket TTS `german_24l` | 24/24 | 2,202 | 4/16 | 2287 MiB | 2,593 | 1/15 |

Alle Ausgaben waren Mono-PCM16-WAV, nicht leer und nicht still. Piper schrieb nativ mit 22.050 Hz; Kokoro und Pocket mit 24.000 Hz. Die Listening-Kopien sind getrennt auf Mono-24-kHz-PCM16 mit konstanter Verstärkung und dem Protokollziel (-23 LUFS, soweit messbar, höchstens -1,5 dBTP) gebracht; es gab keine Kompression, Zeitdehnung oder Rauschminderung.

Im Piper-CLI-Standardlauf erreichten einzelne Samples pro Datei den PCM16-Vollpegel: je Referenz 34 solcher Samples in den 24 Core-Dateien und 17 in den 15 Stressdateien. Kokoro- und Pocket-Traces meldeten in allen 156 Neural-Ausgaben null Samples oberhalb 1,0 vor PCM16-Konvertierung. Die konstante Listening-Verstärkung stellt Headroom her, kann bereits entstandene native Vollpegelsamples aber nicht rückgängig machen.

## Textabdeckung und Aussprache-Stresstest

Kokoro gab für alle 96 Ausgaben denselben Unicode-Worttoken-Ablauf in den Graphem-Chunks wie im Eingangstext zurück und überschritt in keinem Chunk seine 510-Zeichen-Trunkierungsgrenze. Die dokumentierte Kurz-ü-Anpassung (`ʏ` zu `y`) betrifft nur das G2P-Phonem; Eingangstext und Graphem-Ausgabe blieben unverändert.

Pocket gab in allen 60 Traces den Eingangstext unverändert an die Bibliothek weiter. Die vorab mit dem gepinnten Chunker geprüften Text-Chunks deckten jeweils die Eingangswortfolge exakt ab und blieben bei höchstens 50 Token je Chunk. Die größere Variante lief mit derselben Prüfung, ohne Quantisierung und ohne Modellfallback. Alle nativen WAVs bestanden Hash-, Container-, Frame-, Format- und Nichtstille-Prüfungen.

Die Hörtestseite gruppiert 36 raw/normalized-Paare (sechs Paare × sechs Stimmen) und drei Namensgruppen mit je sechs Stimmen. Jede raw/normalized-Gruppe zeigt denselben kanonischen Bezugstext; Textbedingung, Modellstimme und Item-ID fehlen im HTML. Die Prüfungen bestätigten 90 eindeutige Clip-IDs, vorhandene Audiodateien, 39 Gruppen und eine zufällige Reihenfolge innerhalb der Paare.

Native Dauer in Sekunden, je Paar `raw / normalized`:

| Stimme | Uhrzeit | Datum | Datum im Kasus | Dezimalzahl | Nummer 007 | GPS |
|---|---:|---:|---:|---:|---:|---:|
| Piper Thorsten CC0 | 2,84 / 2,50 | 2,64 / 2,14 | 2,22 / 1,83 | 3,08 / 3,19 | 2,53 / 2,48 | 1,90 / 2,07 |
| Piper Kerstin Medium | 2,71 / 2,41 | 2,88 / 2,46 | 2,51 / 2,00 | 3,29 / 3,82 | 2,62 / 2,72 | 2,14 / 2,08 |
| Kokoro Thorsten | 2,80 / 2,80 | 2,42 / 2,42 | 2,12 / 2,15 | 3,30 / 3,48 | 2,30 / 2,77 | 2,25 / 2,42 |
| Kokoro Victoria | 3,12 / 3,12 | 2,83 / 2,83 | 2,33 / 2,38 | 3,85 / 4,38 | 2,70 / 3,33 | 2,62 / 2,70 |
| Pocket TTS `german` | 3,52 / 2,88 | 2,64 / 2,40 | 3,60 / 1,84 | 2,24 / 3,60 | 2,40 / 3,04 | 2,40 / 2,32 |
| Pocket TTS `german_24l` | 3,84 / 2,48 | 3,20 / 2,08 | 2,96 / 1,68 | 5,84 / 3,92 | 2,16 / 2,72 | 2,40 / 1,84 |

Namensprompt-Dauer (François / James / Lucía, Sekunden):

| Stimme | François | James | Lucía |
|---|---:|---:|---:|
| Piper Thorsten CC0 | 2,22 | 1,36 | 1,52 |
| Piper Kerstin Medium | 2,51 | 1,47 | 2,08 |
| Kokoro Thorsten | 2,73 | 1,70 | 2,17 |
| Kokoro Victoria | 2,95 | 2,02 | 2,60 |
| Pocket TTS `german` | 2,32 | 1,60 | 2,00 |
| Pocket TTS `german_24l` | 2,48 | 2,48 | 2,00 |

Die Dauern belegen keine richtige Aussprache. Die Zielaussprachen für François, James und Lucía sind Annahmen dieses Fixtures, keine universellen Regeln. Es wurde weder ASR noch eine menschliche Transkription oder Hörbewertung durchgeführt; deshalb werden keine Aussprache-, Natürlichkeits- oder Präferenzsieger behauptet. Die gepaarten Hörkopien und CSV-Oberfläche sind für die spätere verblindete menschliche Prüfung vorbereitet.

## Hörtest- und Exportprüfung

Google Chrome for Testing `156.0.8078.4` lud die echte Stress-Hörtestseite lokal. Der Aufruf von `HTMLAudioElement.play()` wurde aufgelöst. Die CSV-Erzeugung lieferte eine Kopfzeile und 90 Datenzeilen; eine Testbewertung, Präferenz und formelartige Listener-/Notizwerte wurden korrekt exportiert und vor Tabellenkalkulationsformeln geschützt. Der Headless-Container hatte kein physisches ALSA-Ausgabegerät; damit ist die Browser-Decodierung und Wiedergabe-API, nicht die Hörbarkeit über Lautsprecher, belegt. Die 90 Dateien waren zusätzlich einzeln als WAV validiert. Beim echten Hören sollen Testpersonen nur den jeweiligen `blind-42/`-Ordner öffnen, nicht den gesamten Review-ZIP mit Schlüssel.

## Rechte und Verteilung

Engine, Modell, Datensatz, Sprecher und Ausgabe bleiben getrennt bewertet. Die Registrierung in [candidates.json](../../data/candidates.json) enthält Details und Quellen. Kurzfassung:

| Stimme | Engine / Modell- und Datenlage | Sprecher- und Ausgaberechte | Status |
|---|---|---|---|
| Piper Thorsten CC0 | Piper-Engine GPL-3.0-or-later; Modell und dokumentierte Thorsten-Aufnahmen vom Autor CC0 | Modellkarte gestattet Nutzung, aber kein separates Ausgabelizenzdokument im Run; vorsorglich keine Verteilung | unclear; lokal |
| Piper Kerstin Medium | Piper-Engine GPL-3.0-or-later; Kerstin-Aufnahmen CC0, Hi-Fi-TTS-Basis CC BY 4.0 mit Namensnennung; Piper erteilt keine pauschale Gewichtslizenz | Rechte an Sprecherkette und synthetischer Ausgabe nicht vollständig getrennt freigegeben | unclear; lokal |
| Kokoro Thorsten | Kokoro/Misaki Apache-2.0; `phonemizer-fork` GPL-3.0-or-later; die isolierte `espeakng-loader`-Abhängigkeit bündelt eSpeak-NG-Bibliothek und -Daten mit separaten GPL-Bedingungen; Thorsten-Zieldatensatz CC0 | Thorstens Stimme/Einwilligung und Ausgabe nicht separat bestätigt | unclear; lokal |
| Kokoro Victoria | Modell Apache-2.0; Karte nennt synthetische Basissprecher und 455 Beispiele | Herkunft der synthetischen Stimme, Sprecherrechte und Ausgabe offen | unclear; lokal |
| Pocket `german` / `german_24l` | Software MIT; öffentliche no-cloning SafeTensors CC BY 4.0; deutsche Trainingsprovenienz nicht vollständig | Juergen-Embedding stammt laut Kyutai-Antwort aus Mozilla Data Collective; Datensatzlizenz und Sprecherzustimmung ungeklärt, Ausgaberechte daher offen | unclear; lokal |

Kein Audio und keine Gewichte wurden veröffentlicht oder hochgeladen. Die Pocket-Stimmen wurden nicht per Prompt-Audio geklont; verwendet wurde nur das jeweilige vorgefertigte Juergen-SafeTensor-Embedding. Eine spätere Verteilung erfordert eine getrennte Rechteprüfung. Die Projektcode-Lizenz wurde nicht festgelegt.

Nach den Läufen wurde der Softwarehinweis zu Kokoro präzisiert: `phonemizer-fork` ist GPL-3.0-or-later; `espeakng-loader` bringt eSpeak-NG-Bibliothek und -Daten in der isolierten Kokoro-venv mit. Die ursprüngliche Laufkopie nannte eSpeak NG fälschlich eine Systemabhängigkeit und ließ `phonemizer-fork` aus. Die Review-Manifeste protokollieren diese Metadatenkorrektur; Syntheseparameter, Laufumgebungen, Gewichte, Ausgaben und die getrennten Modell-/Datensatz-/Sprecher-/Ausgaberechte wurden dadurch nicht geändert. Der jeweilige `config_sha256` bleibt der Hash der zur Synthese verwendeten Konfiguration.

## Validierungsfehler während der Entwicklung

Vor der vollständigen Reihe schlug ein früher Pocket-Smoke beider Varianten wegen eines PyTorch-In-place-Updates auf einem Inference-Mode-Tensor in einem Worker-Thread fehl. Der Adapter verwendet seitdem `no_grad`; beide Varianten bestanden danach den Smoke. Ein erster Smoke mit dem Konfigurationsgenerator löste den Python-venv-Symlink fälschlich bis zum System-Python auf. Der Generator bewahrt jetzt den venv-Einstiegspfad und hat dafür einen Regressionstest. Diese frühen Setup-Smokes zählen nicht zu den eingefrorenen T2-Ergebnisreihen; der anschließende endgültige Sechs-Stimmen-Smoke bestand 6/6, danach liefen Core 144/144 und Stress 90/90 ohne Fehler. Es gab keine selektiven Wiederholungen der vollständigen Reihen.
