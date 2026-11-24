#!/usr/bin/env python3
"""
forecast_dashboard.py — render a forecast update as a self-contained HTML dashboard.

Layout follows the nesting the user asked for: the current period first, then the
quarter, then the year. Longer cadences drop the shorter sections — an annual forecast
that opens with last week's meeting count has buried its own point.

Anything that moved materially at quarter or year level gets promoted to a callout at
the top, because that's the thing someone would otherwise miss while reading a weekly.

Colours come from .sales-system/brand.json, same as the spreadsheets, so the whole
system looks like one thing.

Two layouts, chosen per project and carried in the payload as `layout`:

  full          everything in the payload: alerts, narratives, the renewal lists, the
                currency band. The default, and what every payload without the key gets.
  numbers_only  a reference sheet for a forecast call: header, headline, cards, goal bars
                with their figures, the renewal coverage bar, stat cards and deal tables.
                Alerts, every narrative, goal prose notes, the renewal note / at-risk /
                resolved lists and the currency band are skipped even when the payload
                carries them — the commentary still gets written, it just goes to the
                person who owns the forecast rather than onto the page the team reads.

Whichever layout, the footer states the currency. Removing the band must never remove
the disclosure.

Usage:
  forecast_dashboard.py --render <payload.json> --out <file.html>

The payload is assembled by the forecast-update skill; this file only lays it out.
Keeping the two apart means the skill can exercise judgement about what belongs in the
narrative while the rendering stays consistent run to run.
"""

import argparse
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TREND_STYLE = {
    "Heating": ("#E4F1E6", "#1E6B34", "▲"),
    "Warm":    ("#EAF3EC", "#2F7D4A", "▲"),
    "Steady":  ("#EEF1F4", "#4A5563", "—"),
    "Cooling": ("#FDF0D9", "#8A5A00", "▼"),
    "Cold":    ("#FBE3E1", "#A32C22", "▼"),
}


# Every figure on this dashboard is in one currency — the folder's base — because the
# skill hands over converted amounts, not raw ones. The symbol therefore has to follow the
# folder rather than be assumed: a $ in front of a European book's total is a wrong number
# wearing the right punctuation, and nobody reading it would know.
SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "CNY": "¥", "AUD": "A$",
           "CAD": "C$", "NZD": "NZ$", "CHF": "CHF ", "SEK": "kr", "NOK": "kr",
           "DKK": "kr", "INR": "₹", "BRL": "R$", "MXN": "MX$", "ZAR": "R",
           "SGD": "S$", "HKD": "HK$", "ILS": "₪", "PLN": "zł", "KRW": "₩"}
_SYMBOL = "$"
_BASE = ""


def set_currency(code):
    """Set the symbol every money() call uses. An unknown code falls back to the code
    itself — 'PHP 1.2M' is honest where a guessed symbol would not be."""
    global _SYMBOL, _BASE
    code = (code or "").strip().upper()
    _BASE = code
    _SYMBOL = SYMBOLS.get(code, (code + " ") if code else "$")


def money(v, cur=None):
    """Full figures, always — $3,000,000 and $240,570, never $3M or $240.6K.

    This gets read aloud on a forecast call and compared against numbers people
    already hold. An abbreviation is a rounding nobody agreed to: $1.2M against
    $1,165,674 is one number written twice and reads as two."""
    cur = _SYMBOL if cur is None else cur
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    return f"{cur}{v:,.0f}"


def currency_band(p, pal):
    """States the currency every number below is in, and — when the book is mixed — what
    was converted to get there. A converted total that does not say it is converted is the
    same failure as a total that never converted at all: the reader cannot tell."""
    mix = p.get("currency_mix") or {}
    unconv = int(p.get("unconverted_records") or 0)
    if not _BASE and not mix and not unconv:
        return ""
    foreign = {k: v for k, v in mix.items() if k.upper() != _BASE and k != "(blank)"}
    bits = []
    if _BASE:
        bits.append(f"All figures in <b>{esc(_BASE)}</b>")
    if foreign:
        parts = ", ".join(f"{n} in {esc(c)}" for c, n in sorted(foreign.items()))
        asof = esc(p.get("rates_as_of", ""))
        bits.append("converted from " + parts
                    + (f" at rates dated {asof}" if asof else "")
                    + ". Closed records keep the rate they were frozen at")
    elif _BASE and mix:
        bits.append("single-currency book, nothing converted")
    warn = ""
    if unconv:
        warn = (f'<div style="margin-top:6px;color:#A32C22;font-weight:600">'
                f'{unconv} record(s) could not be converted and are missing from every '
                f'total below.</div>')
    return (f'<div style="background:#fff;border:1px solid #{pal["rule"]};border-radius:8px;'
            f'padding:9px 14px;margin-bottom:16px;font-size:11.5px;color:#5A626C;'
            f'line-height:1.5">{" · ".join(bits)}.{warn}</div>')


