#!/usr/bin/env python3
"""
forecast_payload.py — build the standard forecast payload from the folder, so a weekly run
stops rebuilding it by hand.

Until this existed every run assembled the payload in a throwaway script: deal lists typed
out from a query, totals recomputed by hand, a strip pass to take prose off the page and an
inject pass to splice in tables the renderer did not support. Each week's script was a
little different, and nothing checked that this week's arithmetic was last week's.

What it does is the arithmetic. What it leaves alone is the judgement:

  computed here    every total, by track and forecast category; goal attainment and gap;
                   coverage; closed won in the period; the engagement table with a
                   facts-only "where it stands"; the renewal coverage bar; per-owner open
                   pipeline; the segment tables; owner changes since the last forecast of
                   the same cadence; the snapshot row.
  left to you      the headline sentence, alerts, narratives, anything richer in "where it
                   stands" than the record supports, the renewal at-risk reasons, and
                   whether any of the numbers are wrong. Hand those over with --merge.

Usage:
  forecast_payload.py --build <project> --out payload.json [--as-of YYYY-MM-DD]
                      [--cadence Weekly] [--merge judgement.json]
                      [--artifact 09-Briefs/Forecast/<file>.html]
  forecast_payload.py --snapshot-row <payload.json>          # JSON for csvguard --append
  forecast_payload.py --add-config <project> [--dry-run]     # write missing forecast_* keys
  forecast_payload.py --check-config <project>

--build prints a report for the person running the forecast — exclusions, unconverted
records, untagged deals, owner changes, the by-owner line for the snapshot notes. None of
it goes on the page. The payload carries the same report under "_internal", which the
renderer never prints.

Exit codes: 0 fine, 1 something needs a human (reported), 2 usage error.
"""

import argparse
import json
import os
import re
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import csvguard as G  # noqa: E402

# ------------------------------------------------------------------------- config

DEFAULTS = {
    "forecast_layout": "full",
    "forecast_by_rep": "cards",
    "segment_split": "unasked",
    "forecast_segment_tables": "false",
    "forecast_segment_window": "quarter",
    "forecast_exclude_stages": "none",
}
KEY_ORDER = list(DEFAULTS)
CONFIG_NOTES = {
    "forecast_layout": "full | numbers_only",
    "forecast_by_rep": "cards | notes_only",
    "segment_split": "unasked | none | crm | owner — how the team splits its pipeline "
                     "by region, division or sector; ask, never guess",
    "forecast_segment_tables": "true | false — needs segment_field in crm-profile/field-map.json",
    "forecast_segment_window": "quarter | month | period",
    "forecast_exclude_stages": "none, or comma-separated stages kept out of every figure",
}
ALLOWED = {
    "forecast_layout": {"full", "numbers_only"},
    "forecast_by_rep": {"cards", "notes_only"},
    "segment_split": {"unasked", "none", "crm", "owner"},
    "forecast_segment_window": {"quarter", "month", "period"},
}
YES = {"yes", "true", "1", "y", "on"}


# How a team splits its pipeline is a fact about the team, and it has never been
# recorded until someone asks. `unasked` is therefore the default rather than `none`:
# a default of `none` would read as "they don't split it" when nobody ever found out,
# and the forecast would quietly never offer the tables (CONVENTIONS §9).
SPLIT_QUESTION = ("How does the team split its pipeline — by region, division or sector? "
                  "Tagged on the account or deal in the CRM (crm), by the territory each "
                  "owner covers in 00-Config/team (owner), or not at all (none)?")


def pending_questions(root):
    """Decisions this script needs that nobody has made yet. The upgrade and the setup
    dashboard print these every time until they are answered, not only on the run that
    added the key."""
    try:
        return [SPLIT_QUESTION] if cfg(root, "segment_split") == "unasked" else []
    except SystemExit:
        return []


def config_value(root, key, default=""):
    try:
        with open(os.path.join(root, "00-Config", "config.md"), encoding="utf-8") as f:
            m = re.search(rf"^\s*[-*]?\s*`?{re.escape(key)}`?\s*:\s*(.+?)\s*$", f.read(),
                          re.M | re.I)
    except OSError:
        return default
    if not m:
        return default
    v = re.sub(r"\s+#.*$", "", m.group(1)).strip().strip("`").strip()
    return v or default


def cfg(root, key):
    raw = config_value(root, key, DEFAULTS.get(key, ""))
    v = raw.strip().lower().replace("-", "_").replace(" ", "_") \
        if key in ALLOWED else raw.strip()
    if key in ALLOWED and v not in ALLOWED[key]:
        raise SystemExit(f"error: {key}: {raw!r} in config.md is not one of "
                         f"{', '.join(sorted(ALLOWED[key]))}")
    return v


def cfg_bool(root, key):
    return cfg(root, key).lower() in YES


def cfg_list(root, key):
    v = cfg(root, key)
    if v.lower() in ("", "none", "-"):
        return []
    return [x.strip() for x in v.split(",") if x.strip()]


def missing_config_keys(root):
    p = os.path.join(root, "00-Config", "config.md")
    try:
        text = open(p, encoding="utf-8").read()
    except OSError:
        return None
    return [k for k in KEY_ORDER
            if not re.search(rf"^\s*[-*]?\s*`?{re.escape(k)}`?\s*:", text, re.M)]


def config_block(keys=None):
    out = []
    for k in keys or KEY_ORDER:
        note = CONFIG_NOTES.get(k)
        out.append(f"- {k}: {DEFAULTS[k]}" + (f"   # {note}" if note else ""))
    return "\n".join(out)


