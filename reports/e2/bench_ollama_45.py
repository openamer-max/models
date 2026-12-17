"""45-Faelle-Pruefstand gegen ein laufendes Ollama (ausgelieferte Q4-Form).

Bewertung identisch zu check_pro/train_deskop: alle 'require'-Gruppen muessen
treffen (ODER innerhalb der Gruppe), kein 'forbid'-Wort darf vorkommen.
repeat_penalty bleibt bei 1.0 - 1.1 hat einmal eine Verneinung umgedreht.

  python bench_ollama_45.py --modell openamer-max-ultra32b --zeit 600
"""
import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

BASIS = Path(__file__).parent


def norm(s):
    s = s.lower()
    for a, b in (("\u00e4", "ae"), ("\u00f6", "oe"), ("\u00fc", "ue"), ("\u00df", "ss"),
                 ("\u010d", "c"), ("\u0107", "c"), ("\u0161", "s"), ("\u017e", "z"),
                 ("\u0111", "d")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s)


def chat(modell, frage, zeit):
    koerper = json.dumps({
        "model": modell, "stream": False,
        "messages": [{"role": "user", "content": frage}],
        "options": {"temperature": 0, "top_p": 1, "repeat_penalty": 1.0,
                    "num_predict": 200, "num_ctx": 2048},
    }).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=koerper,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=zeit) as r:
        d = json.loads(r.read().decode())
    return d["message"]["content"].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modell", required=True)
    ap.add_argument("--zeit", type=int, default=900)
    ap.add_argument("--satz", default="kaggle_tab/testset_pro_v2.json")
    a = ap.parse_args()

    test = json.loads((BASIS / a.satz).read_text(encoding="utf-8"))
    faelle = test["faelle"]
    treffer, details, kategorien = 0, [], {}
    t0 = time.time()
    for i, f in enumerate(faelle, 1):
        try:
            ant = chat(a.modell, f["q"], a.zeit)
        except Exception as e:
            ant = f"FEHLER {type(e).__name__}: {e}"
        n = norm(ant)
        ok = all(any(norm(w) in n for w in grp) for grp in f.get("require", []))
        verbote = f.get("forbid", []) or []
        if verbote and all(isinstance(v, str) for v in verbote):
            verbote = [verbote]
        if ok and any(norm(w) in n for grp in verbote for w in grp):
            ok = False
        treffer += ok
        st = kategorien.setdefault(f["art"], [0, 0])
        st[0] += ok
        st[1] += 1
        if not ok:
            details.append({"art": f["art"], "q": f["q"], "antwort": ant})
        print(f"{i:2}/{len(faelle)} [{'OK ' if ok else 'FAIL'}] {f['art']:13} "
              f"{f['q'][:38]:38} -> {ant[:60]!r}", flush=True)

    dauer = time.time() - t0
    print(f"\n=== {a.modell}: {treffer}/{len(faelle)} "
          f"({100 * treffer / len(faelle):.1f} %) in {dauer:.0f} s")
    for k, (t, n) in sorted(kategorien.items()):
        print(f"   {k:14} {t}/{n}")
    bericht = {"modell": a.modell, "pruefstand": f"{treffer}/{len(faelle)}",
               "prozent": round(100 * treffer / len(faelle), 1),
               "dauer_s": round(dauer), "kategorien": {k: f"{t}/{n}" for k, (t, n) in kategorien.items()},
               "fehler": details}
    out = BASIS / f"bench_{a.modell.replace('/', '_').replace(':', '_')}.json"
    out.write_text(json.dumps(bericht, indent=2, ensure_ascii=False), encoding="utf-8")
    print("gespeichert:", out)


if __name__ == "__main__":
    main()