def pct(v):
    try:
        return f"{float(v):.0f}%"
    except (TypeError, ValueError):
        return "—"


def esc(s):
    return html.escape(str(s if s is not None else ""))


LAYOUTS = ("full", "numbers_only")


def layout_of(p):
    """`full` unless the payload says otherwise. An unrecognised value is an error rather
    than a silent fall back to `full`: the whole point of `numbers_only` is that prose
    does not reach the page, and a typo that quietly printed it would defeat that on the
    one run nobody was checking."""
    v = str(p.get("layout") or "full").strip().lower().replace("-", "_")
    if v not in LAYOUTS:
        raise SystemExit(f"error: layout {p.get('layout')!r} is not one of "
                         f"{', '.join(LAYOUTS)}")
    return v


def currency_line(p):
    """One line for the footer saying what currency the page is in and what was converted
    to get there. It is built here, independently of the band, so that a layout or a
    payload that drops the band still discloses the conversion — a converted total that
    does not say it is converted cannot be told from one that never was."""
    if p.get("currency_note"):
        return esc(p["currency_note"])
    mix = p.get("currency_mix") or {}
    unconv = int(p.get("unconverted_records") or 0)
    if not _BASE:
        return "reporting currency not recorded"
    foreign = sorted(k.upper() for k in mix if k.upper() != _BASE and k != "(blank)")
    out = f"all amounts in {esc(_BASE)}"
    if foreign:
        names = (", ".join(foreign[:-1]) + " and " + foreign[-1]) if len(foreign) > 1 \
            else foreign[0]
        asof = esc(p.get("rates_as_of", ""))
        out += f"; {esc(names)} converted" + (f" at rates dated {asof}" if asof else "")
    if unconv:
        out += (f"; {unconv} record(s) could not be converted and are in no total")
    return out


def figures_line(items):
    """A run of labelled figures — 'Gap $2,376,465 · coverage 2.68x'.

    Same contract as a card: a numeric value is money and is formatted here, a string is
    printed as written. It exists so a payload can put figures beside a goal bar or a
    table heading without pre-formatting currency, which is the one thing a payload must
    never do. An item is {"label": "Gap", "value": 2376465} or, where the words follow
    the number, {"value": 2376465, "suffix": "total"}; a figure against a target is
    {"label": "Won", "value": 3250535, "of": 5627000, "suffix": "(58%)"}."""
    parts = []
    for it in items or []:
        if isinstance(it, str):
            parts.append(esc(it))
            continue
        bits = [esc(it.get("label", "")), card_value(it.get("value", ""))]
        if it.get("of") not in (None, ""):
            bits += ["of", card_value(it["of"])]
        bits.append(esc(it.get("suffix", "")))
        parts.append(" ".join(b for b in bits if b))
    return " · ".join(parts)


def show_date(v):
    """An ISO date printed the way it is said — 24 Dec 2026. Anything else is already
    written for the page and passes through."""
    import datetime
    try:
        d = datetime.date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return esc(v)
    return f"{d.day} {d.strftime('%b')} {d.year}"


def bar(attained, target, pal, height=10):
    try:
        p = max(0.0, min(1.0, float(attained) / float(target))) if float(target) else 0.0
    except (TypeError, ValueError, ZeroDivisionError):
        p = 0.0
    return (f'<div style="background:#{pal["rule"]};border-radius:{height}px;height:{height}px;'
            f'overflow:hidden"><div style="width:{p*100:.1f}%;height:100%;'
            f'background:#{pal["accent"]};border-radius:{height}px"></div></div>')


def pace_note(g):
    """The sentence that turns a number into a judgement."""
    st = g.get("on_track", "")
    tone = {"Ahead": "good", "On track": "good", "Achieved": "good",
            "Behind": "warn", "At risk": "bad", "Missed": "bad"}.get(st, "neutral")
    return st, tone


