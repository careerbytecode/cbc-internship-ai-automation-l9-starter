"""Practice business of the AI Automation & Integration Engineer internship, Level 2 Explorer (CareerByteCode). Plain Python 3, offline.
Same business as Level 1, one year later: leads now live in a CRM with a paged API and short-lived tokens, the team also keeps a
Google-Sheet copy, WhatsApp limits how fast you send, partners want signed webhooks from YOU, and the owner wants follow-ups on
day 1, 3 and 7. You build the engine that tools like n8n, Make or Zapier are: a workflow in JSON, run on every event, logged and
replayable. Every set (1-20) is its own business. llm() is an offline stand-in (set LLM_API_URL, LLM_API_KEY and LLM_MODEL
to use a real OpenAI-compatible model)."""
import hashlib, hmac, json, os, random, re, urllib.request

BIZ = ["Bright Minds Academy", "Skyline Driving School", "FitLife Studio", "CodeNest Classes", "Lingua Language Centre",
       "Pixel Design School", "Harmony Music Academy", "Ace Tuition Point", "Glow Beauty Academy", "Chef Craft Institute",
       "Urban Dance Hub", "Smart Abacus Centre", "Pro Photo Workshop", "Yoga Roots", "Finance First Classes",
       "Robo Kids Lab", "Spoken English Hub", "Art Easel Studio", "Career Leap Coaching", "Green Thumb Garden School"]
CITIES = ["Chennai", "Madurai", "Bengaluru", "Coimbatore", "Pune", "Hyderabad", "Kochi", "Mumbai", "Delhi", "Jaipur",
          "Lucknow", "Kolkata", "Ahmedabad", "Mysuru", "Trichy", "Chandigarh", "Indore", "Goa", "Vizag", "Puducherry"]
NAMES = ["Asha", "Ravi", "Meena", "Arun", "Divya", "Karthik", "Priya", "Vikram", "Lakshmi", "Suresh", "Nisha", "Gopal",
         "Farah", "Joseph", "Kavya", "Manoj"]
SOURCES = ["website", "instagram", "partner", "google ads", "walk-in"]
STAGES = ["new", "contacted", "demo", "paid", "lost"]
MOVES = {"new": ["contacted", "lost"], "contacted": ["demo", "lost"], "demo": ["paid", "lost"], "paid": [], "lost": ["contacted"]}
WA_PER_SECOND = 5                                  # WhatsApp lets this business send at most 5 messages a second


def shop(s):
    s = max(1, min(20, int(s)))
    return {"set": s, "biz": BIZ[s - 1], "city": CITIES[s - 1], "kind": "business that runs its own lead automations",
            "partner_url": f"https://partner{s:02d}.example/hooks/leads", "owners": ["Sales 1", "Sales 2", "Sales 3"]}


def _rand_secret(seed, n=16, pre=""):
    r = random.Random(seed); return pre + "".join(r.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(n))


def client_id(s): return f"app-{int(s):02d}"
def client_secret(s):
    """The CRM app secret. In a real flow it lives in an environment variable (CRM_CLIENT_SECRET), never in the code."""
    return _rand_secret(7100 + int(s), 20, "cs-")
def partner_secret(s):
    """The secret you share with the partner to SIGN outgoing webhooks (PARTNER_SECRET)."""
    return _rand_secret(7200 + int(s), 18, "ps-")


def _phone(r): return "9" + "".join(str(r.randint(0, 9)) for _ in range(9))


def leads(s):
    """The CRM's leads as they really are: [{id, name, phone, email, stage, course, updated}]. 57 to 76 rows."""
    r = random.Random(f"leads2-{s}"); out = []
    for k in range(1, 57 + int(s)):
        n = r.choice(NAMES)
        out.append({"id": f"L{int(s):02d}{k:03d}", "name": n, "phone": "+91" + _phone(r), "email": f"{n.lower()}{r.randint(1, 99)}@mail.example",
                    "stage": r.choice(STAGES), "course": r.choice(["Starter batch", "Weekend batch", "Fast track", "One-to-one"]),
                    "updated": f"2026-12-{r.randint(1, 20):02d}"})
    return out


