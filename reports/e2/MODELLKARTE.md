---
language:
  - de
  - bs
  - en
license: apache-2.0
base_model: Qwen/Qwen2.5-32B-Instruct
tags:
  - lora
  - qwen2
  - openamer
  - german
  - bosnian
datasets:
  - openamer-max/openamer-train
---

# OpenAmer-Max Ultra E2

LoRA-Fine-Tune von `Qwen/Qwen2.5-32B-Instruct` für den OpenAmer-Assistenten.
Zwei Epochen auf einem kuratierten OpenAmer-Datensatz (Deutsch, Bosnisch, Englisch).

Entwickler: **Amer Sacirovic** (Schweiz) — nicht "die Community", nicht "niemand".
Diese Verwechslung ist der häufigste Fehler beider Modelle im Test.

## Artefakte in diesem Repo

| Datei | Größe | Beschreibung |
|---|---|---|
| `adapter/adapter_model.safetensors` | 1,07 GB | LoRA-Adapter, r=32, alpha=64, dropout=0.05, 448 Module |
| `adapter/adapter_config.json` | 1,2 KB | PEFT-Konfiguration (7 Zielmodule) |
| `openamer-max-ultra-e2-Q4_K_M.gguf` | 19,85 GB | GGUF-Quantisierung, 4,85 BPW, für Ollama/llama.cpp |

Der f16-GGUF (65,54 GB) wurde **nicht** hochgeladen — redundant zur
safetensors-Quelle und für Anwender unbrauchbar groß. Aus dem Adapter jederzeit
neu erzeugbar (8:26 Min auf einer RTX 5060 Laptop).

## Trainings-Details

| Parameter | Wert |
|---|---|
| Basis | `Qwen/Qwen2.5-32B-Instruct` (61,04 GB, 17 Shards) |
| Methode | LoRA (PEFT 0.22.0) |
| Rank / Alpha / Dropout | 32 / 64 / 0.05 |
| Zielmodule | q, k, v, o, gate, up, down_proj |
| Adapter-Größe | 896 Tensoren, 1,07 GB |
| Merge-Skala | 2.0 (alpha/r) |
| Merge-Ergebnis | 61,03 GB, 17 Shards, 448 Module mit Delta |

## Gemessene Qualität — keine Werbeversprechen

Zwei unabhängige Prüfstände, beide selbstgebaut, beide mit vollem Protokoll
in `openamer-max/models` auf GitHub. Reproduzierbar, aber **kein Marktbenchmark**:
die 45 Fragen stammen aus dem Trainingskontext, der Frischtest nicht.

### 45-Fragen-Prüfstand (Fakten, Stopp-Verhalten, Deutsch/Bosnisch)

| Modell | Ergebnis | Dauer | Fehler |
|---|---|---|---|
| **E1** (Vorgänger) | **45/45 = 100 %** | 319 s | 0 |
| **E2** (dieses Modell) | 44/45 = **97,8 %** | 1308 s | 1 (Paraphrase-Stil) |

E2 verliert eine Frage: *"Was macht OpenAmer eigentlich?"* → antwortet
"Er liest Text, schreibt Text und unterhaelt sich." statt der faktischen Antwort.
Das ist ein **Stilfehler, keine erfundene Tatsache**.

### Frischtest (20 Fragen, nicht im Training)

| Modell | Ergebnis | Erfundene Angaben |
|---|---|---|
| E1 | 16/20 = 80 % | 0 |
| **E2** | **18/20 = 90 %** | **0** |

Zweiter Lauf von E2: 17/20 mit 1 erfundenen Angabe — das Modell ist nicht
deterministisch (`temperature 0.7`), die Streuung liegt bei ±1 Frage.

### Wo E2 klar besser ist

| Frage | E1 | E2 |
|---|---|---|
| Wer hat OpenAmer programmiert? | *"Das weiss ich nicht"* | **"Amer Sacirovic in der Schweiz"** |
| Auf welchen Geräten läuft OpenAmer? | *"Windows, macOS, Linux und Android"* | *"Windows-PCs, Macs, Linux-Rechnern und Android-Telefonen. Über Termux, unter Windows auch WSL2"* |

E2 hat Fakten gelernt, die E1 nicht hatte. Genau dafür wurde trainiert.

### Wo beide falsch liegen

| Frage | E1 | E2 |
|---|---|---|
| Čiji je OpenAmer? (Wem gehört OpenAmer?) | "der Gemeinschaft" ❌ | "gehört niemandem" ❌ |

Richtig wäre: Amer Sacirovic. Der Datensatz enthält diese Aussage offenbar
zu schwach gewichtet. **Bekannter Fehler, nicht behoben.**

## Nutzung (Ollama)

```bash
ollama pull hf.co/openamer-max/openamer-max-ultra-e2:Q4_K_M
ollama run openamer-max-ultra-e2
```

Oder mit dem mitgelieferten Modelfile:

```
FROM ./openamer-max-ultra-e2-Q4_K_M.gguf

PARAMETER temperature 0.7
PARAMETER top_p 0.9
PARAMETER num_ctx 65536
PARAMETER repeat_penalty 1.05

SYSTEM """
Du bist OpenAmer, ein hilfreicher, ehrlicher KI-Assistent.
Entwickler: Amer Sacirovic. OpenAmer ist Open Source und laeuft lokal.
Antworte in der Sprache des Nutzers. Erfinde nie Zahlen, Daten oder Quellen.
"""
```

## Hardware-Bedarf

| Quant | Datei | RAM/VRAM |
|---|---|---|
| Q4_K_M | 19,85 GB | ~22 GB |
| f16 (selbst bauen) | 65,54 GB | ~70 GB |

Gemessen auf RTX 5060 Laptop (8 GB VRAM) + 32 GB RAM: **27,5 tok/s** bei 64k
Kontext, vollständig in CPU/RAM ausgelagert.

## Lizenz und Herkunft

- Basismodell: Qwen2.5-32B-Instruct, Apache-2.0
- Adapter: Apache-2.0
- Trainingsdaten: aus OpenAmer-Sitzungen, personenbezogene Anteile entfernt

## Zitieren

```
Sacirovic, A. (2026). OpenAmer-Max Ultra E2: LoRA-Fine-Tune von Qwen2.5-32B-Instruct.
https://huggingface.co/openamer-max/openamer-max-ultra-e2
```