def card_value(v):
    """Format a card's headline value: numbers are money, strings pass through.

    card() used to render esc(value) directly, so a payload passing
    {"value": 5627000} printed the bare integer while goal_block() and
    renewal_tracker() — which do call money() — formatted theirs. Half a page
    formatted and half not is worse than neither, and it is invisible to whoever
    assembled the payload. Formatting therefore lives here, in the renderer, so no
    caller has to remember.

    The contract that follows: **a numeric value is money.** Counts, percentages
    and anything else already written for the page go in the payload as strings —
    "228", "33%", "12 deals" — and are printed exactly as given."""
    if isinstance(v, bool):
        return esc(v)
    if isinstance(v, (int, float)):
        return money(v)
    return esc(v)


def card(label, value, sub="", tone="neutral", pal=None):
    ink = {"good": "#1E6B34", "warn": "#8A5A00", "bad": "#A32C22"}.get(tone, "#1A1A1A")
    return f"""<div style="background:#fff;border:1px solid #{pal['rule']};border-radius:10px;
      padding:14px 16px;flex:1;min-width:150px">
      <div style="font-size:11px;letter-spacing:.05em;text-transform:uppercase;
        color:#7A828C;margin-bottom:6px">{esc(label)}</div>
      <div style="font-size:24px;font-weight:700;color:{ink};line-height:1.1">{card_value(value)}</div>
      <div style="font-size:11.5px;color:#7A828C;margin-top:5px">{esc(sub)}</div></div>"""


def goal_gap(g):
    """The one figure every goal bar can state without anyone writing it."""
    try:
        gap = float(g.get("target")) - float(g.get("attained") or 0)
    except (TypeError, ValueError):
        return []
    if gap > 0:
        return [{"label": "Gap", "value": gap}]
    return [{"label": "Target met, over by", "value": -gap}] if gap < 0 \
        else [{"label": "Target met", "value": ""}]


def goal_note(g, numbers_only):
    """What sits under a goal bar. `figures` are labelled numbers; `note` is prose.

    In the full layout both print. In numbers_only the prose is skipped and the figures
    stand alone — and where a goal carries no figures the gap is computed here, so the
    bar is never left bare just because the commentary moved off the page."""
    figs = g.get("figures")
    if numbers_only:
        return figures_line(figs if figs else goal_gap(g))
    bits = [figures_line(figs)] if figs else []
    if g.get("note"):
        bits.append(esc(g["note"]))
    return " · ".join(bits)


def goal_block(g, pal, numbers_only=False):
    st, tone = pace_note(g)
    ink = {"good": "#1E6B34", "warn": "#8A5A00", "bad": "#A32C22"}.get(tone, "#4A5563")
    return f"""<div style="margin-bottom:16px">
      <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px">
        <div style="font-size:13px;font-weight:600">{esc(g.get('label',''))}
          <span style="color:#7A828C;font-weight:400">· {esc(g.get('level',''))}</span></div>
        <div style="font-size:12.5px"><b>{money(g.get('attained'))}</b>
          <span style="color:#7A828C">of {money(g.get('target'))}</span>
          <span style="color:{ink};font-weight:600;margin-left:8px">{esc(st)}</span></div>
      </div>
      {bar(g.get('attained'), g.get('target'), pal)}
      <div style="font-size:11.5px;color:#7A828C;margin-top:5px">{goal_note(g, numbers_only)}</div>
    </div>"""