def sheet(s):
    """The team's Google-Sheet copy, a week old: some rows changed in the CRM since, some leads are new, a few rows are
    of leads the CRM deleted. Phones in the sheet are written the way people type them."""
    r = random.Random(f"sheet2-{s}"); rows = []
    live = leads(s)
    for L in live:
        if r.random() < 0.12:
            continue                                         # new in the CRM, not in the sheet yet
        row = dict(L); row["phone"] = r.choice([L["phone"], L["phone"][3:], L["phone"][:3] + " " + L["phone"][3:8] + " " + L["phone"][8:]])
        if r.random() < 0.2:
            row["stage"] = r.choice([x for x in STAGES if x != L["stage"]]); row["updated"] = "2026-12-01"
        rows.append(row)
    for k in range(3 + int(s) % 3):
        n = r.choice(NAMES); rows.append({"id": f"L{int(s):02d}9{k:02d}", "name": n, "phone": "+91" + _phone(r), "email": f"{n.lower()}@old.example",
                                          "stage": "lost", "course": "Starter batch", "updated": "2026-11-02"})
    r.shuffle(rows)
    return rows


_STATE = {}


def reset(s):
    """Start the practice APIs again from zero (tokens, call counters, partner inbox, sent messages)."""
    _STATE.pop(int(s), None)


def _st(s):
    return _STATE.setdefault(int(s), {"calls": 0, "tokens": {}, "issued": 0, "partner": [], "partner_tries": {}, "wa": [], "upserts": {}})


def oauth_token(s, cid, csecret, refresh=None):
    """POST /oauth/token. Returns (status, json). A token works for 5 API calls, then the API says 401 "token expired".
    Use the refresh_token you got to get a new one (grant_type refresh_token) instead of the client secret each time."""
    st = _st(s)
    if refresh is None and (cid != client_id(s) or csecret != client_secret(s)):
        return 401, {"error": "invalid_client"}
    if refresh is not None and refresh != f"rt-{int(s):02d}":
        return 401, {"error": "invalid_grant"}
    st["issued"] += 1; tok = f"at-{int(s):02d}-{st['issued']:03d}"; st["tokens"][tok] = 5
    return 200, {"access_token": tok, "token_type": "Bearer", "expires_in_calls": 5, "refresh_token": f"rt-{int(s):02d}"}


def crm(s, method, path, token, body=None):
    """The CRM API. Returns (status, json).
    GET  /leads?limit=N&cursor=C   -> {"data": [...], "next": cursor or None}  (limit at most 25)
    PUT  /leads/<id> {fields}       -> upsert one lead (make or update)
    401 = no token or token expired, 429 = slow down (every 7th call), 400 = bad limit."""
    st = _st(s); st["calls"] += 1
    if token not in st["tokens"] or st["tokens"][token] <= 0:
        return 401, {"error": "token expired" if token in st["tokens"] else "no token"}
    st["tokens"][token] -= 1
    if st["calls"] % 7 == 0:
        return 429, {"error": "slow down", "retry_after": 0.01}
    m = re.fullmatch(r"/leads\?limit=(\d+)(?:&cursor=(\d+))?", path)
    if method == "GET" and m:
        lim, cur = int(m.group(1)), int(m.group(2) or 0)
        if not 1 <= lim <= 25:
            return 400, {"error": "limit must be 1 to 25"}
        data = leads(s)[cur:cur + lim]
        return 200, {"data": data, "next": str(cur + lim) if cur + lim < len(leads(s)) else None}
    m = re.fullmatch(r"/leads/(L\d+)", path)
    if method == "PUT" and m:
        st["upserts"][m.group(1)] = dict(body or {}, id=m.group(1))
        return 200, {"id": m.group(1), "saved": True}
    return 404, {"error": "no such endpoint"}


def upserts(s):
    return dict(_st(s)["upserts"])


def partner_post(s, url, headers, body):
    """The partner's webhook receiver. Returns status. It checks X-Signature = HMAC-SHA256(PARTNER_SECRET, timestamp + "." + body)
    and X-Timestamp no older than 300 s (stops replays). Like real servers it fails (503) the first 2 tries for every 4th event."""
    st = _st(s)
    if url != shop(s)["partner_url"]:
        return 404
    ts = headers.get("X-Timestamp", ""); sig = headers.get("X-Signature", "")
    want = hmac.new(partner_secret(s).encode(), f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, want):
        return 401
    if not ts.isdigit() or abs(int(headers.get("X-Now", ts)) - int(ts)) > 300:
        return 408
    try:
        ev = json.loads(body)
    except ValueError:
        return 400
    eid = ev.get("event_id", ""); n = st["partner_tries"][eid] = st["partner_tries"].get(eid, 0) + 1
    if int(re.sub(r"\D", "", eid) or 0) % 4 == 0 and n <= 2:
        return 503
    if eid not in [e["event_id"] for e in st["partner"]]:
        st["partner"].append(ev)
    return 200


