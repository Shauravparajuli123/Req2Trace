"""Runs EVIDENT-RC (M2) on new requirements. Executed with M2's own Python environment as a
subprocess of s2_adapter, so the integration environment does not need torch (guide G.3, J.3).

EVIDENT-RC code is not modified: this calls its existing `run_items()` exactly as `evident.py --fold postcutoff`
does for external sets (retrieval pool = all PROMISE requirements), with placeholder gold labels that are dropped.

usage: <s2 python> s2_runner.py --s2-dir DIR --items items.json --out OUT_DIR --model M [--n 5 --k 8 ...]
items.json: [{"req_id": "REQ-0001@v1", "text": "..."}]
"""
import argparse, json, platform, random, sys, time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--s2-dir", required=True); ap.add_argument("--items", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--model", required=True)
    ap.add_argument("--n", type=int, default=5); ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--tau", type=float, default=0.6); ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--temperature", type=float, default=0.7); ap.add_argument("--max-tokens", type=int, default=200)
    ap.add_argument("--prompt", default="v4"); ap.add_argument("--quant", default="none")
    a = ap.parse_args()

    sys.path.insert(0, str(Path(a.s2_dir) / "src"))
    import numpy as np, pandas as pd, torch
    import evident as EV, data as D
    from pilot import embed

    random.seed(a.seed); np.random.seed(a.seed); torch.manual_seed(a.seed)
    items = json.loads(Path(a.items).read_text())
    te = pd.DataFrame({"req_id": [i["req_id"] for i in items], "source": "pipeline", "project": "INPUT",
                       "text": [i["text"] for i in items], "F": 0, "Q": 0, "orig_class": None, "attr": None})
    P = D.promise()
    # Fields run_items() reads, with the evident.py command-line defaults.
    args = argparse.Namespace(variant="evident", prompt=a.prompt, limit=0, k=a.k, no_fq_guarantee=False, n=a.n,
                              temperature=a.temperature, max_tokens=a.max_tokens, probe=False, tau=a.tau, seed=a.seed)
    t0 = time.time()
    llm = EV.HFBackend(a.model, a.seed, constrained=True, quant=a.quant)
    load_s = time.time() - t0
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    recs, gen_s, _ = EV.run_items(P, embed(P.text.tolist()), te, embed(te.text.tolist()), "INPUT", llm, args, out, {})
    system, _ = EV.system_and_schema(args)
    meta = {"component": "S2", "method": "EVIDENT-RC", "model": a.model, "backend": "hf", "quant": a.quant,
            "prompt": a.prompt, "prompt_hash": EV.prompt_hash(system), "n": a.n, "k": a.k,
            "temperature": a.temperature, "tau": a.tau, "seed": a.seed, "decoding": "constrained",
            "pool": "all PROMISE (625)", "device": llm.dev, "python": platform.python_version(),
            "torch": torch.__version__, "load_s": round(load_s, 1), "gen_s": round(gen_s, 1), "items": len(recs)}
    (out / "run_meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