def deal_rows(deals, pal):
    """The account name identifies the deal. Internal record IDs are deliberately not
    rendered: this dashboard is read by the whole sales team, none of whom work in the
    folder these IDs belong to, and an OPP- number on the page makes a forecast read as
    tool output. Payloads may still carry `id` — it is simply not printed."""
    out = []
    for d in deals:
        bg, ink, arrow = TREND_STYLE.get(d.get("trend", "Steady"), TREND_STYLE["Steady"])
        out.append(f"""<tr style="border-bottom:1px solid #{pal['rule']}">
  <td style="padding:11px 12px;vertical-align:top;white-space:nowrap">
    <div style="font-weight:600;font-size:12.5px">{esc(d.get('account',''))}</div></td>
  <td style="padding:11px 12px;vertical-align:top;white-space:nowrap">
    <span style="background:{bg};color:{ink};font-weight:700;font-size:11px;
      padding:3px 9px;border-radius:11px">{arrow} {esc(d.get('trend',''))}</span>
    <div style="color:#7A828C;font-size:10.5px;margin-top:4px">
      {esc(d.get('activity',''))}</div></td>
  <td style="padding:11px 12px;vertical-align:top;white-space:nowrap;font-size:12.5px">
    {esc(d.get('stage',''))}<div style="color:#7A828C;font-size:11px">
    {esc(d.get('close_date',''))}</div></td>
  <td style="padding:11px 12px;vertical-align:top;text-align:right;white-space:nowrap;
    font-weight:600;font-size:12.5px">{money(d.get('amount'))}</td>
  <td style="padding:11px 12px;vertical-align:top;font-size:12px;line-height:1.5;
    color:#2C3138">{esc(d.get('summary',''))}</td>
  <td style="padding:11px 12px;vertical-align:top;font-size:12px;line-height:1.5">
    <span style="color:#{pal['accent_ink']};font-weight:600">{esc(d.get('next_step',''))}</span>
    </td></tr>""")
    return "".join(out)


def track_group(t, pal, P, numbers_only=False):
    """One motion — new business or renewals — with its own goals and numbers.

    Kept visually separate because blending them hides both: a strong renewal quarter
    masks weak new business, and a weak renewal quarter looks like a pipeline problem
    when it is actually a retention problem. A renewal at 90% and a new deal at 90%
    are not comparable amounts of work."""
    inner = []
    if t.get("label"):
        inner.append('<div style="display:flex;align-items:baseline;gap:9px;margin-bottom:10px">'
                     '<span style="font-size:12px;font-weight:700;letter-spacing:.06em;'
                     'text-transform:uppercase;color:#%s">%s</span>'
                     '<span style="font-size:11.5px;color:#7A828C">%s</span></div>'
                     % (P.header_bg, esc(t["label"]), esc(t.get("subtitle", ""))))
    if t.get("goals"):
        inner.append('<div style="background:#fff;border:1px solid #%s;border-radius:10px;'
                     'padding:15px 17px;margin-bottom:10px">%s</div>'
                     % (pal["rule"], "".join(goal_block(g, pal, numbers_only)
                                             for g in t["goals"])))
    if t.get("renewal_tracker"):
        inner.append(renewal_tracker(t["renewal_tracker"], pal, P, numbers_only))
    if t.get("stats"):
        inner.append('<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:10px">%s</div>'
                     % "".join(card(s.get("label"), s.get("value"), s.get("sub", ""),
                                    s.get("tone", "neutral"), pal) for s in t["stats"]))
    if t.get("narrative") and not numbers_only:
        inner.append('<p style="font-size:12.5px;line-height:1.6;color:#2C3138;'
                     'margin:11px 2px 0">%s</p>' % esc(t["narrative"]))
    return '<div style="flex:1;min-width:340px">%s</div>' % "".join(inner)


def track_has_content(t, numbers_only):
    return bool(t.get("goals") or t.get("renewal_tracker") or t.get("stats")
                or (t.get("narrative") and not numbers_only))


def track_row(tracks, pal, P, numbers_only=False):
    # A track with nothing under its heading is a heading over a hole — dropped.
    shown = [t for t in tracks if track_has_content(t, numbers_only)]
    if not shown:
        return ""
    return ('<div style="display:flex;gap:20px;flex-wrap:wrap;align-items:flex-start">%s</div>'
            % "".join(track_group(t, pal, P, numbers_only) for t in shown))


