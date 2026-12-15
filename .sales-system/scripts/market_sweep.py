#!/usr/bin/env python3
"""
market_sweep.py — the daily brief's news sweep, planned, bounded and evidenced.

From 2026-10-29 to 2026-11-16 one live folder's daily brief carried no web news and no
newsletter summaries, and nothing noticed. Three causes, each closed here:

  1. Nothing enforced the sweep. run_integrity.py checked every other step's evidence;
     this one had none, was "run last and kept short", and printed nothing on a quiet
     morning — so a missing section looked exactly like a quiet one. The watchlist's
     last_checked had not moved since August. Now `--record` writes the evidence,
     run_integrity.py requires it (step `market_sweep`), and `--record` stamps
     last_checked on every watchlist row swept.
  2. Newsletters were never fetched. The sweep read "messages since the last brief",
     which meant the activity ingest, which excludes Gmail's Promotions category — where
     Gmail files nearly every newsletter. `--plan` builds the sweep's own query from the
     watchlist's Newsletter (and mail-delivered Feed) senders, with no category filter.
  3. The search budget left out what the user watches. Competitors were never searched,
     nor customers outside the renewal window, nor most prospects. `--plan` builds four
     groups — competitors, customers, prospects and market themes.

0.18.0 (template 2026-12-15) bounded it. The 0.16.0 plan put every account in a daily
tier, a weekday hash rotation, or an `overdue` tier; anything a run did not reach became
overdue and joined the next plan, so the plan grew with the backlog. In one folder with
548 prospect accounts (391 of them never-contacted leads) it reached 300+ searches a run
against a realistic 30–40, every unsearched item was a GAP, and the brief FAILED every
day — a failure that said only "the book is bigger than the budget". Now:

  * Every customer and prospect account gets a RELATIONSHIP CLASS from what the folder
    already holds (an open deal and how near its close date is, a contract and how near
    its renewal is, and for lead-only companies the lead registry's own touch fields:
    replied, reached and waiting, reached and gone cold, never contacted). Each class has
    a CADENCE in days (`news_sweep_cadence`), and any class can be `off`.
  * Competitors and Daily/Weekly watchlist themes are on cadences too.
  * A small HARD tier is always planned, budget or not: an account with a meeting today,
    and an account whose close date or renewal is within IMMINENT_DAYS once its last
    search is `news_sweep_window_days` old. Every search already looks back that window,
    so this is continuous coverage — no news on an imminent deal is ever missed — without
    re-reading the same three days daily. (Searching them every run is what made a
    quarter-end cluster of 25 closes eat the whole budget for two weeks in simulation.)
    Everything else is a candidate once its cadence has elapsed, scored (days since last
    searched / cadence) x class weight, and the plan takes the highest scores until the
    run's total reaches `news_sweep_budget`.
  * Due items beyond the budget are QUEUED — listed in the plan, never gaps. Their score
    keeps rising, so they come first on a later run.
  * `--begin`'s tripwire (overdue()) names only accounts at BEHIND_FACTOR x their cadence:
    the budget is genuinely too small for the book. `--plan` says how many searches a run
    the book needs at the configured cadences, so the fix (a bigger budget, a longer
    cadence, a class off) is visible before anything falls behind.

Commands:

  --plan    <project> [--meeting NAME ...] [--today D] [--json]
            What to read and search this run. Writes cache/market-sweep-plan.json so
            --record can compare what was done against what was due. The plan's `queue`
            key (top level, not inside `groups`) holds the queued and not-yet-due items.
  --record  <project> --json <payload.json | -> [--today D]
            The evidence. Payload (all keys optional except `searched`):
              {"newsletters": {"issues_read": 3, "senders": ["news@x.com"], "kept": 1},
               "searched": {"competitors": ["COMP-0001", ...],
                            "customers":   ["<key from the plan>", ...],
                            "prospects":   ["<key>", ...],
                            "themes":      ["WATCH-0007", ...]},
               "searches_run": {"competitors": 4, "customers": 6, ...},
               "kept": {"customers": 0, "prospects": 1, "competitors": 0, "themes": 0},
               "signals_logged": ["SIG-0042"]}
            Stores the run, advances last-searched per account, stamps last_checked on
            every watchlist row swept, and prints the coverage line. A queued item is not
            expected back and is never a gap.
  --line    <project>         the coverage line of the latest record
  --status  <project> [--json]  budget, queue, accounts behind their cadence, last run

Exit codes: 0 ok; 1 --record found plan items not covered (recorded anyway, reported as
gaps, and run_integrity fails the run on them); 2 usage.

Config (00-Config/config.md, flat keys, all optional — defaults shown):
  news_sweep_required: true            news_sweep_window_days: 3
  news_sweep_newsletters: true         news_sweep_competitors: all     (all | off)
  news_sweep_customers: tiered         news_sweep_prospects: tiered    (tiered | daily | off)
  news_sweep_market_themes: true       news_sweep_customer_renewal_days: 90
  news_sweep_prospect_close_days: 60   news_sweep_prospect_top_n: 10
  news_sweep_quiet_morning: coverage_line   (coverage_line | silent)
  news_sweep_content_lens: label            (label | off)
  news_sweep_lead_statuses_excluded: passed to partner   (comma-separated lead statuses)
  news_sweep_budget: 30                     (web searches per run, all groups)
  news_sweep_cadence: competitor=2, closing=3, renewing=7, top_deal=3, past_close=3,
                      deal=7, engaged=7, customer=14, waiting=14, cold=30, new=45
                      (days between searches per class; `off` leaves a class out)
"""

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import activity_sync as A  # noqa: E402

RECORD = "market-sweep.json"
PLAN = "market-sweep-plan.json"
GROUPS = ("competitors", "customers", "prospects", "themes")
LABEL = {"competitors": "competitors", "customers": "customers", "prospects": "prospects",
         "themes": "market themes"}

CADENCE_DEFAULT = ("competitor=2, closing=3, renewing=7, top_deal=3, past_close=3, deal=7, "
                   "engaged=7, customer=14, waiting=14, cold=30, new=45")

DEFAULTS = {
    "news_sweep_required": "true",
    "news_sweep_window_days": "3",
    "news_sweep_newsletters": "true",
    "news_sweep_competitors": "all",
    "news_sweep_customers": "tiered",
    "news_sweep_prospects": "tiered",
    "news_sweep_market_themes": "true",
    "news_sweep_customer_renewal_days": "90",
    "news_sweep_prospect_close_days": "60",
    "news_sweep_prospect_top_n": "10",
    "news_sweep_quiet_morning": "coverage_line",
    "news_sweep_content_lens": "label",
    "news_sweep_lead_statuses_excluded": "passed to partner",
    "news_sweep_budget": "30",
    "news_sweep_cadence": CADENCE_DEFAULT,
}
# The order configure-project writes them and update-system adds them in.
KEY_ORDER = list(DEFAULTS)

