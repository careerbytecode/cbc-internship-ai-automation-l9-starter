"""The core of the lead next step helper: how leads move through the stages and how well each source pays, learned
from the CRM leads of your Level 2 business (plain Python). No web code here."""
import random
from collections import Counter

import auto2_data as DD

from app.my_set import SET   # Day 1 writes app/my_set.py with your set number;      # your set number: the business
TITLE = "Lead next step"
FIELDS = {"stage": {"type": "choice", "choices": DD.STAGES}, "source": {"type": "choice", "choices": DD.SOURCES},
          "days_since_touch": {"type": "int", "min": 0, "max": 365}}
_M = {}            # what was learned, made once per run


def model():
    """Count the CRM leads by stage, and keep the sales team's warmth score of each source (0 to 100, its own per business)."""
    if _M:
        return _M
    L = DD.leads(SET); paid = Counter(l["stage"] for l in L)
    r = random.Random(5400 + SET)
    _M.update(leads=len(L), stages=dict(paid), warm={s: r.randint(20, 80) for s in DD.SOURCES})
    return _M


def predict(x):
    """x = stage, source and days_since_touch. Returns label, score (0 to 100) and the why."""
    m = model(); warm = m["warm"][x["source"]]; d = x["days_since_touch"]
    if x["stage"] in ("paid", "lost") and not (x["stage"] == "lost" and d >= 60):
        return {"label": "leave it", "score": 0, "why": [f"stage is {x['stage']}", "no follow-up needed now"]}
    score = min(100, warm + (30 if x["stage"] == "demo" else 15 if x["stage"] == "new" else 5) + min(d, 14) * 2)
    label = "call today" if (x["stage"] in ("new", "demo") and d >= 1) or score >= 75 else "follow up"
    why = [f"{x['source']} leads are {warm} warm out of 100", f"last touch {d} days ago", f"next stage: {', '.join(DD.MOVES[x['stage']]) or 'none'}"]
    return {"label": label, "score": score, "why": why}


def sample(s, k):
    """A real-looking lead for set s: a stage and source from the CRM and the days since its last touch."""
    r = random.Random(5450 + 31 * s + k); l = r.choice(DD.leads(s))
    return {"stage": l["stage"], "source": r.choice(DD.SOURCES), "days_since_touch": r.randint(0, 20)}


CASES = [   # 8 cases the sales lead checked
    ({"stage": "paid", "source": "website", "days_since_touch": 3}, "leave it"),
    ({"stage": "paid", "source": "partner", "days_since_touch": 30}, "leave it"),
    ({"stage": "lost", "source": "instagram", "days_since_touch": 5}, "leave it"),
    ({"stage": "lost", "source": "walk-in", "days_since_touch": 10}, "leave it"),
    ({"stage": "new", "source": "website", "days_since_touch": 2}, "call today"),
    ({"stage": "demo", "source": "google ads", "days_since_touch": 1}, "call today"),
    ({"stage": "demo", "source": "partner", "days_since_touch": 7}, "call today"),
    ({"stage": "new", "source": "instagram", "days_since_touch": 14}, "call today"),
]
