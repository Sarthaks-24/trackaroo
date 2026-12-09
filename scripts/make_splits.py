import json
import random
from collections import defaultdict
from pathlib import Path

SEED = 20261209
ROOT = Path(__file__).resolve().parents[1]
HOLDOUT_SHARE = 1 / 3

by_intent = defaultdict(list)
for p in sorted((ROOT / "dev/labelled/labels").glob("*.json")):
    label = json.loads(p.read_text(encoding="utf-8"))
    by_intent[label["expected"]["intent"]].append(label["thread_id"])

rng = random.Random(SEED)
tune, holdout = [], []
for intent in sorted(by_intent):
    ids = by_intent[intent]
    rng.shuffle(ids)
    n_hold = round(len(ids) * HOLDOUT_SHARE)
    holdout += ids[:n_hold]
    tune += ids[n_hold:]

if len(holdout) != 20:
    # shortcut: nudge to exactly 20 by moving from the largest group's tail
    while len(holdout) > 20:
        tune.append(holdout.pop())
    while len(holdout) < 20:
        holdout.append(tune.pop())

out = {"seed": SEED, "tune": sorted(tune), "holdout": sorted(holdout)}
(ROOT / "eval/splits.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
print(len(out["tune"]), len(out["holdout"]))
