#!/usr/bin/env python3
"""
Tests for the daily brief's news sweep (.sales-system/scripts/market_sweep.py): the
budgeted, relationship-aware rotation that replaced the weekday hash rotation in 0.18.0.

Run from the repo root:   python3 -m unittest discover -s tests -v

Every test builds a throwaway project folder — the repo's own schemas plus CSV
registries — so nothing here reads a real folder, a CRM or the network. The fixture book
is ~520 accounts across every relationship class, the size of the live book whose daily
brief FAILED every morning under 0.16.0 because its plan grew with its backlog.
"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO, ".sales-system", "scripts")
sys.path.insert(0, SCRIPTS)

import market_sweep as M  # noqa: E402
import run_integrity as R  # noqa: E402

TODAY = date(2026, 12, 15)          # a Tuesday


def iso(d):
    return d.isoformat() if d else ""


def write_csv(root, rel, header, rows):
    import csv
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([r.get(h, "") for h in header])


def make_book(root, config_extra=""):
    """A ~520-account book: 8 competitors, 40 customers, 45 deals, ~440 lead-only
    companies across every lead class, a few excluded leads, five watched themes."""
    os.makedirs(os.path.join(root, ".sales-system"), exist_ok=True)
    shutil.copytree(os.path.join(REPO, ".sales-system", "schemas"),
                    os.path.join(root, ".sales-system", "schemas"))
    os.makedirs(os.path.join(root, "00-Config"), exist_ok=True)
    with open(os.path.join(root, "00-Config", "config.md"), "w", encoding="utf-8") as f:
        f.write("# config\n\n- brief_days: mon-fri\n" + config_extra)

    write_csv(root, "04-Competitors/competitors.csv", ["id", "name", "tier", "aliases"],
              [{"id": f"COMP-{i:03d}", "name": f"Rival {i}", "tier": "1"} for i in range(8)])

    ren = []
    for i in range(40):
        if i < 3:
            end = TODAY + timedelta(days=5 + i)            # inside 14 days: imminent
        elif i < 11:
            end = TODAY + timedelta(days=30 + i)           # inside 90 days: renewing
        else:
            end = TODAY + timedelta(days=200 + i)          # plain customer
        ren.append({"id": f"REN-{i:03d}", "account_name": f"Customer {i}",
                    "contract_end_date": iso(end), "status": "Active"})
    write_csv(root, "08-Renewals/renewals.csv",
              ["id", "account_name", "contract_end_date", "status"], ren)

    opps = []
    for i in range(45):
        if i < 5:
            close = TODAY + timedelta(days=2 + i)          # imminent
        elif i < 15:
            close = TODAY + timedelta(days=20 + i)         # closing inside 60
        elif i < 18:
            close = TODAY - timedelta(days=10 + i)         # past
        else:
            close = TODAY + timedelta(days=120 + i)        # open deal
        opps.append({"id": f"OPP-{i:03d}", "name": f"Deal {i}", "account_name": f"Deal Co {i}",
                     "stage": "Discovery", "close_date": iso(close),
                     "amount": str(1000 * (i + 1)), "type": "New Business"})
    write_csv(root, "07-Opportunities/opportunities.csv",
              ["id", "name", "account_name", "stage", "close_date", "amount", "type"], opps)

    leads = []
    n = 0

    def lead(company, status, out=None, inn=None, conv=""):
        nonlocal n
        n += 1
        leads.append({"id": f"LEAD-{n:04d}", "last_name": f"L{n}", "company": company,
                      "status": status, "contactable": "Yes",
                      "last_outbound_date": iso(out), "last_inbound_date": iso(inn),
                      "converted_opp_id": conv})
    for i in range(20):
        lead(f"Engaged Co {i}", "Working", TODAY - timedelta(days=20), TODAY - timedelta(days=10))
    for i in range(80):
        lead(f"Waiting Co {i}", "Working", TODAY - timedelta(days=5 + i % 30))
    for i in range(100):
        lead(f"Cold Co {i}", "Working", TODAY - timedelta(days=60 + i))
    for i in range(230):
        lead(f"New Co {i}", "New")
        if i % 10 == 0:
            lead(f"New Co {i}", "")                      # two leads, still never contacted
    for i in range(10):
        lead(f"Sequence Co {i}", "In Sequence")
    for i in range(5):
        lead(f"Partner Held Co {i}", "Passed to Partner")
    for i in range(5):
        lead(f"Dead Co {i}", "Disqualified")
    write_csv(root, "06-Leads/leads.csv",
              ["id", "last_name", "company", "status", "contactable", "last_outbound_date",
               "last_inbound_date", "converted_opp_id"], leads)

    themes = [{"id": f"WATCH-{i:03d}", "term": f"Theme {i}", "kind": "Theme", "lens": "deal",
               "why": "x", "enabled": "Yes", "cadence": "Weekly"} for i in range(4)]
    themes.append({"id": "WATCH-100", "term": "Hot theme", "kind": "Regulation", "lens": "deal",
                   "why": "x", "enabled": "Yes", "cadence": "Daily"})
    write_csv(root, "03-Market/watchlist.csv",
              ["id", "term", "kind", "lens", "why", "enabled", "cadence", "sources",
               "linked_account", "linked_id", "last_checked"], themes)
    write_csv(root, "11-Partners/partners.csv",
              ["id", "name", "partner_type", "motion", "status"], [])


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out, \
            contextlib.redirect_stderr(io.StringIO()):
        rc = fn(*a, **k)
    return rc, out.getvalue()


def plan_json(root, day, meetings=()):
    quiet(M.plan, root, day, meetings, True)
    with open(os.path.join(root, ".sales-system", "cache", M.PLAN), encoding="utf-8") as f:
        return json.load(f)


def everything_planned(p):
    return {gk: [x["key"] for x in v] for gk, v in p["groups"].items()}


def record(root, day, searched, newsletters=True):
    payload = {"searched": searched}
    if newsletters:
        payload["newsletters"] = {"issues_read": 0}
    return quiet(M.record, root, payload, day)


class Book(unittest.TestCase):
    config = ""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sweep-")
        make_book(self.root, self.config)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)


class TestClasses(Book):
    def test_fixture_is_a_large_book_and_every_class_is_present(self):
        g, _, _, q = M.build(self.root, TODAY)
        items = [x for gk in ("customers", "prospects") for x in g[gk]] + \
            [x for x in q["queued"] + q["not_due"] if x["group"] in ("customers", "prospects")]
        self.assertGreaterEqual(len(items), 500)
        classes = {x["class"] for x in items}
        for c in ("imminent", "closing", "renewing", "past_close", "deal", "customer",
                  "engaged", "waiting", "cold", "new"):
            self.assertIn(c, classes)

    def test_sequence_leads_are_waiting_and_partner_held_leads_are_out(self):
        g, _, _, q = M.build(self.root, TODAY)
        allx = {x["name"]: x for gk in g for x in g[gk]}
        allx.update({x["name"]: x for x in q["queued"] + q["not_due"]})
        self.assertEqual(allx["Sequence Co 0"]["class"], "waiting")
        self.assertNotIn("Partner Held Co 0", allx)
        self.assertNotIn("Dead Co 0", allx)
        self.assertEqual(allx["New Co 0"]["class"], "new")     # a blank second lead too


class TestBudget(Book):
    def test_plan_never_exceeds_the_budget(self):
        p = plan_json(self.root, TODAY)
        planned = sum(len(v) for v in p["groups"].values())
        self.assertLessEqual(planned, p["queue"]["budget"])
        self.assertEqual(p["queue"]["budget"], 30)
        self.assertTrue(p["queue"]["queued"], "a 520-account book on day one must queue")

    def test_queue_lives_outside_groups(self):
        p = plan_json(self.root, TODAY)
        self.assertEqual(set(p["groups"]), set(M.GROUPS))
        self.assertIn("queued", p["queue"])

    def test_imminent_and_meeting_are_planned_even_with_a_tiny_budget(self):
        with open(os.path.join(self.root, "00-Config", "config.md"), "a") as f:
            f.write("- news_sweep_budget: 1\n")
        p = plan_json(self.root, TODAY, ["Cold Co 3"])
        daily = {x["name"] for gk in p["groups"] for x in p["groups"][gk] if x["tier"] == "daily"}
        for name in ["Deal Co 0", "Deal Co 4", "Customer 0", "Customer 2", "Cold Co 3"]:
            self.assertIn(name, daily)

    def test_class_off_leaves_it_out_entirely(self):
        with open(os.path.join(self.root, "00-Config", "config.md"), "a") as f:
            f.write("- news_sweep_cadence: new=off\n")
        g, _, _, q = M.build(self.root, TODAY)
        allx = [x for gk in g for x in g[gk]] + q["queued"] + q["not_due"]
        self.assertFalse([x for x in allx if x["class"] == "new"])
        self.assertEqual(q["off"].get("new"), 230)


class TestRecord(Book):
    def test_queued_items_are_not_gaps(self):
        p = plan_json(self.root, TODAY)
        self.assertTrue(p["queue"]["queued"])
        rc, out = record(self.root, TODAY, everything_planned(p))
        self.assertEqual(rc, 0, out)
        self.assertNotIn("GAP", out)
        run = M.latest(self.root)
        self.assertEqual(run["gaps"], {})
        self.assertEqual(run["queued"], len(p["queue"]["queued"]))
        self.assertIn("queued for later runs", run["line"])

    def test_a_planned_item_left_out_is_a_gap(self):
        p = plan_json(self.root, TODAY)
        s = everything_planned(p)
        dropped = s["prospects"].pop()
        rc, out = record(self.root, TODAY, s)
        self.assertEqual(rc, 1)
        self.assertIn(dropped, M.latest(self.root)["gaps"]["prospects"])

    def test_a_bulk_claim_is_not_credited(self):
        p = plan_json(self.root, TODAY)
        s = everything_planned(p)
        for x in p["queue"]["queued"] + p["queue"]["not_due"]:
            s.setdefault(x["group"], []).append(x["key"])
        rc, out = record(self.root, TODAY, s)
        self.assertIn("WARNING", out)
        ls = M.load_record(self.root)["last_searched"]
        self.assertEqual(len(ls), sum(len(v) for v in p["groups"].values()))

    def test_a_few_honest_extras_are_credited(self):
        p = plan_json(self.root, TODAY)
        s = everything_planned(p)
        extra = p["queue"]["queued"][:3]
        for x in extra:
            s[x["group"]].append(x["key"])
        rc, out = record(self.root, TODAY, s)
        self.assertEqual(rc, 0, out)
        ls = M.load_record(self.root)["last_searched"]
        for x in extra:
            self.assertEqual(ls[f"{x['group']}:{x['key']}"], TODAY.isoformat())

    def test_a_stale_plan_from_the_prototype_is_rebuilt(self):
        """The 0.16 prototype wrote `_queue` inside groups and no top-level queue."""
        cache = os.path.join(self.root, ".sales-system", "cache")
        os.makedirs(cache, exist_ok=True)
        with open(os.path.join(cache, M.PLAN), "w") as f:
            json.dump({"date": TODAY.isoformat(), "groups": {
                "_queue": {"budget": 30, "queued": [], "not_due": []}}}, f)
        rc, out = record(self.root, TODAY, {})
        self.assertEqual(rc, 1)                              # planned items were not searched
        self.assertTrue(M.latest(self.root)["gaps"])


class TestMeetingToday(Book):
    def test_a_meeting_moves_an_account_out_of_the_rotation(self):
        p0 = plan_json(self.root, TODAY)
        rotated = next(x for x in p0["groups"]["prospects"] if x["tier"] == "rotation")
        queued = next(x for x in p0["queue"]["queued"] if x["group"] == "prospects")
        for target in (rotated, queued):
            p = plan_json(self.root, TODAY, [target["name"]])
            hits = [x for x in p["groups"]["prospects"] if x["key"] == target["key"]]
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["tier"], "daily")
            self.assertEqual(hits[0]["reason"], "meeting today")
            self.assertFalse([x for x in p["queue"]["queued"] if x["key"] == target["key"]])

    def test_a_meeting_on_a_not_due_account_still_plans_it(self):
        p = plan_json(self.root, TODAY)
        record(self.root, TODAY, everything_planned(p))
        tomorrow = TODAY + timedelta(days=1)
        searched = next(x for x in p["groups"]["prospects"] if x["tier"] == "rotation")
        p2 = plan_json(self.root, tomorrow, [searched["name"]])
        hit = [x for x in p2["groups"]["prospects"] if x["key"] == searched["key"]]
        self.assertEqual([x["reason"] for x in hit], ["meeting today"])


class TestSimulation(Book):
    def simulate(self, runs, start=TODAY):
        """`runs` weekday briefs, each searching exactly what was planned."""
        d, n, stats = start, 0, []
        while n < runs:
            if d.weekday() < 5:
                p = plan_json(self.root, d)
                rc, out = record(self.root, d, everything_planned(p))
                self.assertEqual(rc, 0, f"{d}: {out}")
                rec = M.load_record(self.root)
                first = M.D(rec["first_run"])
                stats.append({"day": d, "planned": sum(len(v) for v in p["groups"].values()),
                              "hard": p["queue"]["hard"], "budget": p["queue"]["budget"],
                              "behind": M.behind(p["queue"], (d - first).days)})
                n += 1
            d += timedelta(days=1)
        return stats

    def test_twelve_weeks_at_the_default_budget(self):
        """The book needs more than the budget at full cadence; nothing may reach 2x."""
        stats = self.simulate(60)
        for s in stats:
            if s["hard"] <= s["budget"]:
                self.assertLessEqual(s["planned"], s["budget"], s["day"])
            self.assertEqual(s["behind"], [], f"{s['day']}: "
                             + ", ".join(x["name"] for x in s["behind"][:5]))
        _, _, _, q = M.build(self.root, TODAY + timedelta(days=84))
        self.assertGreater(q["need_per_run"], q["budget"])  # the queue was really exercised

    def test_a_budget_too_small_for_the_book_trips_begin(self):
        with open(os.path.join(self.root, "00-Config", "config.md"), "a") as f:
            f.write("- news_sweep_budget: 8\n")
        stats = self.simulate(40)
        self.assertTrue(any(s["behind"] for s in stats))
        for s in stats:
            if s["hard"] <= s["budget"]:
                self.assertLessEqual(s["planned"], s["budget"])
        day = stats[-1]["day"] + timedelta(days=1)
        trips = R.tripwires(self.root, day)
        self.assertTrue(any("behind their search cadence" in t for t in trips), trips)


class TestConfig(Book):
    def test_add_config_appends_the_new_keys_and_keeps_existing_ones(self):
        p = os.path.join(self.root, "00-Config", "config.md")
        with open(p, "a") as f:
            f.write("- news_sweep_budget: 45   # mine\n")
        added = M.add_config_keys(self.root)
        self.assertIn("news_sweep_cadence", added)
        self.assertIn("news_sweep_lead_statuses_excluded", added)
        self.assertNotIn("news_sweep_budget", added)
        with open(p) as f:
            text = f.read()
        self.assertIn("- news_sweep_budget: 45   # mine", text)
        self.assertEqual(M.cfg_int(self.root, "news_sweep_budget"), 45)

    def test_selftest(self):
        rc, out = quiet(M.selftest)
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