def add_config_keys(root, dry=False):
    """Append any missing forecast_* key with its default, under its own heading. Never
    rewrites a key already present. The defaults reproduce the page every folder already
    had, so adding them changes nothing until someone changes a value."""
    miss = missing_config_keys(root)
    if not miss or dry:
        return miss or []
    p = os.path.join(root, "00-Config", "config.md")
    text = open(p, encoding="utf-8").read()
    block = config_block(miss)
    if "### Forecast page" not in text:
        block = "\n### Forecast page (forecast-update)\n\n" + block
    with open(p, "w", encoding="utf-8") as f:   # truncate-and-write: no unlink needed
        f.write(text.rstrip("\n") + "\n" + block + "\n")
    return miss


def fiscal_start_month(root):
    try:
        m = int(config_value(root, "fiscal_year_start_month", "1"))
        return m if 1 <= m <= 12 else 1
    except ValueError:
        return 1


# ------------------------------------------------------------------------- calendar

def fiscal_year(as_of, start_month):
    """(start, end, label). A fiscal year is named for the calendar year it ends in — a US
    federal year starting 1 October 2026 is FY27 — which is the convention both of the
    calendars this system usually meets follow."""
    y = as_of.year if as_of.month >= start_month else as_of.year - 1
    start = date(y, start_month, 1)
    end = date(y + (1 if start_month > 1 else 0), start_month, 1) - timedelta(days=1) \
        if start_month > 1 else date(y, 12, 31)
    return start, end, f"FY{end.year % 100:02d}"


def add_months(d, n):
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, 1)


def fiscal_quarter(as_of, start_month):
    fy_start, _, label = fiscal_year(as_of, start_month)
    months = (as_of.year - fy_start.year) * 12 + as_of.month - fy_start.month
    q = months // 3
    qs = add_months(fy_start, 3 * q)
    qe = add_months(qs, 3) - timedelta(days=1)
    return qs, qe, f"Q{q + 1} {label}"


def window(as_of, start_month, kind):
    if kind == "month":
        s = date(as_of.year, as_of.month, 1)
        return s, add_months(s, 1) - timedelta(days=1), s.strftime("%B %Y")
    if kind == "period":
        return fiscal_year(as_of, start_month)
    return fiscal_quarter(as_of, start_month)


def d_iso(v):
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def say_date(d, weekday=False):
    if not d:
        return ""
    s = f"{d.day} {d.strftime('%B')} {d.year}"
    return (d.strftime("%A") + " " + s) if weekday else s


def short_date(d):
    return f"{d.day} {d.strftime('%b')}" if d else ""