def renewal_tracker(r, pal, P, numbers_only=False):
    """Renewals are measured against 100%, not against a currency target — every renewal
    not secured is leakage. The ghost marker shows where the bar sat at the last forecast,
    because 'we went from 20% to 50%' is the sentence someone actually wants.

    numbers_only keeps the bar and its figures and drops the three written parts — the
    note, the at-risk list and the resolved list. The at-risk *value* stays: it is a
    number, and it is the segment drawn on the bar."""
    due = float(r.get("value_due") or 0)
    sec = float(r.get("value_secured") or 0)
    prev = float(r.get("value_secured_prev") or 0)
    p_now = (sec / due) if due else 0.0
    p_prev = (prev / due) if due else 0.0
    at_risk = float(r.get("value_at_risk") or 0)
    p_risk = (at_risk / due) if due else 0.0

    moved = ""
    if abs(p_now - p_prev) > 0.005:
        moved = (f'<span style="color:#1E6B34;font-weight:600">'
                 f'&#9650; {(p_now-p_prev)*100:.0f} pts since last</span>')

    ghost = ""
    if p_prev > 0.005:
        ghost = (f'<div style="position:absolute;left:{min(p_prev,1)*100:.1f}%;top:-3px;'
                 f'bottom:-3px;width:2px;background:#{P.header_bg};opacity:.55"></div>')

    risk_seg = ""
    if p_risk > 0.005:
        risk_seg = (f'<div style="position:absolute;left:{min(p_now,1)*100:.1f}%;top:0;bottom:0;'
                    f'width:{min(p_risk,1-min(p_now,1))*100:.1f}%;background:#F3C9C4"></div>')

    rows = []
    for x in ([] if numbers_only else r.get("at_risk", [])):
        rows.append(f"""<li style="margin-bottom:7px;line-height:1.5">
          <b>{esc(x.get('account',''))}</b> · {money(x.get('value'))} ·
          <span style="color:#A32C22">{esc(x.get('why',''))}</span>
          <span style="color:#7A828C"> — {esc(x.get('due',''))}</span></li>""")
    at_risk_html = (f'<div style="margin-top:14px"><div style="font-size:12px;font-weight:700;'
                    f'margin-bottom:7px">At risk</div><ul style="margin:0;padding-left:17px;'
                    f'font-size:12.5px">{"".join(rows)}</ul></div>') if rows else ""

    closed = []
    for x in ([] if numbers_only else r.get("closed_since", [])):
        good = x.get("outcome", "").lower() in ("renewed", "expansion", "auto-renewed")
        ink = "#1E6B34" if good else "#A32C22"
        closed.append(f"""<li style="margin-bottom:6px;line-height:1.5">
          <b>{esc(x.get('account',''))}</b> · {money(x.get('value'))} ·
          <span style="color:{ink};font-weight:600">{esc(x.get('outcome',''))}</span>
          {(' — ' + esc(x.get('note',''))) if x.get('note') else ''}</li>""")
    closed_html = (f'<div style="margin-top:14px"><div style="font-size:12px;font-weight:700;'
                   f'margin-bottom:7px">Resolved since last forecast</div>'
                   f'<ul style="margin:0;padding-left:17px;font-size:12.5px">'
                   f'{"".join(closed)}</ul></div>') if closed else ""

    return f"""<div style="background:#fff;border:1px solid #{pal['rule']};border-radius:10px;
      padding:16px 18px">
      <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px">
        <div style="font-size:13px;font-weight:600">Renewal coverage
          <span style="color:#7A828C;font-weight:400">· goal is 100%</span></div>
        <div style="font-size:12.5px"><b>{money(sec)}</b>
          <span style="color:#7A828C">of {money(due)} due</span>
          <span style="font-weight:700;margin-left:8px">{p_now*100:.0f}%</span></div>
      </div>
      <div style="position:relative;background:#{pal['rule']};border-radius:10px;height:12px;
        overflow:hidden">
        <div style="width:{min(p_now,1)*100:.1f}%;height:100%;background:#1E6B34"></div>
        {risk_seg}{ghost}
      </div>
      <div style="font-size:11.5px;color:#7A828C;margin-top:6px">
        {moved or 'no movement since last forecast'}
        {(' · <span style="color:#A32C22">' + money(at_risk) + ' at risk</span>') if at_risk else ''}
        {(' · ' + esc(r.get('note',''))) if r.get('note') and not numbers_only else ''}
      </div>
      {closed_html}{at_risk_html}</div>"""


def by_rep_block(reps, pal):
    """Open pipeline per owner, as its own block.

    It used to travel in the period's generic `stats` list, which meant the only way to
    take it off the page was to delete every stat card with it. A dedicated key can be
    dropped on its own — and is, when the payload says `by_rep_display: notes_only`.
    The figures are still computed and recorded either way; this only decides whether a
    team call opens on a row of per-person totals."""
    cards = "".join(card(r.get("label") or r.get("owner"), r.get("value"), r.get("sub", ""),
                         r.get("tone", "neutral"), pal) for r in reps)
    return ('<div style="margin-top:14px"><div style="font-size:11px;font-weight:700;'
            'letter-spacing:.06em;text-transform:uppercase;color:#7A828C;margin-bottom:8px">'
            'By owner</div><div style="display:flex;gap:12px;flex-wrap:wrap">%s</div></div>'
            % cards)


