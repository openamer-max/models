# Reproduktion: OpenAmer-Max Ultra E2

Alle Skripte und Protokolle in diesem Ordner erzeugen das Modell
`openamer-max/openamer-max-ultra-e2` von Grund auf neu. Keine Schritte
sind manuell — die Kette läuft in 6 Stufen durch.

## Was hier liegt

| Datei | Zweck |
|---|---|
| `merge_stream.py` | LoRA in Basisgewichte verschmelzen, Shard für Shard (braucht 32 GB RAM, nicht 65) |
| `bench_ollama_45.py` | 45-Fragen-Prüfstand: Fakten, Stopp-Verhalten, Deutsch/Bosnisch |
| `frischtest.py` | 20 Fragen **nicht** aus dem Training, prüft Erfindungsfreiheit |
| `upload_e2.py` | Adapter + GGUF nach HuggingFace |
| `bench_openamer-max-ultra-e1.json` | Rohergebnis E1: 45/45, 319 s |
| `bench_openamer-max-ultra-e2.json` | Rohergebnis E2: 44/45, 1308 s |
| `frischtest_openamer-max-ultra-e1.json` | Rohergebnis E1: 16/20 |
| `frischtest_openamer-max-ultra-e2.json` | Rohergebnis E2: 18/20 |
| `MODELLKARTE.md` | Vollständige Modellkarte (identisch zum HF-README) |

## Die Kette, mit gemessenen Zeiten

```bash
# 0. Umgebung
cd ~/openamer-train
PY=./venv/Scripts/python.exe
export HF_HUB_ENABLE_HF_TRANSFER=0
export HF_HUB_DISABLE_XET=1          # xet scheitert an cas-server.xethub.hf.co

# 1. Basis + Adapter (liegen bereits lokal)
#    Basis: base_qwen25_32b (61,04 GB, 17 Shards)
#    Adapter: kaggle_max/out_e2_log/ckpt_ep1 (896 Tensoren, 1,07 GB)

# 2. Merge — ~7 Min
$PY merge_stream.py \
    --base base_qwen25_32b \
    --adapter kaggle_max/out_e2_log/ckpt_ep1 \
    --out kaggle_max/out_e2_merged
# WICHTIG: --base muss ein LOKALER Ordner sein. Ein Hub-Name wie
# "Qwen/Qwen2.5-32B-Instruct" lässt merge_stream Symlinks anlegen, was auf
# Windows ohne Developer Mode mit WinError 1314 scheitert.

# 3. f16-GGUF — 8:26 Min, ergibt 65,54 GB
#    Der Konverter MUSS aus llama.cpp/ heraus gestartet werden, sonst findet er
#    weder `conversion/` noch `gguf-py/` (ModuleNotFoundError / AttributeError DFLASH).
cd llama.cpp
env -u PYTHONPATH PYTHONPATH="C:/Users/amer7/openamer-train/llama.cpp" \
    ../venv/Scripts/python.exe convert_hf_to_gguf.py \
    "C:/Users/amer7/openamer-train/kaggle_max/out_e2_merged" \
    --outfile "C:/Users/amer7/openamer-train/openamer-max-ultra-e2.f16.gguf" \
    --outtype f16
cd ..

# 4. Q4_K_M — 9:19 Min, ergibt 19,85 GB / 4,85 BPW
./lq/llama-quantize.exe \
    openamer-max-ultra-e2.f16.gguf \
    openamer-max-ultra-e2.q4km.gguf Q4_K_M 8

# 5. Ollama-Import
ollama create openamer-max-ultra-e2:latest -f Modelfile.openamer-max-ultra-e2

# 6. Prüfstände
$PY bench_ollama_45.py --modell openamer-max-ultra-e2 --zeit 1200
$PY frischtest.py openamer-max-ultra-e2
```

## Fallen, die Zeit gekostet haben

| Symptom | Ursache | Lösung |
|---|---|---|
| `ModuleNotFoundError: No module named 'conversion'` | Konverter aus Projekt-Root gestartet | aus `llama.cpp/` starten |
| `AttributeError: DFLASH` | pip-`gguf` 0.19.0 zu alt | `PYTHONPATH` auf `llama.cpp/` setzen, das eigene `gguf-py` hat DFLASH |
| `cannot import name 'ResolvedRevision'` | `huggingface_hub` 1.2.3 zu alt | `pip install "huggingface_hub>=1.3"` → 2.7.0 |
| `OSError: [WinError 1314]` beim Merge | Symlink ohne Developer Mode | `--base` auf lokalen Ordner zeigen |
| Exit-Code 0 trotz Fehlschlag | `cmd \| tail` — `$?` kommt von `tail` | `set -o pipefail` **und** Erfolg am Log-Marker messen |
| `ConnectionError: cas-server.xethub.hf.co` | HF xet-Backend nicht erreichbar | `HF_HUB_DISABLE_XET=1` |

## Ergebnis

| Prüfstand | E1 | E2 |
|---|---|---|
| 45 Fragen | 45/45 = 100 % | 44/45 = 97,8 % |
| Frischtest (20 Fragen) | 16/20 = 80 % | **18/20 = 90 %** |
| Erfundene Angaben | 0 | 0 (zweiter Lauf: 1) |

E2 lernt Fakten, die E1 nicht hatte ("Amer Sacirovic", Geräteliste mit Termux/WSL2),
verliert aber eine Paraphrase-Frage und ist im ersten Lauf 4× langsamer —
vermutlich eine Wiederholungsschleife, die `repeat_penalty 1.05` nicht bricht.

**Bekannter, nicht behobener Fehler:** Beide Modelle beantworten die Frage
"Čiji je OpenAmer?" falsch (E1: "der Gemeinschaft", E2: "gehört niemandem").
Richtig ist: Amer Sacirovic.