def fnum(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def plural(n, word="deal"):
    return f"{n} {word}{'' if n == 1 else 's'}"


def M(v):
    """Money for the report only — the page is formatted by the renderer."""
    return f"{v:,.0f}"


# ------------------------------------------------------------------------- registries

def read_registry(root, name):
    schemas = G.load_schemas(root)
    s = schemas.get(name)
    if not s:
        return None, [], {}
    p = G.resolve_path(os.path.join(root, s["path"]), root)
    if not os.path.exists(p):
        return s, [], {}
    header, rows = G.read_table(p, s)
    return s, [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in rows], \
        {"path": os.path.relpath(p, root)}


def enabled_modules(root):
    try:
        import setup_status
        return set(setup_status.read_modules(root))
    except Exception:  # noqa: BLE001 — module list is advisory here
        return set()


# Track by opportunity type. Renewal types are recognised by name and by the profile's
# renewal_identification.type_value, because orgs call the same thing "Renewal",
# "Existing Business" or something else again.
def track_of(t, renewal_types):
    t = (t or "").strip().lower()
    if t in renewal_types:
        return "Renewals"
    if "expansion" in t or "upsell" in t:
        return "Expansion"
    return "New business"


TYPE_LABEL = {"Renewals": "Renewal", "Expansion": "Expansion", "New business": "New business"}
TREND_ORDER = {"Heating": 0, "Warm": 1, "Steady": 2, "Cooling": 3, "Cold": 4}
CLOSED = {"closed won", "closed lost"}


def is_won(r):
    return (r.get("stage") or "").strip().lower() == "closed won"


def is_lost(r):
    return (r.get("stage") or "").strip().lower() == "closed lost"


def category(r):
    """The forecast category, normalised: CRMs store an API value ('Forecast') and a
    display name ('Commit') that differ, and the registry can hold either."""
    c = (r.get("forecast_category") or "").strip().lower().replace(" ", "")
    return {"forecast": "commit", "commit": "commit", "bestcase": "best case",
            "mostlikely": "most likely", "pipeline": "pipeline", "omitted": "omitted",
            "closed": "closed"}.get(c, c)


# ------------------------------------------------------------------------- build

def build(root, as_of, cadence, artifact=""):
    fm = G.load_field_map(root)
    opp_map = (fm.get("objects") or {}).get("opportunities") or {}
    ren_ident = ((fm.get("objects") or {}).get("renewals") or {}).get(
        "renewal_identification") or {}
    renewal_types = {"renewal", "existing business"}
    if ren_ident.get("type_value"):
        renewal_types.add(str(ren_ident["type_value"]).strip().lower())

    base = (config_value(root, "base_currency", "") or "").upper()[:3]
    scope = config_value(root, "scope", "")
    layout = cfg(root, "forecast_layout")
    by_rep_display = cfg(root, "forecast_by_rep")
    seg_on = cfg_bool(root, "forecast_segment_tables")
    seg_kind = cfg(root, "forecast_segment_window")
    excluded_stages = {s.lower() for s in cfg_list(root, "forecast_exclude_stages")}
    sm = fiscal_start_month(root)
    fy_s, fy_e, fy_label = fiscal_year(as_of, sm)
    q_s, q_e, q_label = fiscal_quarter(as_of, sm)

    report = {"excluded_stage": [], "omitted": [], "unconverted": [], "untagged": [],
              "owner_changes": [], "renewal_excluded": [], "by_owner_line": "",
              "notes": []}
    needs_human = False

    schema, opps, meta = read_registry(root, "opportunities")
    if schema is None:
        raise SystemExit("error: no opportunities schema — is this a configured folder?")

    def amt(r, what="opportunity"):
        v = fnum(r.get("converted_amount"))
        if v is None and (r.get("amount") or "").strip():
            report["unconverted"].append(f"{r.get('account_name') or r.get('name')} "
                                         f"({r.get('currency') or 'no currency'} "
                                         f"{r.get('amount')})")
        return v

    live, won, lost = [], [], []
    for r in opps:
        st = (r.get("stage") or "").strip()
        if st.lower() in excluded_stages:
            report["excluded_stage"].append(r.get("account_name", ""))
            continue
        cd = d_iso(r.get("close_date"))
        if is_won(r):
            if cd and fy_s <= cd <= fy_e:
                won.append(r)
            continue
        if is_lost(r):
            if cd and fy_s <= cd <= as_of:
                lost.append(r)
            continue
        if category(r) == "omitted":
            report["omitted"].append(r.get("account_name", ""))
            continue
        # Open pipeline for the period: closing by the period end. A deal whose close date
        # has already passed is still open and still owed, so it stays in — flagged on the
        # page, never quietly dropped because the date went by.
        if cd is None or cd <= fy_e:
            live.append(r)

    for r in live + won:
        r["_track"] = track_of(r.get("type"), renewal_types)
        r["_amt"] = amt(r)

    def tot(rows, pred=lambda r: True):
        return sum(r["_amt"] for r in rows if r["_amt"] is not None and pred(r))

    tracks_present = ["New business"] + [t for t in ("Renewals", "Expansion")
                                         if any(r["_track"] == t for r in live + won)]

    # -------------------------------------------------- goals
    gschema, goals, _ = read_registry(root, "goals")
    goal_rows = []
    for g in goals:
        if (g.get("status") or "Active").strip().lower() != "active":
            continue
        ps, pe = d_iso(g.get("period_start")), d_iso(g.get("period_end"))
        if not ps or not pe or not (ps <= as_of <= pe):
            continue
        target = fnum(g.get("converted_target")) or fnum(g.get("target"))
        if not target:
            continue
        gt = (g.get("track") or "Total").strip().lower()
        want = {"new business": "New business", "renewal": "Renewals",
                "expansion": "Expansion"}.get(gt)
        owner = (g.get("owner") or "").strip()
        personal = (g.get("level") or "").strip().lower() == "personal" and owner

        def counts(r, want=want, owner=owner, personal=personal, ps=ps, pe=pe):
            cd = d_iso(r.get("close_date"))
            return ((want is None or r["_track"] == want)
                    and (not personal or (r.get("owner") or "").strip() == owner)
                    and cd is not None and ps <= cd <= pe)
        attained = tot(won, counts)
        goal_rows.append({"g": g, "target": target, "attained": attained, "track": want,
                          "ps": ps, "pe": pe})

    def pace(attained, target, ps, pe):
        if attained >= target:
            return "Achieved"
        if as_of > pe:
            return "Missed"
        span = max(1, (pe - ps).days + 1)
        elapsed = max(0, min(1, ((as_of - ps).days + 1) / span))
        diff = attained / target - elapsed
        return ("Ahead" if diff >= 0.05 else "On track" if diff >= -0.05
                else "Behind" if diff >= -0.20 else "At risk")

    def goal_entry(x):
        g = x["g"]
        lbl = g.get("period_label") or g.get("metric") or "Goal"
        if g.get("metric") and g.get("metric") not in lbl:
            lbl = f"{g['metric']} · {lbl}"
        gap = x["target"] - x["attained"]
        figs = [{"label": "Gap", "value": gap}] if gap > 0 else \
            [{"label": "Target met, over by", "value": -gap}]
        days_left = (x["pe"] - as_of).days
        if gap > 0 and days_left > 0:
            figs.append({"value": f"{days_left} days left"})
        return {"label": lbl, "level": g.get("level", ""), "attained": round(x["attained"]),
                "target": round(x["target"]),
                "on_track": pace(x["attained"], x["target"], x["ps"], x["pe"]),
                # The registry's own `notes` never print: they are written for whoever
                # keeps the goals, not for the team. Page notes come through --merge.
                "figures": figs, "note": ""}

    total_goal = next((x for x in goal_rows if x["track"] is None
                       and (x["g"].get("level") or "").lower() == "company"), None) or \
        next((x for x in goal_rows if x["track"] is None), None)

    # -------------------------------------------------- headline numbers
    pipe = tot(live)
    commit = tot(live, lambda r: category(r) == "commit")
    best = tot(live, lambda r: category(r) == "best case")
    with_p = [r for r in live if r["_amt"] is not None
              and fnum(r.get("probability")) is not None]
    weighted = sum(r["_amt"] * fnum(r.get("probability")) / 100 for r in with_p)
    if live and len(with_p) < len(live):
        report["notes"].append(f"weighted figure covers {len(with_p)} of {len(live)} open "
                               f"deals — the rest carry no probability"
                               if with_p else "no open deal carries a probability, so no "
                               "weighted figure is shown")
    won_total = tot(won)
    lost_total = sum(fnum(r.get("converted_amount")) or 0 for r in lost)

    prev = previous_snapshot(root, cadence, as_of)
    prev_date = d_iso(prev.get("snapshot_date")) if prev else None
    since = f"since {say_date(prev_date, weekday=True)}" if prev_date else ""

    def was(key, now):
        if not prev:
            return ""
        p = fnum(prev.get(key))
        if p is None or abs(p - now) < 0.5:
            return "unchanged" if p is not None else ""
        return f"was ${p:,.0f} on {short_date(prev_date)}"

    headline_cards = {}
    for tr in tracks_present:
        trl = [r for r in live if r["_track"] == tr]
        trw = [r for r in won if r["_track"] == tr]
        n = len(trl)
        cards = [
            {"label": f"Closed won {fy_label}", "value": round(tot(trw)),
             "sub": plural(len(trw))},
            {"label": f"Open {fy_label} pipeline", "value": round(tot(trl)),
             "sub": plural(n)},
            {"label": "Commit", "value": round(tot(trl, lambda r: category(r) == "commit")),
             "sub": plural(sum(1 for r in trl if category(r) == "commit"))},
            {"label": "Best case", "value": round(tot(trl, lambda r: category(r) == "best case")),
             "sub": plural(sum(1 for r in trl if category(r) == "best case"))},
        ]
        headline_cards[tr] = cards
    if len(tracks_present) == 1:
        headline_cards["New business"][1]["sub"] += (" · " + was("pipeline_total", pipe)
                                                     if was("pipeline_total", pipe) else "")
        headline_cards["New business"][2]["sub"] += (" · " + was("commit", commit)
                                                     if was("commit", commit) else "")

    # -------------------------------------------------- engagement table (new business)
    nb = [r for r in live if r["_track"] == "New business"]
    nb.sort(key=lambda r: (TREND_ORDER.get(r.get("engagement_trend") or "Steady", 2),
                           -(fnum(r.get("engagement_score")) or 0), -(r["_amt"] or 0)))
    unscored = [r for r in nb if not (r.get("engagement_trend") or "").strip()]
    if unscored:
        report["notes"].append(f"{len(unscored)} of {len(nb)} new-business deals have no "
                               f"engagement trend — run engagement.py --score first, or "
                               f"they all rank as Steady")
    deals = []
    for r in nb:
        deals.append({
            "id": r.get("id", ""), "crm_id": r.get("crm_id", ""),
            "account": r.get("account_name") or r.get("name", ""),
            "trend": r.get("engagement_trend") or "Steady",
            "activity": activity_label(r),
            "stage": r.get("stage", ""),
            "close_date": say_date(d_iso(r.get("close_date"))) or r.get("close_date", ""),
            "amount": round(r["_amt"]) if r["_amt"] is not None else None,
            "summary": facts(r, as_of),
            "next_step": (r.get("next_step") or "").strip() or "(none recorded)",
        })

    # -------------------------------------------------- by owner
    owners = {}
    for r in live:
        o = (r.get("owner") or "").strip() or "(no owner)"
        e = owners.setdefault(o, {"value": 0.0, "n": 0})
        e["value"] += r["_amt"] or 0
        e["n"] += 1
    by_rep = [{"label": o, "value": round(v["value"]),
               "sub": f"{v['n']} open deal{'s' if v['n'] != 1 else ''}"}
              for o, v in sorted(owners.items(), key=lambda kv: -kv[1]["value"])]
    report["by_owner_line"] = "By owner, open " + fy_label + ": " + "; ".join(
        f"{b['label']} {M(b['value'])} ({b['sub'].split()[0]})" for b in by_rep)
    team = scope.strip().lower() == "team"

    # -------------------------------------------------- owner changes since last time
    state = {(r.get("crm_id") or r.get("id")): {
        "account": r.get("account_name", ""), "owner": r.get("owner", ""),
        "stage": r.get("stage", ""), "close_date": r.get("close_date", ""),
        "amount": r.get("_amt")} for r in live + won}
    old = previous_state(root, cadence, as_of)
    if old:
        for k, now in state.items():
            o = (old.get("deals") or {}).get(k)
            if o and (o.get("owner") or "") != (now.get("owner") or ""):
                report["owner_changes"].append(
                    f"{now['account']}: {o.get('owner') or '(none)'} → "
                    f"{now.get('owner') or '(none)'}")
    report["_state"] = {"as_of": as_of.isoformat(), "cadence": cadence, "deals": state}

    # -------------------------------------------------- segment tables
    segment_tables = []
    split = cfg(root, "segment_split")
    if split == "unasked":
        report["notes"].append("ASK: the pipeline split has never been recorded. "
                               + SPLIT_QUESTION + " Record the answer as segment_split: "
                               "in config.md.")
        needs_human = True
        if seg_on and (opp_map.get("segment_field")
                       or (opp_map.get("fields") or {}).get("segment")):
            # Tables switched on and a CRM tag mapped are two recorded decisions that
            # together say 'crm'. Build from them, and still ask to record it.
            split = "crm"
        elif seg_on:
            report["notes"].append("forecast_segment_tables is on, but with the split "
                                   "unrecorded there is nothing to split by — no "
                                   "segment tables built.")
            seg_on = False
    if seg_on and split == "none":
        report["notes"].append("forecast_segment_tables is on but segment_split is none — "
                               "no segment tables built. One of the two is wrong; ask.")
        needs_human = True
        seg_on = False
    if seg_on and split == "owner":
        terr = owner_territories(root)
        if not terr:
            report["notes"].append("segment_split is owner, but no active row in "
                                   "00-Config/team has a territory — no segment tables "
                                   "built. Fill territory per person.")
            needs_human = True
        else:
            for r in live:
                r["segment"] = terr.get((r.get("owner") or "").strip().lower(), "")
            ws, we, wl = window(as_of, sm, seg_kind)
            segment_tables = build_segments(live, {"segment_order": sorted(set(terr.values()))},
                                            ws, we, wl, as_of, report,
                                            stage_order(root, schema))
    elif seg_on:
        field = opp_map.get("segment_field") or (opp_map.get("fields") or {}).get("segment")
        if not field:
            report["notes"].append(
                "forecast_segment_tables is on, but crm-profile/field-map.json names no "
                "segment_field for opportunities — no segment tables built.")
            needs_human = True
        elif "segment" not in (schema_cols(schema)):
            report["notes"].append("the opportunities schema has no segment column — "
                                   "run update-system")
            needs_human = True
        else:
            ws, we, wl = window(as_of, sm, seg_kind)
            segment_tables = build_segments(live, opp_map, ws, we, wl, as_of, report,
                                            stage_order(root, schema))

    # -------------------------------------------------- renewals bar
    ren_track = None
    if "renewals" in enabled_modules(root) or os.path.exists(
            os.path.join(root, "08-Renewals")):
        ren_track = renewal_bar(root, fy_s, fy_e, prev, report)

    # -------------------------------------------------- assemble
    tracks = []
    for tr in tracks_present:
        t = {"label": tr if len(tracks_present) > 1 else "",
             "goals": [goal_entry(x) for x in goal_rows if x["track"] == tr]}
        if tr == "Renewals" and ren_track:
            t["renewal_tracker"] = ren_track
        if t["goals"] or t.get("renewal_tracker"):
            tracks.append(t)

    gap = (total_goal["target"] - total_goal["attained"]) if total_goal else None
    coverage = (pipe / gap) if gap and gap > 0 else None
    days_left = (fy_e - as_of).days
    hf = []
    if total_goal:
        pct = total_goal["attained"] / total_goal["target"] * 100
        hf.append({"label": "Won", "value": round(total_goal["attained"]),
                   "of": round(total_goal["target"]), "suffix": f"({pct:.0f}%)"})
        if gap and gap > 0:
            hf.append({"label": "gap", "value": round(gap)})
    else:
        hf.append({"label": f"Closed won {fy_label}", "value": round(won_total)})
    hf.append({"value": f"{days_left} days left"})
    hf.append({"label": "open", "value": round(pipe), "suffix": f"across {len(live)} deals"})
    hf.append({"label": "commit", "value": round(commit)})
    if coverage is not None:
        hf.append({"label": "coverage", "value": f"{coverage:.2f}x"})

    period_goals = [goal_entry(total_goal)] if total_goal else []
    if total_goal:
        figs = period_goals[0]["figures"]
        figs += [{"label": "commit", "value": round(commit)},
                 {"label": "won + commit", "value": round(won_total + commit)},
                 {"label": "best case", "value": round(best)}]
        if with_p:
            figs.append({"label": "weighted at CRM probability", "value": round(weighted)})
        if coverage is not None:
            figs.append({"label": "coverage", "value": f"{coverage:.2f}x"})

    period = {"title": f"{fy_label} to date",
              "subtitle": f"{say_date(fy_s)} – {say_date(fy_e)} · "
                          f"{(as_of - fy_s).days + 1} of {(fy_e - fy_s).days + 1} days gone",
              "tracks": tracks, "goals": period_goals}
    if team and by_rep:
        period["by_rep"] = by_rep

    mix = {}
    for r in live + won:
        c = (r.get("currency") or "(blank)").strip().upper() or "(blank)"
        mix[c] = mix.get(c, 0) + 1
    rates_as_of = newest_rate_date(root)

    payload = {
        "title": f"{fy_label} forecast — {cadence.lower()} to {say_date(as_of, weekday=True)}",
        "cadence": cadence, "scope": scope, "layout": layout,
        "by_rep_display": by_rep_display, "base_currency": base,
        "currency_mix": mix, "rates_as_of": say_date(rates_as_of) if rates_as_of else "",
        "unconverted_records": len(report["unconverted"]),
        "project_root": root, "as_of": as_of.isoformat(),
        "generated": say_date(date.today(), weekday=True),
        "headline": "", "headline_figures": hf, "alerts": [],
        "headline_cards": headline_cards if len(tracks_present) > 1
        else {"New business": headline_cards["New business"]},
        "periods": [period],
        "deals_title": "New business — deal detail, ranked Heating to Cooling",
        "deals": deals,
        "segment_tables": segment_tables,
        "_internal": {
            "totals": {"pipeline_total": round(pipe), "commit": round(commit),
                       "best_case": round(best), "weighted": round(weighted),
                       "closed_won_in_period": round(won_total),
                       "closed_lost_in_period": round(lost_total),
                       "open_deal_count": len(live),
                       "gap_to_annual_goal": round(gap) if gap is not None else "",
                       "coverage_ratio": round(coverage, 2) if coverage is not None else "",
                       "heating_count": sum(1 for d in deals if d["trend"] == "Heating"),
                       "cooling_count": sum(1 for d in deals
                                            if d["trend"] in ("Cooling", "Cold")),
                       "period_start": fy_s.isoformat(), "period_end": fy_e.isoformat(),
                       "quarter": q_label},
            "renewal": (ren_track or {}).get("_figures", {}),
            "since": since, "artifact_path": artifact, "report": report,
        },
    }
    if ren_track:
        ren_track.pop("_figures", None)
    if report["unconverted"] or report["untagged"]:
        needs_human = True
    return payload, needs_human


def owner_territories(root):
    """owner name (and CRM user id) -> territory, from the active rows of the team
    roster. Used when a team splits its pipeline by who covers what rather than by a tag
    on the account. Deals whose owner has no territory land under Untagged and are named
    in the report — a split that silently drops a rep's deals is worse than none."""
    _, rows, _ = read_registry(root, "team")
    out = {}
    for t in rows:
        if (t.get("active") or "true").strip().lower() in ("false", "no", "0", "n"):
            continue
        terr = (t.get("territory") or "").strip()
        if not terr:
            continue
        for k in (t.get("name"), t.get("crm_user_id")):
            if (k or "").strip():
                out[k.strip().lower()] = terr
    return out


def schema_cols(schema):
    return {c["name"] for c in schema.get("columns", [])}


def stage_order(root, schema):
    """Most advanced first. The org's own stage list where the profile has one — that order
    is the sales process — else the schema's."""
    pl = G.load_picklist_overrides(root).get("opportunities", {}).get("stage")
    if not pl:
        pl = next((c.get("values") for c in schema["columns"] if c["name"] == "stage"), [])
    open_stages = [s for s in pl if s.strip().lower() not in CLOSED]
    return {s: i + 1 for i, s in enumerate(open_stages)}   # later in the process = higher


def build_segments(live, opp_map, ws, we, wl, as_of, report, order):
    """One table per segment value, as tagged in the CRM. Never reclassified here — not by
    geography, not by account name: the split has to match the CRM's own reports, so a
    UK ministry tagged 'US Public Sector' is listed under Public Sector. Odd tags are the
    user's to raise, in chat."""
    labels = opp_map.get("segment_labels") or {}
    want_order = opp_map.get("segment_order") or []
    groups = {}
    for r in live:
        cd = d_iso(r.get("close_date"))
        if cd is None or cd > we:
            continue
        if cd < ws:
            pass      # past due from before the window: still open, still owed — kept
        seg = (r.get("segment") or "").strip()
        if not seg:
            report["untagged"].append(r.get("account_name", ""))
            seg = ""
        groups.setdefault(seg, []).append(r)
    keys = [k for k in want_order if k in groups] + \
        sorted(k for k in groups if k and k not in want_order)
    if "" in groups:
        keys.append("")
    out = []
    for k in keys:
        rows = groups[k]
        rows.sort(key=lambda r: (-order.get((r.get("stage") or "").strip(), 0),
                                 -(r["_amt"] or 0)))
        total = sum(r["_amt"] or 0 for r in rows)
        commit = sum(r["_amt"] or 0 for r in rows if category(r) == "commit")
        renew = sum(r["_amt"] or 0 for r in rows if r["_track"] == "Renewals")
        label = labels.get(k, k) if k else "Untagged"
        figs = []
        if commit:
            figs.append({"value": commit, "suffix": "in commit"})
        if renew:
            figs.append({"value": renew, "suffix": "renewals"})
        out.append({
            "title": f"{label} — {wl} open deals",
            "figures": figs,
            "rows": [{
                "account": r.get("account_name") or r.get("name", ""),
                "type": TYPE_LABEL[r["_track"]],
                "owner": r.get("owner", ""),
                "stage": r.get("stage", ""),
                "forecast_category": r.get("forecast_category", ""),
                "close_date": (r.get("close_date") or "")[:10],
                "past_due": bool(d_iso(r.get("close_date"))
                                 and d_iso(r.get("close_date")) < as_of),
                "amount": round(r["_amt"]) if r["_amt"] is not None else None,
                "original_amount": fnum(r.get("amount")),
                "original_currency": (r.get("currency") or "").upper(),
                "pushes": int(fnum(r.get("close_date_pushes")) or 0),
                "next_step": (r.get("next_step") or "").strip() or "(none recorded)",
            } for r in rows],
            "totals": {"count": len(rows), "amount": round(total)},
        })
    return out


def activity_label(r):
    li, la = d_iso(r.get("last_inbound_date")), d_iso(r.get("last_activity_date"))
    if li and (not la or li >= la):
        return f"reply {short_date(li)}"
    if la:
        return f"last activity {short_date(la)}"
    return "no activity recorded"


def facts(r, as_of):
    """'Where it stands' from countable fields only — stage, days in stage, close-date
    pushes, last activity, a passed close date. Every clause can be checked against the
    record. Richer dated events ('quote sent 19 August') come from the person writing the
    forecast, through --merge; this is the floor, not the ceiling."""
    bits = []
    st = (r.get("stage") or "").strip()
    dis = (r.get("days_in_stage") or "").strip()
    if st:
        bits.append(f"{st}" + (f", {dis} days in stage" if dis else ""))
    cd = d_iso(r.get("close_date"))
    if cd and cd < as_of:
        bits.append(f"close date {say_date(cd)} has passed")
    p = (r.get("close_date_pushes") or "").strip()
    if p and p not in ("0", "0.0"):
        n = int(float(p))
        bits.append(f"close date moved {n} time{'s' if n != 1 else ''}")
    la = d_iso(r.get("last_activity_date"))
    bits.append(f"last recorded activity {say_date(la)}" if la else "no activity recorded")
    if (r.get("on_hold") or "").strip().lower() in YES:
        bits.append("on hold" + (f" ({r['on_hold_reason']})" if r.get("on_hold_reason") else ""))
    s = ". ".join(b[0].upper() + b[1:] for b in bits if b)
    return s + "." if s else ""


def renewal_bar(root, fy_s, fy_e, prev, report):
    """The coverage bar from the renewals registry. A line with nothing won behind it
    (no original_opp_id) is not a renewal and is left out of the denominator as well as the
    loss column — listed in the report so the exclusion is a visible decision."""
    s, rows, _ = read_registry(root, "renewals")
    if not rows:
        return None
    due = sec = risk = lost = 0.0
    n_due = 0
    for r in rows:
        ed = d_iso(r.get("contract_end_date"))
        if not ed or not (fy_s <= ed <= fy_e):
            continue
        if not (r.get("original_opp_id") or "").strip():
            report["renewal_excluded"].append(r.get("account_name", ""))
            continue
        cur = fnum(r.get("converted_current_value"))
        if cur is None:
            if (r.get("current_value") or "").strip():
                report["unconverted"].append(f"renewal {r.get('account_name')}")
            continue
        n_due += 1
        due += cur
        st = (r.get("status") or "").strip().lower()
        if st in ("renewed", "auto-renewed", "downgraded"):
            sec += fnum(r.get("converted_proposed_value")) or cur
        elif st == "churned":
            lost += cur
        elif (r.get("health") or "").strip().lower() == "red" or \
                (r.get("churn_risk_reason") or "").strip():
            risk += cur
    if not n_due:
        return None
    prev_sec = fnum(prev.get("renewal_value_secured")) if prev else None
    out = {"value_due": round(due), "value_secured": round(sec),
           "value_secured_prev": round(prev_sec) if prev_sec is not None else round(sec),
           "value_at_risk": round(risk), "at_risk": [], "closed_since": [],
           "_figures": {"renewal_value_due": round(due), "renewal_value_secured": round(sec),
                        "renewal_pct": round(sec / due * 100) if due else "",
                        "renewal_value_at_risk": round(risk)}}
    if prev_sec is not None:
        report["notes"].append("renewal movement is measured against the last snapshot's "
                               "secured figure; if exclusions changed since, restate it on "
                               "the same basis before reading the movement")
    return out


def newest_rate_date(root):
    _, rows, _ = read_registry(root, "fx_rates")
    ds = [d_iso(r.get("effective_from")) for r in rows]
    ds = [d for d in ds if d]
    return max(ds) if ds else None


def snapshots(root):
    _, rows, _ = read_registry(root, "forecast_snapshots")
    return rows


def previous_snapshot(root, cadence, as_of):
    rows = [r for r in snapshots(root)
            if (r.get("cadence") or "").strip().lower() == cadence.lower()
            and d_iso(r.get("snapshot_date")) and d_iso(r.get("snapshot_date")) < as_of]
    rows.sort(key=lambda r: r["snapshot_date"])
    return rows[-1] if rows else None


STATE_DIR = os.path.join(G.SYSTEM_DIR, "cache")


def previous_state(root, cadence, as_of):
    d = os.path.join(root, STATE_DIR)
    try:
        names = sorted(f for f in os.listdir(d)
                       if f.startswith(f"forecast-state-{cadence.lower()}-")
                       and f.endswith(".json") and f[-15:-5] < as_of.isoformat())
    except OSError:
        return None
    if not names:
        return None
    try:
        return json.load(open(os.path.join(d, names[-1]), encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_state(root, state):
    d = os.path.join(root, STATE_DIR)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"forecast-state-{state['cadence'].lower()}-{state['as_of']}.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, default=str)
    return os.path.relpath(p, root)


# ------------------------------------------------------------------------- merge

PROSE_KEYS = ("headline", "alerts")


def merge(payload, j):
    """Lay the judgement fields over the computed payload. Keys it accepts:

      headline, alerts                      top of page
      period_narrative, track_narratives    {"New business": "...", ...}
      goal_notes                            {"<goal label>": "..."}
      deal_summaries                        {"<account or crm_id>": "where it stands"}
      renewal_at_risk, renewal_closed_since lists, as the renderer takes them
      renewal_note
      overrides                             {"periods.0.goals.0.on_track": "Behind"}

    Numbers are never accepted from here except through `overrides`, which is reported,
    so a figure typed by hand cannot slip in looking computed."""
    for k in PROSE_KEYS:
        if k in j:
            payload[k] = j[k]
    per = payload["periods"][0]
    if j.get("period_narrative"):
        per["narrative"] = j["period_narrative"]
    for t in per.get("tracks", []):
        name = t.get("label") or "New business"
        if (j.get("track_narratives") or {}).get(name):
            t["narrative"] = j["track_narratives"][name]
        for g in t.get("goals", []):
            if (j.get("goal_notes") or {}).get(g["label"]):
                g["note"] = j["goal_notes"][g["label"]]
        rt = t.get("renewal_tracker")
        if rt:
            for src, dst in (("renewal_at_risk", "at_risk"),
                             ("renewal_closed_since", "closed_since"),
                             ("renewal_note", "note")):
                if src in j:
                    rt[dst] = j[src]
    for g in per.get("goals", []):
        if (j.get("goal_notes") or {}).get(g["label"]):
            g["note"] = j["goal_notes"][g["label"]]
    ds = j.get("deal_summaries") or {}
    for d in payload.get("deals", []):
        s = ds.get(d.get("crm_id")) or ds.get(d.get("id")) or ds.get(d.get("account"))
        if s:
            d["summary"] = s
    applied = []
    for path, v in (j.get("overrides") or {}).items():
        node = payload
        parts = path.split(".")
        try:
            for p in parts[:-1]:
                node = node[int(p)] if p.isdigit() else node[p]
            last = parts[-1]
            if last.isdigit():
                node[int(last)] = v
            else:
                node[last] = v
            applied.append(f"{path} = {v!r}")
        except (KeyError, IndexError, TypeError, ValueError):
            raise SystemExit(f"error: override path {path!r} does not exist in the payload")
    if applied:
        payload["_internal"]["report"]["notes"].append(
            "hand overrides applied: " + "; ".join(applied))
    return payload


# ------------------------------------------------------------------------- snapshot row

def snapshot_row(payload):
    i = payload["_internal"]
    t = i["totals"]
    rep = i["report"]
    notes = [rep.get("by_owner_line", "")]
    if rep["owner_changes"]:
        notes.append("Owner changes since last " + payload["cadence"].lower() + ": "
                     + "; ".join(rep["owner_changes"]))
    if rep["renewal_excluded"]:
        notes.append("Renewal lines excluded (no prior-term win): "
                     + ", ".join(rep["renewal_excluded"]))
    if rep["unconverted"]:
        notes.append("Unconverted, missing from every total: " + "; ".join(rep["unconverted"]))
    if rep["untagged"]:
        notes.append("No segment tag in the CRM: " + ", ".join(rep["untagged"]))
    notes += rep.get("notes", [])
    row = {
        "snapshot_date": payload["as_of"], "cadence": payload["cadence"],
        "period_start": t["period_start"], "period_end": t["period_end"],
        "scope": payload.get("scope", ""),
        "pipeline_total": t["pipeline_total"], "commit": t["commit"],
        "best_case": t["best_case"], "weighted": t["weighted"],
        "closed_won_in_period": t["closed_won_in_period"],
        "closed_lost_in_period": t["closed_lost_in_period"],
        "open_deal_count": t["open_deal_count"],
        "gap_to_annual_goal": t["gap_to_annual_goal"],
        "coverage_ratio": t["coverage_ratio"],
        "heating_count": t["heating_count"], "cooling_count": t["cooling_count"],
        "artifact_path": i.get("artifact_path", ""),
        "headline": payload.get("headline") or " · ".join(
            _plain(x) for x in payload.get("headline_figures", [])),
        "notes": " | ".join(n for n in notes if n),
        "last_updated": date.today().isoformat(),
    }
    row.update(i.get("renewal") or {})
    return row


def _plain(it):
    if isinstance(it, str):
        return it
    def f(v):
        return f"{v:,.0f}" if isinstance(v, (int, float)) and not isinstance(v, bool) \
            else str(v)
    of = f"of {f(it['of'])}" if it.get("of") not in (None, "") else ""
    return " ".join(x for x in (it.get("label", ""), f(it.get("value", "")), of,
                                it.get("suffix", "")) if x)


# ------------------------------------------------------------------------- report

def print_report(payload):
    i = payload["_internal"]
    rep = i["report"]
    t = i["totals"]
    print(f"forecast payload — {payload['cadence']} as of {payload['as_of']} "
          f"({payload['layout']} layout, by owner: {payload['by_rep_display']})")
    print(f"  open {M(t['pipeline_total'])} across {t['open_deal_count']} deals · commit "
          f"{M(t['commit'])} · best case {M(t['best_case'])} · closed won "
          f"{M(t['closed_won_in_period'])}"
          + (f" · gap {M(t['gap_to_annual_goal'])}" if t['gap_to_annual_goal'] != "" else ""))
    if payload.get("segment_tables"):
        print("  segment tables: " + "; ".join(
            f"{s['title'].split(' — ')[0]} {s['totals']['count']} deals "
            f"{M(s['totals']['amount'])}" for s in payload["segment_tables"]))
    print(f"  {rep['by_owner_line']}")
    for label, key in (("UNCONVERTED (in no total)", "unconverted"),
                       ("NO SEGMENT TAG (listed under Untagged)", "untagged"),
                       ("OWNER CHANGED", "owner_changes"),
                       ("RENEWAL EXCLUDED (no prior-term win)", "renewal_excluded"),
                       ("EXCLUDED BY STAGE", "excluded_stage"),
                       ("OMITTED CATEGORY", "omitted")):
        if rep[key]:
            print(f"  {label}: {', '.join(rep[key][:30])}"
                  + (f" ... and {len(rep[key]) - 30} more" if len(rep[key]) > 30 else ""))
    for n in rep.get("notes", []):
        print(f"  note: {n}")
    left = ["headline sentence" if payload["layout"] == "full" else None,
            "alerts" if payload["layout"] == "full" else None,
            "deal summaries beyond the record's own facts"]
    print("  left to you: " + ", ".join(x for x in left if x)
          + (". Layout is numbers_only — commentary goes to chat and the snapshot notes."
             if payload["layout"] == "numbers_only" else "."))


# ------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build")
    ap.add_argument("--out")
    ap.add_argument("--as-of", dest="as_of")
    ap.add_argument("--cadence", default=None)
    ap.add_argument("--merge")
    ap.add_argument("--artifact", default="")
    ap.add_argument("--no-state", action="store_true",
                    help="Do not record this run's per-deal owners for next time")
    ap.add_argument("--snapshot-row", dest="snapshot_row")
    ap.add_argument("--add-config", dest="add_config")
    ap.add_argument("--check-config", dest="check_config")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if a.add_config or a.check_config:
        root = os.path.abspath(a.add_config or a.check_config)
        miss = missing_config_keys(root)
        if miss is None:
            print("no 00-Config/config.md")
            return 2
        if a.check_config or a.dry_run:
            print(("missing: " + ", ".join(miss)) if miss else "all forecast keys present")
            for k in KEY_ORDER:
                if k not in (miss or []):
                    cfg(root, k)   # raises on a value that is not allowed
            unasked = "segment_split" in (miss or []) or cfg(root, "segment_split") == "unasked"
            if unasked:
                print("ASK: " + SPLIT_QUESTION)
            return 1 if miss or unasked else 0
        added = add_config_keys(root)
        print(("added " + ", ".join(added)) if added else "nothing to add")
        if cfg(root, "segment_split") == "unasked":
            print("ASK: " + SPLIT_QUESTION)
        return 0

    if a.snapshot_row:
        p = json.load(open(a.snapshot_row, encoding="utf-8"))
        print(json.dumps(snapshot_row(p)))
        return 0

    if not a.build or not a.out:
        ap.print_help()
        return 2
    root = os.path.abspath(a.build)
    if not os.path.isdir(os.path.join(root, G.SYSTEM_DIR)):
        print("error: not a project folder (no .sales-system)", file=sys.stderr)
        return 2
    as_of = d_iso(a.as_of) if a.as_of else date.today()
    if a.as_of and not as_of:
        print(f"error: --as-of {a.as_of!r} is not a date", file=sys.stderr)
        return 2
    cadence = (a.cadence or config_value(root, "forecast_cadence", "Weekly")).strip().title()
    payload, needs = build(root, as_of, cadence, a.artifact)
    if a.merge:
        payload = merge(payload, json.load(open(a.merge, encoding="utf-8")))
    state = payload["_internal"]["report"].pop("_state")
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, default=str)
    if not a.no_state:
        save_state(root, state)
    print_report(payload)
    print(f"\nwrote {a.out}")
    return 1 if needs else 0


if __name__ == "__main__":
    sys.exit(main())