def segment_table(t, pal, as_of=""):
    """An inventory of deals for one segment — a region, a sector, whatever field the CRM
    tags accounts with. Every type is in it, renewals and expansion included, because the
    person running that part of the call owns all of them.

    It is deliberately not the engagement table: no ranking, no trend, no 'where it
    stands'. That table compares like with like and so stays new business only; this one
    lists what is there. Rows are printed in the order given — the payload sorts (stage,
    most advanced first, then amount), the renderer does not second-guess it."""
    rows = t.get("rows") or []
    th = 'style="padding:10px 12px"'
    body = []
    total = 0.0
    for r in rows:
        try:
            total += float(r.get("amount") or 0)
        except (TypeError, ValueError):
            pass
        cd = str(r.get("close_date") or "")
        past = r.get("past_due")
        if past is None:
            past = bool(as_of) and len(cd) >= 10 and cd[:10] < str(as_of)[:10]
        date_style = ' style="color:#A32C22;font-weight:600"' if past else ""
        orig = ""
        oc = str(r.get("original_currency") or "").upper()
        if oc and oc != _BASE and r.get("original_amount") not in (None, ""):
            try:
                orig = (f'<div style="color:#7A828C;font-size:11px;font-weight:400">'
                        f'{esc(oc)} {float(r["original_amount"]):,.0f}</div>')
            except (TypeError, ValueError):
                orig = ""
        cat = (f'<div style="color:#7A828C;font-size:11px">{esc(r["forecast_category"])}</div>'
               if r.get("forecast_category") else "")
        pushes = r.get("pushes")
        body.append(f"""<tr style="border-bottom:1px solid #{pal['rule']}">
  <td style="padding:10px 12px;vertical-align:top;font-weight:600;font-size:12.5px">{esc(r.get('account',''))}</td>
  <td style="padding:10px 12px;vertical-align:top;font-size:12.5px">{esc(r.get('type',''))}</td>
  <td style="padding:10px 12px;vertical-align:top;font-size:12.5px;white-space:nowrap">{esc(r.get('owner',''))}</td>
  <td style="padding:10px 12px;vertical-align:top;font-size:12.5px">{esc(r.get('stage',''))}{cat}</td>
  <td style="padding:10px 12px;vertical-align:top;font-size:12.5px;white-space:nowrap"><span{date_style}>{show_date(cd)}</span></td>
  <td style="padding:10px 12px;vertical-align:top;text-align:right;white-space:nowrap;
    font-weight:600;font-size:12.5px">{money(r.get('amount'))}{orig}</td>
  <td style="padding:10px 12px;vertical-align:top;text-align:center;font-size:12.5px">{esc('' if pushes is None else pushes)}</td>
  <td style="padding:10px 12px;vertical-align:top;font-size:12px;line-height:1.5">{esc(r.get('next_step') or '(none recorded)')}</td></tr>""")
    totals = t.get("totals") or {}
    count = totals.get("count", len(rows))
    amount = totals.get("amount", total)
    if not rows:
        body.append(f'<tr><td colspan="8" style="padding:14px 12px;font-size:12.5px;'
                    f'color:#7A828C">{esc(t.get("empty_note") or "No open deals in this window.")}</td></tr>')
    else:
        body.append(f"""<tr style="background:#F4F5F7;font-weight:700;font-size:12.5px">
  <td style="padding:10px 12px" colspan="5">Total · {esc(count)} deal{'' if count == 1 else 's'}</td>
  <td style="padding:10px 12px;text-align:right;white-space:nowrap">{money(amount)}</td>
  <td colspan="2"></td></tr>""")
    sub = t.get("subtitle")
    if sub is None:
        figs = [{"value": f"{count} deal{'' if count == 1 else 's'}"},
                {"value": amount, "suffix": "total"}] + list(t.get("figures") or [])
        sub_html = figures_line(figs)
    else:
        sub_html = esc(sub)
    tbl = f"""<div style="background:#fff;border:1px solid #{pal['rule']};border-radius:10px;
      overflow:hidden"><div style="overflow-x:auto">
      <table style="border-collapse:collapse;width:100%;min-width:900px">
      <thead><tr style="background:#{pal['header']};color:#fff;font-size:11px;
        text-transform:uppercase;letter-spacing:.05em;text-align:left">
        <th {th}>Account</th><th {th}>Type</th><th {th}>Owner</th><th {th}>Stage</th>
        <th {th}>Close</th><th style="padding:10px 12px;text-align:right">Amount</th>
        <th style="padding:10px 12px;text-align:center">Pushes</th>
        <th style="padding:10px 12px;width:32%">Next step</th></tr></thead>
      <tbody>{''.join(body)}</tbody></table></div></div>"""
    return f"""<section style="margin-bottom:26px">
  <div style="display:flex;align-items:baseline;gap:10px;margin-bottom:12px;flex-wrap:wrap">
    <h2 style="font-size:15px;margin:0;color:#1A1A1A">{esc(t.get('title',''))}</h2>
    <span style="font-size:12px;color:#7A828C">{sub_html}</span></div>
  {tbl}</section>"""