THEME_KINDS = {"theme", "regulation", "technology", "publication", "person", "event"}
SOURCE_KINDS = {"newsletter", "feed"}
ACCOUNT_KINDS = {"account", "prospect"}
CLOSED_RENEWAL = {"churned", "renewed", "auto-renewed"}
LEAD_OUT = {"disqualified", "do not contact", "junk", "customer or partner"}
YES = {"yes", "true", "1", "y", "on"}

# ---- the budgeted, relationship-aware rotation (0.18.0)
#
# Classes, highest weight first. The weight only orders candidates that are already due;
# it never makes an account due sooner. Cadences come from `news_sweep_cadence`; the two
# watchlist classes take theirs from the watchlist row (Daily 1, Weekly 7, Monthly 30).
CLASS_WEIGHT = {"imminent": 2.0, "competitor": 1.5, "closing": 1.4, "renewing": 1.3, "top_deal": 1.3,
                "deal": 1.3, "engaged": 1.3, "theme": 1.2, "customer": 1.2, "watch": 1.1,
                "past_close": 1.0, "waiting": 1.0, "cold": 0.8, "new": 0.6}
CLASS_LABEL = {"imminent": "close or renewal inside 14 days", "competitor": "competitor", "closing": "deal closing soon",
               "renewing": "renewal in window", "top_deal": "top deal by amount",
               "deal": "open deal", "engaged": "lead replied", "theme": "watched theme",
               "customer": "customer", "watch": "watchlist account",
               "past_close": "close date passed", "waiting": "reached, awaiting reply",
               "cold": "reached, gone cold", "new": "never contacted"}
ROW_CADENCE = {"daily": 1, "weekly": 7, "monthly": 30, "quarterly": 90}
IMMINENT_DAYS = 14    # a close or renewal this near is never left uncovered, budget or not
ENGAGED_DAYS = 60     # an inbound reply within this many days makes a lead "engaged"
WAITING_DAYS = 45     # an outbound touch within this many days, no reply: "waiting"
BEHIND_FACTOR = 2     # --begin trips on accounts at this multiple of their cadence
ENGAGED_STATUSES = {"engaged", "qualified", "replied to sequence"}
SEQUENCE_STATUSES = {"in sequence"}   # a cadence tool is touching them: reached, waiting

# Terms that make a company-name query a news query rather than a homepage lookup.
LOOK_FOR = {
    "competitors": "funding, acquisition, product or pricing change, federal award, "
                   "leadership move",
    "customers": "breach or incident, leadership change, budget cut, reorganisation, "
                 "new mobile programme",
    "prospects": "breach or incident, leadership change, budget cut, reorganisation, "
                 "new mobile programme, RFP/RFI, contract award",
}
QUERY_TERMS = {
    "competitors": "funding OR acquisition OR launch OR pricing OR contract OR CEO",
    "customers": "mobile OR security OR breach OR CIO OR CISO OR budget",
    "prospects": "mobile OR security OR breach OR contract OR RFP OR CIO OR CISO",
}


# ------------------------------------------------------------------------- config

def cfg(root, key):
    """config_value with the shipped default, and a trailing `# comment` ignored —
    config.md documents the allowed values beside each key."""
    raw = A.config_value(root, key, DEFAULTS.get(key, ""))
    raw = re.sub(r"\s+#.*$", "", str(raw)).strip()
    return raw or DEFAULTS.get(key, "")


def cfg_bool(root, key):
    return cfg(root, key).lower() in YES


def cfg_int(root, key):
    try:
        return int(cfg(root, key))
    except ValueError:
        return int(DEFAULTS[key])


def required(root):
    return cfg_bool(root, "news_sweep_required")


def parse_cadences(raw):
    """`deal=7, new=off` -> {"deal": 7, "new": None, ...}. Every class in CADENCE_DEFAULT
    is present; a folder whose string predates a class gets that class's default, so a
    cadence line written for 0.16's prototype keeps working. None means off."""
    out = {}
    for part in (raw or "").split(","):
        if "=" not in part:
            continue
        k, v = (x.strip().lower() for x in part.split("=", 1))
        if v in ("off", "none", "never", "0"):
            out[k] = None
            continue
        try:
            out[k] = max(1, int(v))
        except ValueError:
            pass
    for part in CADENCE_DEFAULT.split(","):
        k, v = part.split("=")
        out.setdefault(k.strip(), int(v))
    return out


def cadences(root):
    return parse_cadences(cfg(root, "news_sweep_cadence"))


def excluded_lead_statuses(root):
    return {x.strip().lower() for x in cfg(root, "news_sweep_lead_statuses_excluded").split(",")
            if x.strip()}


# ---------------------------------------------------------------------- helpers

def now():
    return datetime.now(timezone.utc)


