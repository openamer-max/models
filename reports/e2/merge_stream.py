"""LoRA in die Basisgewichte verschmelzen, ohne das ganze Modell in den RAM zu laden.

Warum nicht `merge_and_unload()`: das laedt 32B in bf16 = 65 GB. Der Rechner hat
31,8 GB RAM, Kaggle-Working nur 20 GB Platte. Deshalb Shard fuer Shard:

  fuer jeden Basisshard:
      Tensoren laden -> fuer jedes LoRA-Paar W += (B @ A) * (alpha / r) -> schreiben

Spitze: ein Shard (~5 GB) plus ein float32-Zwischenarray. Kein GPU-Einsatz.

Aufruf:
    python merge_stream.py --base Qwen/Qwen2.5-32B-Instruct \
        --adapter kaggle_max/out/adapter --out openamer-max-ultra32b-merged
"""
import argparse
import json
import os
import shutil
from pathlib import Path

import torch
from huggingface_hub import snapshot_download
from safetensors import safe_open
from safetensors.torch import save_file


def lade_adapter(pfad):
    """Liefert {basistensor: (A, B)} und den Skalierungsfaktor alpha/r."""
    cfg = json.loads((Path(pfad) / "adapter_config.json").read_text(encoding="utf-8"))
    r = cfg["r"]
    alpha = cfg.get("lora_alpha", r)
    skala = alpha / r
    datei = Path(pfad) / "adapter_model.safetensors"
    if not datei.exists():
        kandidaten = list(Path(pfad).glob("*.safetensors"))
        if not kandidaten:
            raise SystemExit(f"kein Adapter-Safetensors in {pfad}")
        datei = kandidaten[0]
    paare = {}
    with safe_open(str(datei), framework="pt") as f:
        schluessel = list(f.keys())
        for k in schluessel:
            if not k.endswith(".lora_A.weight"):
                continue
            basis = k[:-len(".lora_A.weight")]
            kb = basis + ".lora_B.weight"
            if kb not in schluessel:
                continue
            basis = basis.replace("base_model.model.", "", 1) + ".weight"
            paare[basis] = (f.get_tensor(k), f.get_tensor(kb))
    print(f"Adapter: r={r} alpha={alpha} Skala={skala} | {len(paare)} Module")
    return paare, skala


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="Qwen/Qwen2.5-32B-Instruct")
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pruefen", type=int, default=5)
    a = ap.parse_args()

    paare, skala = lade_adapter(a.adapter)
    # Lokaler Pfad wird direkt genutzt: snapshot_download legt auf Windows
    # Symlinks an, was ohne Developer-Mode mit WinError 1314 abbricht.
    if Path(a.base).is_dir():
        quelle = str(Path(a.base).resolve())
    else:
        quelle = snapshot_download(a.base, allow_patterns=["*.json", "*.safetensors",
                                                          "*.model", "*.txt"])
    ziel = Path(a.out)
    ziel.mkdir(parents=True, exist_ok=True)
    print("Basis:", quelle)

    index_datei = Path(quelle) / "model.safetensors.index.json"
    if index_datei.exists():
        shards = sorted({v for v in json.loads(index_datei.read_text())["weight_map"].values()})
    else:
        shards = sorted(p.name for p in Path(quelle).glob("*.safetensors"))

    gewicht_map, neue_shards = {}, []
    for shard in shards:
        pfad = Path(quelle) / shard
        print(f"-- {shard}", flush=True)
        with safe_open(str(pfad), framework="pt") as f:
            namen = list(f.keys())
            daten = {}
            getroffen = 0
            for name in namen:
                t = f.get_tensor(name)
                if name in paare:
                    A, B = paare[name]
                    if tuple(B.shape)[0] != tuple(t.shape)[0] or tuple(A.shape)[1] != tuple(t.shape)[1]:
                        raise SystemExit(f"Formfehler {name}: Basis {tuple(t.shape)} "
                                         f"B {tuple(B.shape)} A {tuple(A.shape)}")
                    delta = (B.to(torch.float32) @ A.to(torch.float32)) * skala
                    t = (t.to(torch.float32) + delta).to(torch.bfloat16)
                    getroffen += 1
                daten[name] = t.contiguous()
                gewicht_map[name] = shard
        save_file(daten, str(ziel / shard), metadata={"format": "pt"})
        neue_shards.append(shard)
        del daten
        print(f"   {len(namen)} Tensoren, {getroffen} mit LoRA-Delta", flush=True)

    fehlend = len(paare) - sum(1 for k in paare if k in gewicht_map)
    if fehlend:
        print(f"WARNUNG: {fehlend} LoRA-Module ohne Basis-Tensor")

    for name in ("config.json", "generation_config.json", "tokenizer.json",
                 "tokenizer_config.json", "vocab.json", "merges.txt",
                 "special_tokens_map.json"):
        p = Path(quelle) / name
        if p.exists():
            shutil.copy2(p, ziel / name)

    if len(neue_shards) > 1:
        # total_size muss die echte Summe sein - 0 fuehrt in manchen
        # transformers-Versionen zu einer Division durch Null im Ladepfad.
        gesamt = sum(os.path.getsize(ziel / s) for s in neue_shards)
        (ziel / "model.safetensors.index.json").write_text(json.dumps(
            {"metadata": {"total_size": gesamt}, "weight_map": gewicht_map},
            indent=1), encoding="utf-8")
    print("verschmolzen:", ziel, "|", len(neue_shards), "Shards")
    print("Groesse:", round(sum(os.path.getsize(ziel / s) for s in neue_shards) / 1024**3, 2), "GB")


if __name__ == "__main__":
    main()