def partner_inbox(s):
    return list(_st(s)["partner"])


def wa_send(s, at, phone, text):
    """WhatsApp send at time `at` (seconds, a float). Returns status: 200 sent, 429 more than WA_PER_SECOND in the last 1 s,
    400 text longer than 1024 characters or phone not +91 and 10 digits."""
    st = _st(s)
    if not re.fullmatch(r"\+91[6-9]\d{9}", phone) or len(text) > 1024:
        return 400
    if sum(1 for t, _, _ in st["wa"] if 0 <= at - t < 1 - 1e-9) >= WA_PER_SECOND:     # 1e-9: float clocks are never exact
        return 429
    st["wa"].append((at, phone, text))
    return 200


def wa_sent(s):
    return list(_st(s)["wa"])


def opted_out(s):
    """Phones that sent STOP: never message them again (the law and WhatsApp both say so)."""
    return {L["phone"] for i, L in enumerate(leads(s)) if i % 9 == 4}


def stage_events(s):
    """What happened to leads this month, in time order: [{"lead", "to", "at"}]. A few are not allowed moves (data entry mistakes)."""
    r = random.Random(f"stages2-{s}"); out = []; t = 0
    for L in leads(s)[:30]:
        cur = "new"; steps = r.randint(1, 4)
        for _ in range(steps):
            t += r.randint(1, 50)
            nxt = r.choice(MOVES[cur]) if MOVES[cur] and r.random() > 0.12 else r.choice(STAGES)
            out.append({"lead": L["id"], "to": nxt, "at": t})
            if nxt in MOVES[cur]:
                cur = nxt
    out.sort(key=lambda e: e["at"])
    return out


def replies(s):
    """WhatsApp replies from leads: [{"lead", "day", "text"}]."""
    r = random.Random(f"replies2-{s}")
    texts = ["Yes interested, please call", "Send me the fee details", "Not now, maybe next month", "STOP", "Who is this?",
             "Can I join the weekend batch?", "Already joined somewhere else", "Please stop messaging"]
    return [{"lead": L["id"], "day": r.randint(0, 8), "text": r.choice(texts)} for L in leads(s)[:40] if r.random() < 0.45]


def events(s):
    """Today's webhook deliveries into YOUR flow (like Level 1, now all valid and signed): [{"event_id", "source", "name", "phone", "course"}]."""
    r = random.Random(f"ev2-{s}"); out = []
    for k in range(1, 25):
        n = r.choice(NAMES); p = _phone(r)
        out.append({"event_id": f"ev2-{int(s):02d}-{k:03d}", "source": r.choice(SOURCES), "name": r.choice([n, n.upper(), " " + n + " "]),
                    "phone": r.choice([p, "+91" + p, "+91 " + p[:5] + " " + p[5:], "0" + p]), "course": r.choice(["Starter batch", "Weekend batch", "Fast track", "One-to-one"]),
                    "budget": r.choice([0, 2000, 5000, 9000, 15000]), "start": r.choice(["this week", "this month", "later"])})
    for k in r.sample(range(len(out)), 3):
        out.insert(k + 1, dict(out[k]))                      # the sender retried
    return out


def llm(system, user):
    """Offline stand-in for a model that labels a reply: interested, not_now, stop, question or other."""
    if os.environ.get("LLM_API_KEY") and os.environ.get("LLM_API_URL"):
        body = {"model": os.environ.get("LLM_MODEL", ""), "max_tokens": 10, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        req = urllib.request.Request(os.environ["LLM_API_URL"], json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
        return json.load(urllib.request.urlopen(req, timeout=30))["choices"][0]["message"]["content"].strip().lower()
    t = user.lower()
    if re.search(r"\bstop\b", t): return "stop"
    if any(w in t for w in ("interested", "call", "join", "yes")): return "interested"
    if any(w in t for w in ("not now", "next month", "later", "already")): return "not_now"
    if "?" in t or "fee" in t: return "question"
    return "other"