def D(v):
    s = str(v or "").strip()[:10]
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def norm(name):
    """Account key: the name a human would recognise as the same organisation.
    Cadence and last-searched are kept per account, not per record — one account with
    three deals and two leads is one search."""
    s = (name or "").lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z0-9& ]+", " ", s)
    s = re.sub(r"\b(inc|llc|ltd|corp|corporation|co|company|the|plc|gmbh|lp|llp)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def slot_of(key, n):
    """Stable, even hash bucket — the tie-break between equally due candidates. sha1
    rather than hash(): Python salts str hashes per process, and an order that reshuffles
    every run is not an order."""
    return int(hashlib.sha1(key.encode("utf-8")).hexdigest(), 16) % n


def rows(root, rel):
    i, rs = A._registry_rows(root, rel)
    return i, rs


def getter(i):
    return lambda r, c: (str(r[i[c]]).strip() if c in i and i[c] < len(r) and r[i[c]] is not None
                         else "")


def brief_slots(root):
    """The brief's weekdays in order (Mon=0)."""
    try:
        import run_integrity as R
        return sorted(R.brief_days(root))
    except Exception:
        return [0, 1, 2, 3, 4]


def load_record(root):
    return A.load_json(os.path.join(A.cache_dir(root), RECORD),
                       {"runs": [], "last_searched": {}, "first_run": ""})


def save_record(root, data):
    data["runs"] = data["runs"][-60:]
    A.save_json(os.path.join(A.cache_dir(root), RECORD), data)


def last_brief_date(root, today):
    """Where the newsletter query starts: the previous sweep's day, else the previous daily
    brief's, else the window. Inclusive of that day — a newsletter that landed at 07:00 on a
    day the brief ran at 06:30 has not been read."""
    rec = load_record(root)
    days = [r.get("date", "") for r in rec.get("runs", []) if r.get("date", "") < today.isoformat()]
    if days:
        return D(max(days))
    import glob
    have = []
    for p in glob.glob(os.path.join(root, "09-Briefs", "Daily", "*-daily-brief*.md")):
        m = re.match(r"(\d{4}-\d{2}-\d{2})", os.path.basename(p))
        if m and m.group(1) < today.isoformat():
            have.append(m.group(1))
    if have:
        return D(max(have))
    return today - timedelta(days=cfg_int(root, "news_sweep_window_days"))


# ------------------------------------------------------------------------ groups

def partner_names(root):
    i, rs = rows(root, "11-Partners/partners.csv")
    g = getter(i)
    return {norm(g(r, "name")) for r in rs if g(r, "name")}


def excluded_stages(root):
    try:
        import csvguard as G
        import floor_check as F
        return F.excluded_stages(G.load_field_map(root) or {})
    except Exception:
        return set()


def renewal_types(root):
    try:
        import csvguard as G
        import floor_check as F
        return F.renewal_marker(root, G.load_field_map(root) or {})
    except Exception:
        return {"renewal", "existing business"}


def meetings_today(root, today, extra=()):
    """Accounts with a meeting today: names the run passes (--meeting), plus meeting events
    dated today in the activity cache, mapped back to their deal's or lead's account."""
    out = {norm(x) for x in extra if norm(x)}
    t = today.isoformat()
    cache = A.load_json(A.cache_paths(root)[0], {})
    lc = A.load_json(A.lead_cache_path(root), {})
    opp_ids = {k for k, v in cache.items() if any(e.get("kind") == "meeting" and
                                                    (e.get("date") or "")[:10] == t for e in v)}
    lead_ids = {k for k, v in lc.items() if any(e.get("kind") == "meeting" and
                                                  (e.get("date") or "")[:10] == t for e in v)}
    if opp_ids:
        i, rs = rows(root, "07-Opportunities/opportunities.csv")
        g = getter(i)
        out |= {norm(g(r, "account_name")) for r in rs if g(r, "id") in opp_ids}
    if lead_ids:
        i, rs = rows(root, "06-Leads/leads.csv")
        g = getter(i)
        out |= {norm(g(r, "company")) for r in rs if g(r, "id") in lead_ids}
    out.discard("")
    return out


def watch_rows(root):
    i, rs = rows(root, "03-Market/watchlist.csv")
    g = getter(i)
    out = []
    for r in rs:
        if g(r, "enabled").lower() not in YES:
            continue
        out.append({"id": g(r, "id"), "term": g(r, "term"), "kind": g(r, "kind").lower(),
                    "lens": (g(r, "lens") or "deal").lower(), "cadence": g(r, "cadence").lower(),
                    "sources": [s.strip() for s in g(r, "sources").split(";") if s.strip()],
                    "linked_account": g(r, "linked_account"), "linked_id": g(r, "linked_id"),
                    "why": g(r, "why")})
    return out, bool(i)


def lead_class(states, today):
    """The relationship at a lead-only company, from every live lead there.
    states: (status, last_outbound, last_inbound) — the lead registry's own touch fields,
    which activity_sync --lead-touch writes. Most recent evidence wins:
      engaged  a reply within ENGAGED_DAYS, or a status that says they replied
      waiting  we reached out within WAITING_DAYS (or a sequence is running), no reply
      new      never an outbound, and every lead still New or blank
      cold     everything else: reached once, gone quiet."""
    ins = [s[2] for s in states if s[2]]
    outs = [s[1] for s in states if s[1]]
    if ins and (today - max(ins)).days <= ENGAGED_DAYS:
        return "engaged"
    if any(s[0] in ENGAGED_STATUSES for s in states):
        return "engaged"
    if outs and (today - max(outs)).days <= WAITING_DAYS:
        return "waiting"
    if any(s[0] in SEQUENCE_STATUSES for s in states):
        return "waiting"
    if not outs and not ins and all(s[0] in ("new", "") for s in states):
        return "new"
    return "cold"


def score_of(age, since_first, cadence, cls):
    """How overdue a candidate is, relative to its cadence, weighted by class. A
    never-searched account counts from the sweep's first run, floored at its cadence — so
    the whole book is not "due" by an unbounded amount the day the sweep is installed."""
    eff = age if age is not None else max(cadence, since_first if since_first is not None
                                          else cadence)
    return eff, eff / cadence * CLASS_WEIGHT.get(cls, 1.0)


def pick_budget(cands, room):
    """cands: (score, tiebreak, group, item). Highest score first, stable tiebreak.
    Returns (picked, queued)."""
    cands = sorted(cands, key=lambda x: (-x[0], x[1]))
    room = max(0, room)
    return cands[:room], cands[room:]


def build(root, today, meeting_names=()):
    """The four groups and the queue.

    groups[gk]: the items planned this run. Each: key, name, ids (records it stands for),
    tier (daily = always searched | rotation = due, within the budget), class, reason, query.
    queue: {"budget", "planned", "hard", "need_per_run", "queued": [...], "not_due": [...],
    "off": {class: n}} — queued items are due but beyond the budget, not_due ones were
    searched more recently than their cadence. Neither is a gap."""
    meet = meetings_today(root, today, meeting_names)
    rec = load_record(root)
    last = rec.get("last_searched", {})
    first = D(rec.get("first_run"))
    since_first = (today - first).days if first else None
    cad = cadences(root)
    budget = cfg_int(root, "news_sweep_budget")
    runs_per_week = max(1, len(brief_slots(root)))
    window = max(1, cfg_int(root, "news_sweep_window_days"))

    wl, has_wl = watch_rows(root)
    lens_mode = cfg(root, "news_sweep_content_lens").lower()
    groups = {g: [] for g in GROUPS}
    cands, notdue, off, need = [], [], Counter(), [0.0]

    def consider(gk, k, name, ids, cls, cadence, hard_reason, query, extra=None,
                 forced=""):
        """Route one item: hard tier, not due, off, or a scored candidate. `forced` (an
        imminent close or renewal) joins the hard tier whenever it is due on its cadence."""
        item = {"key": k, "name": name, "ids": ids, "class": cls, "query": query}
        item.update(extra or {})
        if hard_reason:
            item.update(tier="daily", reason=hard_reason)
            groups[gk].append(item)
            return
        if cadence is None:
            off[cls] += 1
            return
        # Searches a run this item needs, at most one: a 1-day cadence on a weekday brief
        # is one search a run, not 1.4.
        need[0] += min(1.0, 7.0 / runs_per_week / cadence)
        ls = D(last.get(f"{gk}:{k}"))
        age = (today - ls).days if ls else None
        item.update(age=age, cadence=cadence)
        if forced and (age is None or age >= cadence):
            seen = f"last searched {age}d ago" if age is not None else "never searched"
            item.update(tier="daily", reason=f"{forced}; {seen}, covered every {cadence}d")
            groups[gk].append(item)
            return
        # An imminent item is also a candidate from the day after its last search, so the
        # budget's spare room spreads a cluster of them across runs instead of all of them
        # coming due — and forced — on the same day.
        early = 1 if forced else cadence
        if age is not None and age < early:
            item.update(tier="not_due",
                        reason=f"next due {(ls + timedelta(days=cadence)).isoformat()}")
            notdue.append((gk, item))
            return
        eff, score = score_of(age, since_first, cadence, cls)
        item["score"] = round(score, 2)
        item["eff_age"] = eff
        cands.append((score, slot_of(f"{gk}:{k}", 9973), gk, item))

    # ---- competitors: every row, on the competitor cadence (default every run)
    if cfg(root, "news_sweep_competitors").lower() != "off":
        i, rs = rows(root, "04-Competitors/competitors.csv")
        g = getter(i)
        for r in rs:
            if not g(r, "name"):
                continue
            consider("competitors", g(r, "id") or norm(g(r, "name")), g(r, "name"),
                     [g(r, "id")], "competitor", cad.get("competitor"), "",
                     f"\"{g(r, 'name')}\" {QUERY_TERMS['competitors']}",
                     {"aliases": g(r, "aliases")})

    # ---- customers: active contracts in renewals (customers registry when renewals is off)
    cust = {}
    cmode = cfg(root, "news_sweep_customers").lower()
    rdays = cfg_int(root, "news_sweep_customer_renewal_days")
    if cmode != "off":
        i, rs = rows(root, "08-Renewals/renewals.csv")
        g = getter(i)
        for r in rs:
            name = g(r, "account_name")
            if not name or g(r, "status").lower() in CLOSED_RENEWAL:
                continue
            end = D(g(r, "contract_end_date"))
            if end and end < today:
                continue
            c = cust.setdefault(norm(name), {"name": name, "ids": [], "end": None})
            c["ids"].append(g(r, "id"))
            if end and (c["end"] is None or end < c["end"]):
                c["end"] = end
        if not rs:
            i, rs = rows(root, "02-Context/Customers/customers.csv")
            g = getter(i)
            for r in rs:
                name = g(r, "account_name")
                end = D(g(r, "contract_end"))
                if not name or (end and end < today):
                    continue
                c = cust.setdefault(norm(name), {"name": name, "ids": [], "end": end})
                c["ids"].append(g(r, "id"))

    # ---- prospects: open opportunities (not excluded stages, not renewals, not partners)
    #      and leads not disqualified or in an excluded status
    pros = {}
    pmode = cfg(root, "news_sweep_prospects").lower()
    partners = set()
    if pmode != "off":
        skip = excluded_stages(root)
        renew = renewal_types(root)
        partners = partner_names(root)
        i, rs = rows(root, "07-Opportunities/opportunities.csv")
        g = getter(i)
        for r in rs:
            name, stage = g(r, "account_name"), g(r, "stage")
            if not name or stage.startswith("Closed") or stage.lower() in skip:
                continue
            if g(r, "type").lower() in renew or norm(name) in partners:
                continue
            k = norm(name)
            if k in cust:
                continue
            try:
                amt = float((g(r, "converted_amount") or g(r, "amount") or "0").replace(",", ""))
            except ValueError:
                amt = 0.0
            close = D(g(r, "close_date"))
            p = pros.setdefault(k, {"name": name, "ids": [], "close": None, "amount": 0.0})
            p["ids"].append(g(r, "id"))
            p["deal"] = True
            p["amount"] = max(p["amount"], amt)
            if close and (p["close"] is None or close < p["close"]):
                p["close"] = close
        top = sorted(pros, key=lambda k: -pros[k]["amount"])[:cfg_int(root, "news_sweep_prospect_top_n")]
        top = {k for k in top if pros[k]["amount"] > 0}
        lead_skip = LEAD_OUT | excluded_lead_statuses(root)
        i, rs = rows(root, "06-Leads/leads.csv")
        g = getter(i)
        for r in rs:
            name = g(r, "company")
            st = g(r, "status").lower()
            if not name or st in lead_skip or g(r, "converted_opp_id"):
                continue
            k = norm(name)
            if not k or k in cust or k in partners:
                continue
            p = pros.setdefault(k, {"name": name, "ids": [], "close": None, "amount": 0.0})
            p["ids"].append(g(r, "id"))
            p.setdefault("leads", []).append(
                (st, D(g(r, "last_outbound_date")), D(g(r, "last_inbound_date"))))
    else:
        top = set()

    # ---- watchlist Account / Prospect rows fold into those groups. The row's own cadence
    #      applies when it is shorter than the account's class cadence.
    wl_cad = {}
    for w in wl:
        if w["kind"] not in ACCOUNT_KINDS:
            continue
        name = w["linked_account"] or w["term"]
        k = norm(name)
        if not k:
            continue
        if k in cust or (w["kind"] == "account" and k not in pros):
            if cmode == "off":
                continue
            c = cust.setdefault(k, {"name": name, "ids": [], "end": None})
            c["ids"].append(w["id"])
        else:
            if pmode == "off":
                continue
            p = pros.setdefault(k, {"name": name, "ids": [], "close": None, "amount": 0.0})
            p["ids"].append(w["id"])
            p["watch"] = True
        rc = ROW_CADENCE.get(w["cadence"], 14)
        wl_cad[k] = min(wl_cad.get(k, rc), rc)

    def with_watch(k, cls, c):
        """The watchlist row's cadence wins only when it is shorter; an account whose class
        is off stays off unless the user put it on the watchlist."""
        wc = wl_cad.get(k)
        if wc is not None and (c is None or wc < c):
            return "watch", wc
        return cls, c

    for k, c in sorted(cust.items()):
        hard, forced, cls = "", "", "customer"
        days = (c["end"] - today).days if c["end"] else None
        if k in meet:
            hard = "meeting today"
        if days is not None and days <= rdays:
            cls = "renewing"
        cc = cad.get(cls)
        if cmode == "daily":
            cc = 1
        cls, cc = with_watch(k, cls, cc)
        if days is not None and days <= IMMINENT_DAYS:
            forced = f"renewal {c['end'].isoformat()} (inside {IMMINENT_DAYS} days)"
            cls, cc = "imminent", min(window, cc or window)
        consider("customers", k, c["name"], c["ids"], cls, cc, hard,
                 f"\"{c['name']}\" {QUERY_TERMS['customers']}",
                 {"renewal": c["end"].isoformat() if c["end"] else ""}, forced)

    if pmode != "off":
        cdays = cfg_int(root, "news_sweep_prospect_close_days")
        for k, p in sorted(pros.items()):
            hard = ""
            days = (p["close"] - today).days if p["close"] else None
            if p.get("deal"):
                if days is not None and 0 <= days <= cdays:
                    cls = "closing"
                elif days is not None and days < 0:
                    cls = "past_close"
                elif k in top:
                    cls = "top_deal"
                else:
                    cls = "deal"
            elif p.get("leads"):
                cls = lead_class(p["leads"], today)
            else:
                cls = "watch"           # a watchlist row and nothing else
            forced = ""
            if k in meet:
                hard = "meeting today"
            cc = cad.get(cls) if cls != "watch" else None
            if pmode == "daily":
                cc = 1
            cls, cc = with_watch(k, cls, cc)
            if p.get("deal") and days is not None and 0 <= days <= IMMINENT_DAYS:
                forced = f"closing {p['close'].isoformat()} (inside {IMMINENT_DAYS} days)"
                cls, cc = "imminent", min(window, cc or window)
            consider("prospects", k, p["name"], p["ids"], cls, cc, hard,
                     f"\"{p['name']}\" {QUERY_TERMS['prospects']}",
                     {"close": p["close"].isoformat() if p["close"] else ""}, forced)

    # ---- market themes: Daily and Weekly subject rows, on the row's own cadence
    if cfg_bool(root, "news_sweep_market_themes"):
        for w in wl:
            if w["kind"] not in THEME_KINDS or w["cadence"] not in ("daily", "weekly"):
                continue
            if w["lens"] == "content" and lens_mode == "off":
                continue
            consider("themes", w["id"], w["term"], [w["id"]], "theme",
                     ROW_CADENCE[w["cadence"]], "", w["term"],
                     {"lens": w["lens"], "row": f"watchlist {w['kind']}, {w['cadence']}"})
        # A web Feed is a source, not a subject: checked for anything touching the other
        # groups, with a site-restricted search. A mail-delivered Feed is read with the
        # newsletters instead.
        for w in wl:
            if w["kind"] != "feed" or w["cadence"] not in ("daily", "weekly"):
                continue
            web = [s for s in w["sources"] if "@" not in s]
            if not web or any("@" in s for s in w["sources"]):
                continue
            sites = " OR ".join("site:" + re.sub(r"^https?://", "", s).split("/")[0] for s in web)
            consider("themes", w["id"], w["term"], [w["id"]], "theme",
                     ROW_CADENCE[w["cadence"]], "", sites,
                     {"lens": w["lens"], "row": f"watchlist feed, {w['cadence']}"})

    # ---- the budget: hard items always, then the highest-scoring due candidates
    hard_n = sum(len(v) for v in groups.values())
    picked, queued = pick_budget(cands, budget - hard_n)
    for _, _, gk, item in picked:
        item["tier"] = "rotation"
        age = (f"last searched {item['age']}d ago" if item["age"] is not None
               else "never searched")
        item["reason"] = (f"due: {age}, cadence {item['cadence']}d "
                          f"({item.get('row') or CLASS_LABEL.get(item['class'], item['class'])})")
        groups[gk].append(item)
    queue = {"budget": budget, "hard": hard_n, "planned": hard_n + len(picked),
             "need_per_run": round(need[0] + hard_n, 1), "slack": 7 - runs_per_week,
             "queued": [], "not_due": [],
             "off": dict(off)}
    for _, _, gk, item in queued:
        item["tier"] = "queued"
        item["reason"] = "due, beyond this run's budget"
        queue["queued"].append(dict(item, group=gk))
    for gk, item in notdue:
        queue["not_due"].append(dict(item, group=gk))

    # ---- newsletters: their own query, every Gmail category (mail, not web searches —
    #      outside the budget)
    news = {"enabled": cfg_bool(root, "news_sweep_newsletters"), "rows": [], "query": "",
            "since": ""}
    if news["enabled"]:
        senders, ids = [], []
        for w in wl:
            if w["kind"] not in SOURCE_KINDS:
                continue
            mail = [s for s in w["sources"] if "@" in s]
            if not mail:
                continue          # a web Feed: searched as a source, not fetched by mail
            senders += mail
            ids.append(w["id"])
            news["rows"].append({"id": w["id"], "name": w["term"], "senders": mail})
        if senders:
            since = last_brief_date(root, today)
            news["since"] = since.isoformat()
            news["query"] = (f"from:({' OR '.join(dict.fromkeys(senders))}) "
                             f"after:{since.strftime('%Y/%m/%d')}")
    return groups, news, has_wl, queue


def behind(queue, since_first=None):
    """Queued items at BEHIND_FACTOR x their cadence or more: the budget is too small for
    the book at these cadences. A never-searched item counts from the sweep's first run.
    The days a week with no brief are allowed on top — on a Monday a 2-day cadence is
    three days old from the weekend alone, which is the calendar, not a shortfall."""
    slack = queue.get("slack", 0)
    out = []
    for x in queue.get("queued") or []:
        age = x.get("age")
        eff = age if age is not None else since_first
        if eff is not None and eff >= BEHIND_FACTOR * (x.get("cadence") or 1) + slack:
            out.append(x)
    return out


def book_breakdown(groups, queue):
    allx = [x for gk in ("customers", "prospects") for x in groups[gk]] + \
        [x for x in queue.get("queued", []) + queue.get("not_due", [])
         if x.get("group") in ("customers", "prospects")]
    byc = Counter(x["class"] for x in allx)
    bits = [f"{byc[c]} {CLASS_LABEL[c]}" for c in CLASS_LABEL if byc.get(c)]
    bits += [f"{n} {CLASS_LABEL.get(c, c)} (off)" for c, n in sorted((queue.get("off") or {}).items())]
    return bits


def plan(root, today, meeting_names=(), as_json=False):
    groups, news, has_wl, queue = build(root, today, meeting_names)
    window = cfg_int(root, "news_sweep_window_days")
    out = {"date": today.isoformat(), "planned_at": now().isoformat(timespec="seconds"),
           "window_days": window, "since": (today - timedelta(days=window)).isoformat(),
           "newsletters": news, "groups": groups, "queue": queue, "watchlist": has_wl,
           "content_lens": cfg(root, "news_sweep_content_lens"),
           "quiet_morning": cfg(root, "news_sweep_quiet_morning")}
    A.save_json(os.path.join(A.cache_dir(root), PLAN), out)
    if as_json:
        print(json.dumps(out, indent=1))
        return 0
    print(f"news sweep plan {today.isoformat()} — window {window} days "
          f"(since {out['since']}); {queue['planned']} web search(es) planned, "
          f"budget {queue['budget']}")
    if not has_wl:
        print("  no watchlist: no newsletter or theme sweep. Competitor, customer and prospect "
              "searches still run from their registries.")
    if news["enabled"]:
        if news["query"]:
            print(f"\nNEWSLETTERS — {len(news['rows'])} source(s). Search mail with exactly this "
                  "query (no category filter — Gmail files newsletters in Promotions), then open "
                  "every issue with get_thread/get_message and read the body:")
            print(f"  {news['query']}")
        else:
            print("\nNEWSLETTERS — no enabled Newsletter rows with a sender address.")
    else:
        print("\nNEWSLETTERS — off (news_sweep_newsletters: false)")
    for gk in GROUPS:
        items = groups[gk]
        nd = sum(1 for x in items if x["tier"] == "daily")
        nr = sum(1 for x in items if x["tier"] == "rotation")
        nq = sum(1 for x in queue["queued"] if x["group"] == gk)
        nn = sum(1 for x in queue["not_due"] if x["group"] == gk)
        head = f"\n{LABEL[gk].upper()} — {len(items)} to search"
        bits = []
        if nd:
            bits.append(f"{nd} always (a meeting today, or a close or renewal inside "
                        f"{IMMINENT_DAYS} days)")
        if nr:
            bits.append(f"{nr} due")
        if nq:
            bits.append(f"{nq} queued for a later run")
        if nn:
            bits.append(f"{nn} not yet due")
        if bits:
            head += " (" + "; ".join(bits) + ")"
        print(head)
        if gk in LOOK_FOR and items:
            print(f"  look for: {LOOK_FOR[gk]}")
        for x in items:
            lens = f" [lens {x['lens']}]" if x.get("lens") in ("content", "both") else ""
            print(f"  {x['key']:<28} {x['name'][:40]:<40} {x['tier']:<8} {x['reason']}{lens}")
    print(f"\nBUDGET — {queue['budget']} web search(es) a run, all groups; {queue['hard']} "
          f"always-searched, the rest the most overdue for their cadence.")
    bits = book_breakdown(groups, queue)
    if bits:
        print("  book by relationship: " + ", ".join(bits))
    need = queue["need_per_run"]
    if need > queue["budget"]:
        print(f"  at these cadences the book needs ~{need:g} searches a run; the budget is "
              f"{queue['budget']}. Accounts will run late until news_sweep_budget rises or "
              "news_sweep_cadence lengthens (or sets a class off).")
    if queue["hard"] > queue["budget"]:
        print(f"  the always-searched tier alone ({queue['hard']}) is over the budget: every "
              "one of them is still planned.")
    if queue["queued"]:
        top = sorted(queue["queued"], key=lambda x: -x.get("score", 0))[:6]
        print(f"  queued (due, beyond this run's budget — not a gap): {len(queue['queued'])}; "
              "next up: " + ", ".join(x["name"] for x in top))
    print("\nRecord what was done with --record; the keys above are what it expects back. "
          "Queued items are not expected.")
    return 0


# ----------------------------------------------------------------------- record

def stamp_watchlist(root, ids, today):
    """last_checked on every watchlist row swept, whether or not it produced anything —
    a clock frozen since August would have flagged the silent sweep months ago."""
    ids = {x for x in ids if x}
    if not ids:
        return 0
    try:
        import csvguard as G
        schema = G.schema_by_registry(root, "market_watchlist")
        path = G.resolve_path(os.path.join(root, schema["path"]), root)
        if not os.path.exists(path):
            return 0
        header, rs = G.read_table(path, schema)
        i = {h: k for k, h in enumerate(header)}
        if "last_checked" not in i:
            return 0
        n = 0
        for r in rs:
            if r[i["id"]] in ids and r[i["last_checked"]] != today.isoformat():
                r[i["last_checked"]] = today.isoformat()
                if "last_updated" in i:
                    r[i["last_updated"]] = today.isoformat()
                n += 1
        if n:
            G.write_table(path, header, rs, schema=schema, root=root, backup=True)
        return n
    except Exception as e:  # never lose the record over a stamp
        print(f"warning: could not stamp watchlist last_checked: {e}", file=sys.stderr)
        return 0


def coverage_line(run):
    nl = run.get("newsletters") or {}
    c = run.get("counts") or {}
    kept = sum((run.get("kept") or {}).values()) + (nl.get("kept") or 0)
    bits = []
    if nl.get("enabled", True):
        bits.append(f"{nl.get('issues_read', 0)} newsletter issue(s) read")
    for gk in GROUPS:
        g = c.get(gk) or {}
        if not g.get("planned") and not g.get("searched"):
            continue
        if gk in ("customers", "prospects"):
            bits.append(f"{g.get('searched', 0)} {LABEL[gk]} searched "
                        f"({g.get('daily', 0)} daily, {g.get('rotation', 0)} rotated)")
        else:
            bits.append(f"{g.get('searched', 0)} {LABEL[gk]} searched")
    tail = f"{kept} item(s) kept" if kept else "nothing passed"
    gaps = run.get("gaps") or {}
    gap_n = sum(len(v) for v in gaps.values())
    if gap_n:
        tail += f"; {gap_n} planned search(es) not done"
    if run.get("queued"):
        tail += f"; {run['queued']} due item(s) queued for later runs"
    return "News sweep: " + ", ".join(bits) + " — " + tail + "."


def record(root, payload, today):
    data = load_record(root)
    pl = A.load_json(os.path.join(A.cache_dir(root), PLAN), {})
    if pl.get("date") != today.isoformat() or "queue" not in pl:
        groups, news, _, queue = build(root, today)
        pl = {"date": today.isoformat(), "groups": groups, "newsletters": news, "queue": queue}
    queue = pl.get("queue") or {}
    budget = int(queue.get("budget") or cfg_int(root, "news_sweep_budget"))
    # Keys the book knows: planned, queued or not yet due. An extra search on one of these
    # (a queued account the run had time for) is credited; an unknown key is a typo.
    known = {gk: {x["key"] for x in pl["groups"].get(gk, [])} for gk in GROUPS}
    for x in (queue.get("queued") or []) + (queue.get("not_due") or []):
        known.setdefault(x.get("group"), set()).add(x["key"])
    searched = payload.get("searched") or {}
    nl_in = payload.get("newsletters") or {}
    counts, gaps, credit, extras, unknown = {}, {}, {}, [], []
    for gk in GROUPS:
        planned = pl["groups"].get(gk, [])
        done = set(searched.get(gk) or [])
        pk = {x["key"] for x in planned}
        missing = sorted(pk - done)
        if missing:
            gaps[gk] = missing
        credit[gk] = done & pk
        for k in sorted(done - pk):
            (extras if k in known.get(gk, set()) else unknown).append((gk, k))
        counts[gk] = {"planned": len(planned), "searched": len(done & pk),
                      "daily": sum(1 for x in planned if x["key"] in done and x["tier"] == "daily"),
                      "rotation": sum(1 for x in planned if x["key"] in done and
                                      x["tier"] != "daily"),
                      "extra": 0}
    # A run claiming far more searches than any run can do did not do them. On 2026-12-09
    # one folder recorded 554 prospects "searched" to clear its gaps, which then marked the
    # whole book fresh. A few extras (a queued account the run had time for) are normal and
    # credited; more than a whole budget's worth beyond the plan is not credible, and none
    # of them are.
    room = budget
    warn = ""
    if len(extras) > room:
        warn = (f"{len(extras)} search(es) reported beyond the plan, more than a whole budget "
                f"({budget}) — none of them were credited. Report only searches actually run.")
    else:
        for gk, k in extras:
            credit[gk].add(k)
            counts[gk]["extra"] += 1
            counts[gk]["searched"] += 1
    for gk in GROUPS:
        for k in credit[gk]:
            data["last_searched"][f"{gk}:{k}"] = today.isoformat()
    news_planned = pl.get("newsletters") or {}
    nl = {"enabled": bool(news_planned.get("enabled", True)),
          "query": news_planned.get("query", ""),
          "sources": len(news_planned.get("rows") or []),
          "issues_read": int(nl_in.get("issues_read") or 0),
          "kept": int(nl_in.get("kept") or 0),
          "senders": nl_in.get("senders") or []}
    # A planned newsletter query with no `newsletters` block in the payload was not run:
    # "0 issues read" has to be said, not implied by an absent key.
    if nl["enabled"] and nl["query"] and not payload.get("newsletters"):
        gaps["newsletters"] = ["newsletter query not reported"]
    queued_left = len({(x.get("group"), x["key"]) for x in queue.get("queued") or []}
                      - {(gk, k) for gk in GROUPS for k in credit[gk]})
    run = {"date": today.isoformat(), "recorded_at": now().isoformat(timespec="seconds"),
           "newsletters": nl, "counts": counts, "gaps": gaps,
           "budget": budget, "queued": queued_left,
           "searches_run": payload.get("searches_run") or {},
           "kept": payload.get("kept") or {},
           "signals_logged": payload.get("signals_logged") or []}
    if warn or unknown:
        run["warnings"] = ([warn] if warn else []) + \
            ([f"{len(unknown)} key(s) not in the book: "
              + ", ".join(f"{g}:{k}" for g, k in unknown[:6])] if unknown else [])
    # Watchlist rows swept: every newsletter source queried, every theme searched, every
    # folded Account/Prospect row whose account was searched.
    swept = set()
    if nl["enabled"] and nl["query"] and payload.get("newsletters"):
        swept |= {r["id"] for r in news_planned.get("rows") or []}
    swept |= credit["themes"]
    for gk in ("customers", "prospects"):
        items = pl["groups"].get(gk, []) + [x for x in queue.get("queued") or []
                                             if x.get("group") == gk]
        for x in items:
            if x["key"] in credit[gk]:
                swept |= {i for i in x["ids"] if str(i).startswith("WATCH")}
    run["watchlist_stamped"] = stamp_watchlist(root, swept, today)
    run["line"] = coverage_line(run)
    if not data.get("first_run"):
        data["first_run"] = today.isoformat()
    data["runs"].append(run)
    save_record(root, data)
    print(run["line"])
    if run["watchlist_stamped"]:
        print(f"watchlist last_checked stamped on {run['watchlist_stamped']} row(s)")
    for w in run.get("warnings", []):
        print(f"WARNING: {w}")
    for gk, miss in gaps.items():
        print(f"GAP: {LABEL.get(gk, gk)} planned but not done: {', '.join(miss[:8])}"
              + (" …" if len(miss) > 8 else ""))
    return 1 if gaps else 0


# ----------------------------------------------------------------------- status

def behind_now(root, today):
    data = load_record(root)
    first = D(data.get("first_run"))
    groups, _, _, queue = build(root, today)
    return groups, queue, behind(queue, (today - first).days if first else None), first


def overdue(root, today):
    """Accounts behind their search cadence (BEHIND_FACTOR x or more), for
    run_integrity --begin. Empty until the sweep has recorded a run."""
    data = load_record(root)
    if not D(data.get("first_run")):
        return []
    _, _, b, _ = behind_now(root, today)
    return [x["name"] for x in sorted(b, key=lambda x: -x.get("score", 0))]


def latest(root):
    runs = load_record(root).get("runs") or []
    return runs[-1] if runs else None


def status(root, today, as_json=False):
    last = latest(root)
    groups, queue, b, first = behind_now(root, today)
    if not first:
        b = []
    out = {"last_run": last.get("date") if last else None,
           "last_line": last.get("line") if last else None,
           "budget": queue["budget"], "planned_today": queue["planned"],
           "need_per_run": queue["need_per_run"], "queued": len(queue["queued"]),
           "not_due": len(queue["not_due"]), "off": queue["off"],
           "behind": [x["name"] for x in b], "required": required(root)}
    if as_json:
        print(json.dumps(out))
        return 0
    print(f"last sweep: {out['last_run'] or 'never'}")
    if last:
        print(f"  {last['line']}")
    print(f"budget {out['budget']} search(es) a run; today's plan {out['planned_today']}; "
          f"the book needs ~{out['need_per_run']:g} a run at these cadences")
    print(f"queued (due, beyond the budget): {out['queued']}; not yet due: {out['not_due']}"
          + ("; off: " + ", ".join(f"{n} {CLASS_LABEL.get(c, c)}" for c, n in out["off"].items())
             if out["off"] else ""))
    print(f"behind their cadence ({BEHIND_FACTOR}x or more): "
          + (", ".join(out["behind"][:12]) + (" …" if len(out["behind"]) > 12 else "")
             if out["behind"] else "none"))
    bits = book_breakdown(groups, queue)
    if bits:
        print("book by relationship: " + ", ".join(bits))
    return 0


# ------------------------------------------------------------------- config add

def missing_config_keys(root):
    p = os.path.join(root, "00-Config", "config.md")
    try:
        text = open(p, encoding="utf-8").read()
    except OSError:
        return None
    return [k for k in KEY_ORDER if not re.search(rf"^\s*-?\s*{re.escape(k)}\s*:", text, re.M)]


CONFIG_NOTES = {
    "news_sweep_competitors": "all | off",
    "news_sweep_customers": "tiered | daily | off",
    "news_sweep_prospects": "tiered | daily | off",
    "news_sweep_quiet_morning": "coverage_line | silent",
    "news_sweep_content_lens": "label | off",
    "news_sweep_lead_statuses_excluded": "comma-separated lead statuses left out of the "
                                         "prospect sweep",
    "news_sweep_budget": "web searches per run, all groups; a meeting today and a close or "
                         f"renewal inside {IMMINENT_DAYS} days are never left uncovered, the "
                         "rest go most overdue first",
    "news_sweep_cadence": "days between searches by relationship class; class=off leaves "
                          "a class out",
}


def config_block(keys=None):
    keys = keys or KEY_ORDER
    lines = []
    for k in keys:
        note = CONFIG_NOTES.get(k)
        lines.append(f"- {k}: {DEFAULTS[k]}" + (f"   # {note}" if note else ""))
    return "\n".join(lines)


def add_config_keys(root, dry=False):
    """Add any missing news_sweep_* key with its default to config.md — appended under a
    '### News sweep (daily brief)' heading, never rewriting what is there."""
    miss = missing_config_keys(root)
    if miss is None or not miss:
        return miss or []
    if dry:
        return miss
    p = os.path.join(root, "00-Config", "config.md")
    text = open(p, encoding="utf-8").read()
    block = config_block(miss)
    if "### News sweep" not in text:
        block = "\n### News sweep (daily brief)\n\n" + block
    with open(p, "w", encoding="utf-8") as f:   # truncate-and-write: no unlink needed
        f.write(text.rstrip("\n") + "\n" + block + "\n")
    return miss


# ------------------------------------------------------------------------- main

def selftest():
    fails = []
    keys = [f"acct{i}" for i in range(500)]
    counts = [0] * 5
    for k in keys:
        counts[slot_of(k, 5)] += 1
    if max(counts) - min(counts) > 40:
        fails.append(f"tiebreak uneven: {counts}")
    if slot_of("acme", 5) != slot_of("acme", 5):
        fails.append("tiebreak not stable")
    if norm("Acme, Inc.") != norm("ACME Inc") or norm("The Acme Company") != "acme":
        fails.append(f"norm: {norm('Acme, Inc.')!r} {norm('The Acme Company')!r}")
    t = date(2026, 12, 15)
    for states, want in [
            ([("working", t - timedelta(days=10), None)], "waiting"),
            ([("working", t - timedelta(days=20), t - timedelta(days=5))], "engaged"),
            ([("new", None, None)], "new"),
            ([("", None, None), ("new", None, None)], "new"),
            ([("working", t - timedelta(days=90), None)], "cold"),
            ([("working", None, None)], "cold"),
            ([("in sequence", None, None)], "waiting"),
            ([("replied to sequence", None, None)], "engaged"),
            ([("new", t - timedelta(days=200), t - timedelta(days=100))], "cold")]:
        if lead_class(states, t) != want:
            fails.append(f"lead_class {states!r} -> {lead_class(states, t)}, want {want}")
    pk, qd = pick_budget([(1.0, 2, "p", "a"), (3.0, 1, "p", "b"), (2.0, 3, "c", "c")], 2)
    if [x[3] for x in pk] != ["b", "c"] or [x[3] for x in qd] != ["a"]:
        fails.append("pick_budget order")
    if pick_budget([(1.0, 1, "p", "a")], -3) != ([], [(1.0, 1, "p", "a")]):
        fails.append("pick_budget negative room")
    c = parse_cadences("deal=5, new=off, bogus=x")
    if c["deal"] != 5 or c["new"] is not None or c["cold"] != 30 or c["competitor"] != 2:
        fails.append(f"parse_cadences {c}")
    if parse_cadences("deal=7, engaged=7, customer=14, waiting=14, cold=30, new=45")["closing"] != 3:
        fails.append("a 0.16 prototype cadence line must get the new classes' defaults")
    q = {"queued": [{"age": 28, "cadence": 14}, {"age": 27, "cadence": 14},
                    {"age": None, "cadence": 45}]}
    if len(behind(q, 89)) != 1 or len(behind(q, 90)) != 2:
        fails.append("behind threshold")
    q = {"slack": 2, "queued": [{"age": 5, "cadence": 2}, {"age": 6, "cadence": 2}]}
    if len(behind(q)) != 1:
        fails.append("behind must allow the days with no brief")
    for f in fails:
        print("FAIL", f)
    print("selftest ok" if not fails else f"{len(fails)} failure(s)")
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan"); ap.add_argument("--record"); ap.add_argument("--line")
    ap.add_argument("--status"); ap.add_argument("--add-config")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--meeting", action="append", default=[])
    ap.add_argument("--json", nargs="?", const=True, default=None)
    ap.add_argument("--today")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    today = D(a.today) or date.today()
    if a.selftest:
        return selftest()
    if a.plan:
        return plan(os.path.abspath(a.plan), today, a.meeting, a.json is True)
    if a.record:
        if not isinstance(a.json, str):
            print("--record needs --json <payload file | ->", file=sys.stderr)
            return 2
        raw = sys.stdin.read() if a.json == "-" else (
            open(a.json, encoding="utf-8").read() if os.path.exists(a.json) else a.json)
        try:
            payload = json.loads(raw)
        except ValueError as e:
            print(f"payload is not JSON: {e}", file=sys.stderr)
            return 2
        return record(os.path.abspath(a.record), payload, today)
    if a.line:
        r = latest(os.path.abspath(a.line))
        print(r["line"] if r else "News sweep: no run recorded.")
        return 0
    if a.status:
        return status(os.path.abspath(a.status), today, a.json is True)
    if a.add_config:
        miss = add_config_keys(os.path.abspath(a.add_config), a.dry_run)
        if miss is None:
            print("no 00-Config/config.md")
            return 1
        print(("would add: " if a.dry_run else "added: ") + ", ".join(miss) if miss
              else "news_sweep keys already present")
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