def section(title, subtitle, inner, pal):
    return f"""<section style="margin-bottom:26px">
  <div style="display:flex;align-items:baseline;gap:10px;margin-bottom:12px">
    <h2 style="font-size:15px;margin:0;color:#1A1A1A">{esc(title)}</h2>
    <span style="font-size:12px;color:#7A828C">{esc(subtitle)}</span></div>
  {inner}</section>"""


def render(p):
    import sheetstyle as S
    set_currency(p.get("base_currency"))
    numbers_only = layout_of(p) == "numbers_only"
    by_rep_on = str(p.get("by_rep_display") or "cards").strip().lower() \
        .replace("-", "_") != "notes_only"
    brand = S.load_brand(p.get("project_root"))
    P = S.Palette(brand)
    pal = {"rule": P.rule, "accent": P.accent, "accent_ink": P.accent_ink,
           "header": P.header_bg, "band": P.band}

    alerts = "".join(
        f"""<div style="background:#fff;border-left:4px solid #{P.accent};
          border:1px solid #{P.rule};border-left:4px solid #{P.accent};
          border-radius:8px;padding:12px 15px;margin-bottom:10px">
          <div style="font-weight:700;font-size:13px;margin-bottom:3px">{esc(a.get('title',''))}</div>
          <div style="font-size:12.5px;color:#3A4048;line-height:1.55">{esc(a.get('detail',''))}</div>
        </div>""" for a in ([] if numbers_only else p.get("alerts", [])))

    def card_block(title, items):
        return ('<div style="flex:1;min-width:330px">'
                '<div style="font-size:11px;font-weight:700;letter-spacing:.06em;'
                'text-transform:uppercase;color:#%s;margin-bottom:8px">%s</div>'
                '<div style="display:flex;gap:10px;flex-wrap:wrap">%s</div></div>'
                % (P.header_bg, esc(title),
                   "".join(card(c.get("label"), c.get("value"), c.get("sub", ""),
                                c.get("tone", "neutral"), pal) for c in items)))

    # Top-line numbers split by motion as well. A single "pipeline" figure mixing new
    # business with renewals is the number most likely to be quoted on a call and least
    # likely to mean anything.
    hc = p.get("headline_cards")
    if isinstance(hc, dict):
        groups = [(k, v) for k, v in hc.items() if v]
        if len(groups) == 1:
            # One motion tracked — drop the group heading, it labels nothing.
            cards = ('<div style="display:flex;gap:10px;flex-wrap:wrap">'
                     + "".join(card(c.get("label"), c.get("value"), c.get("sub", ""),
                                    c.get("tone", "neutral"), pal) for c in groups[0][1])
                     + "</div>")
        else:
            cards = ('<div style="display:flex;gap:20px;flex-wrap:wrap">'
                     + "".join(card_block(k, v) for k, v in groups) + "</div>")
    else:
        cards = "".join(card(c.get("label"), c.get("value"), c.get("sub", ""),
                             c.get("tone", "neutral"), pal) for c in (hc or []))

    body = []
    band = "" if numbers_only else currency_band(p, pal)
    if band:
        body.append(band)
    if alerts:
        body.append(section("Needs your attention",
                            "material movement at quarter or year level", alerts, pal))
    if cards:
        body.append(f'<div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:26px">{cards}</div>')

    for per in p.get("periods", []):
        inner = []
        if per.get("tracks"):
            inner.append(track_row(per["tracks"], pal, P, numbers_only))
        if per.get("goals"):
            inner.append('<div style="background:#fff;border:1px solid #%s;border-radius:10px;'
                         'padding:16px 18px">%s</div>'
                         % (pal["rule"], "".join(goal_block(g, pal, numbers_only)
                                                 for g in per["goals"])))
        if per.get("renewals"):
            inner.append('<div style="margin-top:12px">%s</div>'
                         % renewal_tracker(per["renewals"], pal, P, numbers_only))
        if per.get("stats"):
            inner.append('<div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:12px">%s</div>'
                         % "".join(card(s.get("label"), s.get("value"), s.get("sub", ""),
                                        s.get("tone", "neutral"), pal) for s in per["stats"]))
        if per.get("by_rep") and by_rep_on:
            inner.append(by_rep_block(per["by_rep"], pal))
        if per.get("narrative") and not numbers_only:
            inner.append(f'''<p style="font-size:13px;line-height:1.65;color:#2C3138;
              margin:14px 2px 0">{esc(per["narrative"])}</p>''')
        body.append(section(per.get("title", ""), per.get("subtitle", ""),
                            "".join(inner), pal))

    if p.get("deals"):
        tbl = f"""<div style="background:#fff;border:1px solid #{pal['rule']};border-radius:10px;
          overflow:hidden"><div style="overflow-x:auto">
          <table style="border-collapse:collapse;width:100%;min-width:900px">
          <thead><tr style="background:#{pal['header']};color:#fff;font-size:11px;
            text-transform:uppercase;letter-spacing:.05em;text-align:left">
            <th style="padding:10px 12px">Account</th><th style="padding:10px 12px">Engagement</th>
            <th style="padding:10px 12px">Stage</th>
            <th style="padding:10px 12px;text-align:right">Amount</th>
            <th style="padding:10px 12px;width:34%">Where it stands</th>
            <th style="padding:10px 12px;width:22%">Next step</th></tr></thead>
          <tbody>{deal_rows(p['deals'], pal)}</tbody></table></div></div>"""
        body.append(section(p.get("deals_title", "New business — deal detail"),
                            p.get("deals_subtitle",
                                  "new business only, ranked by engagement"), tbl, pal))

    for t in p.get("segment_tables") or []:
        body.append(segment_table(t, pal, p.get("as_of", "")))

    gen = esc(p.get("generated", ""))
    # Stated in every layout and whatever the payload left out. The band above is a
    # convenience; this line is the disclosure.
    cur_note = " · " + currency_line(p)
    source = esc(p.get("source_note") or "engagement from CRM activity, email and calendar"
                 " · figures from the project registries")
    # A numbers-only page takes its headline as figures where they are given, so the one
    # line under the title is formatted by the same rule as every other number on it.
    # A written headline wins in the full layout; the figures are the fallback, and the
    # whole headline in numbers_only.
    hf = p.get("headline_figures")
    if hf and (numbers_only or not p.get("headline")):
        headline = figures_line(hf)
    else:
        headline = esc(p.get("headline", ""))
    return f"""<!doctype html><meta charset="utf-8">
<title>{esc(p.get('title','Forecast update'))}</title>
<body style="margin:0;padding:26px;background:#F4F5F7;color:#1A1A1A;
 font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif">
<div style="max-width:1240px;margin:0 auto">
  <div style="background:#{P.header_bg};color:#{P.header_fg};border-radius:12px;
    padding:20px 24px;margin-bottom:22px">
    <div style="font-size:11px;letter-spacing:.09em;text-transform:uppercase;opacity:.75">
      {esc(p.get('cadence',''))} forecast · {esc(p.get('scope',''))}</div>
    <h1 style="font-size:21px;margin:6px 0 0">{esc(p.get('title',''))}</h1>
    <div style="font-size:13px;opacity:.85;margin-top:7px;line-height:1.55">
      {headline}</div>
  </div>
  {''.join(body)}
  <div style="color:#98A0AA;font-size:11px;margin-top:22px">Generated {gen} ·
    {source}{cur_note}</div>
</div></body>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.render, encoding="utf-8") as f:
        payload = json.load(f)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render(payload))
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
