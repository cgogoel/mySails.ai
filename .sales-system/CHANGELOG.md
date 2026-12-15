# Support layer changelog

What changed in each release of the generic layer, newest first. `upgrade.py` prints the entries
between a folder's version and the one it's moving to, so someone upgrading finds out what they
gained — and, more importantly, what quietly means something different now.

The format is one `## YYYY-MM-DD` heading per template version, matching `VERSION.json`.

## 2026-12-15

Scripts, skills and the release workflow. Plugin `0.18.0`; `requires_template` moves to
**2026-12-15**, because the daily brief's Step 6 now relies on the sweep queuing what it cannot
reach instead of failing on it. Run `update-system` — it adds up to three `news_sweep_*` keys to
your `config.md` — and in a split setup, run it with the device-copy steps.

**The daily brief's news sweep has a bounded size and stops failing on a large book.** Raised from
one folder with 548 prospect accounts, 391 of them never-contacted leads. Under 0.16 every account
was searched daily, on a weekday hash rotation, or as `overdue` after 7 days; whatever a run did not
reach became overdue and joined the next plan, so the plan grew with the backlog — 300+ searches
against a realistic 30–40 — every unsearched item was a GAP, and the brief reported FAILED every
morning with a message that said only that the book was bigger than the budget.

- **One budget: `news_sweep_budget`** (default 30) web searches a run, all four groups.
- **A cadence per relationship: `news_sweep_cadence`.** Days between searches, by what the folder
  already knows: `competitor=2, closing=3, top_deal=3, past_close=3, renewing=7, deal=7,
  engaged=7, customer=14, waiting=14, cold=30, new=45`. The lead classes read the lead registry's
  `last_outbound_date` / `last_inbound_date` (written by `activity_sync.py --lead-touch`): a reply
  within 60 days or a status of Engaged, Qualified or Replied to Sequence is `engaged`; an outbound
  within 45 days or In Sequence is `waiting`; never an outbound and every lead New is `new`;
  everything else `cold`. Any class can be `off` (`new=off`). Weekly watchlist themes are now
  searched weekly rather than every run.
- **Always covered, budget or not:** an account with a meeting today, and a close or renewal
  inside 14 days once its last search is `news_sweep_window_days` old — continuous coverage
  without re-reading the same window daily. Searching these every run let a quarter-end cluster
  of 25 closes take the whole budget for two weeks in simulation.
- **Queued, not gaps.** Due items beyond the budget are listed in the plan's `queue` (a top-level
  key of `market-sweep-plan.json`, not inside `groups`) and are never expected back by `--record`.
  They come first on a later run. The coverage line says how many were queued.
- **A close date already past** is its own class on a 3-day cadence instead of daily — stale close
  dates are common.
- **`--plan` says what the book needs** a run at the configured cadences against the budget, and
  breaks the book down by relationship.
- **The `--begin` tripwire measures real lag.** "N account(s) behind their search cadence (2x or
  more; the budget is too small for the book …)" replaces "N accounts not searched in 7+ days", and
  allows for the days with no brief. `--status` shows the budget, the queue and who is behind.
- **`--record` no longer credits a bulk claim.** More than a whole budget's worth of searches
  beyond the plan is refused with a warning in the Preflight line; a few honest extras (a queued
  account the run had time for) are credited. One folder's 9 December record marked 554 prospects
  "searched", which made the whole book look fresh.
- **`news_sweep_lead_statuses_excluded`** (default `passed to partner`) leaves lead statuses out of
  the prospect sweep — upstreamed from a local edit in the same folder.
- Removed: the weekday rotation, the `overdue` tier, `tier_of()` and `OVERDUE_DAYS`.
- **If your folder ran the 15 December prototype:** your `news_sweep_budget` line now means the
  whole run, not "rotation searches beyond the daily tier" — fix the comment beside it if it says
  the latter. Your `news_sweep_cadence` line keeps working; classes it does not name take their
  defaults.
- The release workflow now runs `tests/` and the sweep's selftest before packaging.

## 2026-11-24

Scripts, schemas, skills and `CONVENTIONS.md`. Plugin `0.17.0`; `requires_template` moves to
**2026-11-24**, because the forecast now calls a new script and a new `crm_sync.py` verb. Run
`update-system` — it adds a `segment` column to opportunities and five `forecast_*` keys to your
`config.md` — and in a split setup, run it with the device-copy steps.

**The forecast page can be a numbers-only reference sheet, with deal tables by region or
division.** Raised after one team's 23 November forecast, which read as a briefing when the call
uses it to look things up: the run had to strip keys out of the payload by hand, delete every stat
card to lose the by-rep row, and splice three division tables into the HTML before the footer.

- **`forecast_layout: numbers_only`** — header with a one-line numeric headline, headline cards,
  goal bars with their figures, the renewal coverage bar, stat cards and deal tables. The renderer
  skips alerts, every narrative, goal prose, the renewal note and lists, and the currency band,
  even when the payload carries them. The commentary still gets written; it goes to you in chat and
  into the snapshot `notes`. Default `full`, which is the page you have now.
- **The footer always states the currency** and what was converted, whatever the layout. Before,
  the only way to drop the band was to blank `base_currency`, which dropped the disclosure too.
- **`forecast_by_rep: notes_only`** keeps per-owner totals off the page. They travel in their own
  `by_rep` key now instead of the period's general stat cards, so they can go without taking the
  other cards with them — and they are recorded in the snapshot notes either way. Default `cards`.
- **Segment tables** (`forecast_segment_tables: true`, `forecast_segment_window: quarter`) — one
  table per value of a CRM tag, every open deal closing in the window, renewals and expansion
  included: account, type, owner, stage and forecast category, close date (past dates in red),
  converted amount with the original currency beneath, pushes, the next step verbatim, a total.
  An inventory, not a ranking, so it sits beside the new-business engagement table rather than
  contradicting it. The tag is used as recorded in the CRM and never reclassified.
- **`segment_field`** in `crm-profile/field-map.json` names the tag (`Account.Division__c`, with
  `segment_labels` and `segment_order`), and opportunities gain a **`segment`** column. It rides
  along in the `--sync-query` pull without being drift-checked, and **`crm_sync.py --fill`** writes
  it: that column only, existing rows only, never cleared by a blank — safe unattended. Connector
  records nested under a relationship (`{"Account": {"Division__c": …}}`) are now flattened, so a
  mapped related field is no longer silently absent.
- **`forecast_payload.py`** builds the standard payload from the folder — totals by track and
  category, goal bars, the engagement table with a facts-only "where it stands", the renewal bar,
  per-owner figures, segment tables, owner changes since the last forecast of the same cadence, and
  the snapshot row (`--snapshot-row`). Judgement goes in through `--merge`; a hand-typed number
  only through `overrides`, which the report lists. No more weekly hand-built generator.
- **One snapshot file name: `09-Briefs/Forecast/snapshots`.** A command handed the old
  `forecast-snapshots` name is pointed at it, and `csvguard --check-all` renames a lone old file;
  where both exist it stops and asks.
- **`forecast_exclude_stages`** keeps a stage (a pre-pipeline "Pursuit", say) out of every figure.
- **The system now asks how your team splits its pipeline.** The answer is recorded as
  `segment_split:`: `crm` (a region, division or sector field in the CRM), `owner` (the
  `territory` each person covers on the team roster), or `none`. It starts `unasked`, and setup,
  `update-system` and the forecast each ask until it is answered. Before asking they look for an
  existing division or region field, roster territories, or a split already described in your
  config, and offer what they find, but they never record the answer on their own. The setup
  dashboard has a required step for it under Opportunities.

**What this means for you:** nothing changes on the page until you change a key — the defaults are
today's layout. If your `config.md` describes a numbers-only page or division tables in prose, set
the keys; prose does not switch them. **CRM aggregates over a mixed-currency book are a trap**:
`SUM(Amount)` in Salesforce converts at the org's static rates before adding, so it does not
combine with folder-converted totals — select records, or group by currency (CONVENTIONS §8a).
Owner changes are now found by comparing runs, not from field history, which may not be tracked.

## 2026-11-16

Scripts, skills and `CONVENTIONS.md`. Plugin `0.16.0`; `requires_template` moves to
**2026-11-16**, because the daily brief now calls a new script. Run `update-system` — it also
adds twelve `news_sweep_*` keys to your `config.md` — and in a split setup, run it with the
device-copy steps.

**The daily brief's news sweep is required, covers your whole book, and is never silent.** The
live finding behind this release: from 10/29 to 11/16 one folder's brief carried no web news and
no newsletter summaries, and nothing noticed. The sweep was the one section with no evidence
check, was told to print nothing on a quiet morning, and was dropped when the scheduled prompt was
rewritten — so a missing section looked exactly like a quiet one. The watchlist's `last_checked`
had not moved since August.

- **`market_sweep.py`** plans and evidences the sweep. `--plan` lists what is due today and
  builds the newsletter query; `--record` stores what was read and searched, advances the
  last-searched date per account, stamps `last_checked` on every watchlist row swept, and prints
  the coverage line.
- **`run_integrity.py` requires it** (step `market_sweep`, "news sweep"): `--finish` fails a run
  with no sweep record, or one that left planned searches undone, and `--begin` trips on any
  customer or prospect not searched in more than 7 days. Governed by `news_sweep_required:`, not
  `preflight_required:`, so an override list written before this release does not drop it.
  `--skip` now warns on a step name it does not know.
- **Newsletters are fetched with their own query** — `from:(…) after:<last brief>` across every
  Gmail category. Gmail files nearly every newsletter in Promotions, which the activity ingest
  excludes; before, a newsletter appeared only when one happened to land in Primary. **What this
  means for you:** the first brief after upgrading may carry more newsletter items than you are
  used to — that is the sweep reading what it was always meant to.
- **Four search groups replace the small fixed budget.** Every competitor, every run. Customers
  renewing within 90 days and prospects closing within 60 days or among the 10 largest deals,
  every run; everyone else in the book on a weekday rotation, so each account is searched at
  least weekly. Watched themes (Daily and Weekly rows) every run. Watchlist Account and Prospect
  rows fold into the customer and prospect groups. Competitor news is no longer out of bounds in
  the daily: the line is now named news in, general commentary out.
- **The `## Market and news` section is always there.** Capped sub-groups (newsletters 5,
  customers, prospects, competitors and themes 3 each), then a one-line coverage summary — which
  on a quiet morning is the whole section. Content-lens items are shown, labelled, by default.
- **Config keys** — `news_sweep_required`, `_window_days`, `_newsletters`, `_competitors`,
  `_customers`, `_prospects`, `_market_themes`, `_customer_renewal_days`, `_prospect_close_days`,
  `_prospect_top_n`, `_quiet_morning`, `_content_lens`. `update-system` adds any that are missing
  with their defaults; `configure-project` confirms them at setup.

## 2026-10-29

Scripts, skills and `CONVENTIONS.md`. Plugin `0.15.0`; `requires_template` moves to
**2026-10-29**, because the daily brief now calls three new scripts. Run `update-system` — and
if your folder lives on your computer while Claude runs in the cloud, run it with the
device-copy steps in that skill, after **every** plugin update.

**The daily brief can no longer skip its ingest without saying so on line one, and telling
you.** The live finding behind this release: one folder's scheduled brief skipped the activity
ingest on nearly every run from late September to late October. Each brief said "ingest not
run" somewhere in its run notes and carried on; the activity cache held no mail after 09/23;
the 30-day floor went unmeasured for a month and, when finally recomputed, was 23 of 39 deals
and 46 of 61 leads — against a last reported figure of 2. Five weekday briefs never appeared
(the computer was away for a week and missed runs were folded into later ones), and nothing
pointed at the gap.

- **`run_integrity.py`** brackets every brief. `--begin` runs the registry check, records the
  run and reports tripwires: newest cached event more than 3 days old, expected brief days with
  no brief, a previous run that failed or never finished. `--finish` checks the evidence each
  required step left — not the run's own account — and writes the **Preflight line** as the
  brief's first line. Any tripwire or failure ends in a `NOTIFY:` line the run sends as a
  notification. `preflight_required:` in config.md changes which steps are required.
- **`ingest_gmail.py`** turns the mailbox read into the ingest — the connector's own output per
  query-day in, events out — so a run no longer hand-builds JSON or guesses deal ids. It flags
  suspect-empty and saturated days.
- **`floor_check.py`** computes both 30-day floors from the registries and the cache, every run.
  "Floor not recomputed" is no longer something a brief can say. Whose touch counts on a deal
  is `followup_deal_touch: any|own` in config.md; the default `any` counts a colleague's touch
  and names them, as the lead clock already did. Leads in `Nurture` and partner-held statuses
  are counted on the skip line, not in the floor; `lead_floor_statuses:` names the covered
  statuses exactly for a folder that wants a different set.
- **The CRM activity read is four queries, not two.** `--plan` printed `WhatId IN (…) OR WhoId
  IN (…)`; Salesforce rejects a semi-join inside `OR`, so a run that executed the plan as
  printed got `MALFORMED_QUERY` and no CRM evidence. It now prints Task and Event, each once for
  deal links and once for lead links.
- **Mail now reaches deals, not only leads.** The ingest matched mailbox events to deals by
  account name, which a mailbox event never carries — the domain index was an empty stub. It now
  matches by the address of a person on the deal, then (after a lead's own address) by a domain
  that names exactly one open deal, from `opportunity-contacts` and the new optional
  `00-Config/opp-domains.csv`. **What this means for you:** the first ingest after upgrading
  credits deals with mail that used to land nowhere, so deal touch dates move forward and the
  floor count falls. That is a correction, not an improvement in your follow-up.
- **The watermark is what was read, not when.** Each payload states its `window`; a source's
  `last_sync` is the end of that window. Before, it was always "today", so a partial read
  marked a gap as read.
- **Split setup: a verified device copy of the scripts.** Where the folder is on your computer
  and the plugin in a cloud session, the folder needs its own copy of the scripts. `update-system
  --device-copy` installs one with a hash manifest; `find_scripts.py` verifies it silently on
  every run. Before, the same copy produced a "falling back to a stale copy" warning on every
  run, which runs read as failure — and the advice it gave, "run update-system", could not fix
  it, because update-system treated the copy as leftovers to prune.
- **Received mail is read wherever it is filed, not just in the inbox.** The read was `in:inbox`
  plus `in:sent`. In a mailbox whose owner archives (or whose filters skip the inbox), customer
  replies are not in the inbox: on 2026-10-29 one live mailbox's inbox held one internal
  thread while five accounts' replies sat archived. The received query is now `-in:sent`.
  **What this means for you:** inbound counts rise after upgrading, and with them engagement
  scores, which gate Heating and Warm on inbound. Re-ingest at least 30 days of received mail
  to correct the history; until then older scores read colder than reality.
- **Second live pass, same day.** The first brief run on this layer printed `Preflight: OK`
  over a read that was not. What it found, and what changed:
  - *Sent mail, nothing received.* The run read 9 outbound and 0 inbound for the day; the
    mailbox held 35 received threads, three of them customer replies. `ingest_gmail.py` now
    lists a day with sent mail and no received mail as `one_sided_days`, and a weekday with
    no sent or no received query as `unqueried`; `--finish` fails both.
  - *CRM activity on records the folder doesn't have.* 21 of 62 CRM activities sat on 10
    leads and deals created in the CRM since the last import, three of them leads the user
    was working that morning. The ingest dropped them as "unattributable" and the run was
    green. The ingest now names those CRM ids (`NOT IN REGISTRY:`), the skill imports them
    and re-ingests the same payload, and `--finish` fails when a fifth or more of the read
    is on missing records.
  - *Drafts.* The run listed 23 deal and 45 lead floor breaches and staged no drafts.
    `drafts` is now a required step: breaches with no file written in `01-Tasks/Drafts/`
    during the run fail it, unless declared with `--skip --step drafts`.
  - *A tripwire is said once, not every day.* Missing-brief days are reported by the first
    run that sees them; before, the same five days would have tripped every run for three
    weeks.
  - *Every `NEEDS YOU` row is kept,* not the last three lines of the check, and the summary
    sentence is no longer counted as a row (the run reported 4 rows and could name 2).
  - *`owner_aliases:` and `internal_domains:`* in config.md. A renamed company keeps its old
    domain in use; without these, colleagues cc'd from it read as customers.
  - Skill: prose numbers quote the Preflight line; a CRM email logged by the user on the day
    they sent that subject is their outbound, not "direction unknown"; meetings read RSVPs.
- Gmail connector notes in the daily-brief skill: no dates in search results, no page token,
  `{}` returned for days that had mail, `-to:<own domain>` dropping threads. The read is one day
  at a time.

## 2026-09-15

Scripts, one schema, skills and `CONVENTIONS.md`. Plugin `0.14.0`; `requires_template` moves
to **2026-09-15**, because the skills now call `activity_sync.py --plan` and `--log` and read
a column the lead registry did not have. Run `update-system`; `csvguard --repair` adds the
column on first touch.

**Lead activity now syncs — from the CRM, into the folder, and back — the way deal activity
was supposed to.** The live finding behind this: the activity cache had two sources ever,
`gmail` and `calendar`. No CRM activity had been ingested in a month, for leads *or* deals;
the mailbox read was prescribed and ran every morning, the CRM read said "per the profile"
and never ran once. Deals barely noticed, because the user's own mailbox holds most deal
traffic. Leads paid for it: a colleague's logged calls and cadence sends exist only as CRM
activity linked to the lead, so every handed-over lead read as *no recorded touch* — 49 of 66
on one book — and `06-Leads/Notes/` sat empty while lead events went into the cache.

- **`activity_sync.py --plan`** prints the CRM activity read for the window: every activity
  linked to an open opportunity *or a lead in the registry*, bounded by the profile's query
  rules, first ingest sized to 90 days. It uses the profile's `activity` block where there is
  one and falls back to the CRM dialect's standard objects (Salesforce: Task and Event by
  `WhatId` and `WhoId`, as SOQL semi-joins so no id lists are pasted); with neither it exits 1
  and the brief says lead activity is unreadable. `--status --json` gains
  `crm_activity_synced` and `needs_crm_full_window`, judged separately from the mail sources.
- **The ingest resolves CRM ids.** Events may carry `opp_crm_id` / `lead_crm_id`; the script
  maps them through the registries' `crm_id` (both Salesforce id forms), fills a lead event's
  counterpart address from the registry so it dedups against the mailbox copy, keeps the
  owner's name as `by` and the CRM record id as `crm_id`, and takes an explicit `direction`
  where the CRM records one. An email with no knowable direction stays kind `email`: it counts
  for engagement and moves no clock, because a guessed direction resets a clock wrongly.
- **`activity_sync.py --log`** records one event the user reported — a call, an off-calendar
  meeting, a note — against a `LEAD-` or `OPP-` id through the same dedup, and for a lead
  rewrites the touch dates in the same command, so the lead the user just phoned is not
  *overdue* tomorrow. A later CRM copy of the same event enriches it rather than adding a row.
- **`last_outbound_by`** on the lead registry. A colleague's touch resets the lead clock — the
  clock asks whether the company has left this person alone — and the name says whose, so
  "last touch Cortney Lee, 08/12" is a different line from "you, 08/12". Blank means the
  user's own mailbox or calendar.
- **Daily brief:** Step 10 runs the CRM read after mail and calendar, on both registries, and
  says what it read in counts; Step 1a creates the lead's notes file when it is missing and
  writes a dated line for every lead with activity, colleagues' CRM-logged touches included,
  and lists leads under *Did automatically*; Step 3 shows the name beside every lead clock;
  Step 5 gains a *Log to CRM* queue kind — one card per lead or deal, **Log it** / **Not
  now**, offered only for what the CRM cannot see: reported calls, meetings and notes, and
  sent email only where the profile says the org does not auto-capture it.
- **lead-tracking, opportunity-tracking, meeting-notes:** recording what happened goes through
  `--log` before the prose note, and each offers the CRM activity log as its own card;
  meeting-notes' off-calendar ingest uses `--log` and accepts a lead.
- **configure-project / CONVENTIONS §7a:** `lead_link` is now read; the CRM activity read is
  prescribed alongside the mailbox read, and the colleague-touch and log-back rules are
  written down.

## 2026-09-14

Skills and `CONVENTIONS.md` only — no script or schema changed. Plugin `0.13.1`;
`requires_template` stays at **2026-09-04**.

**The scheduled brief leaves its cards waiting, instead of promising them.** 0.13.0 said the
approval cards would be "asked when the user next opens the session". They were not, and could
not be: a scheduled brief runs in its own session, a card is drawn only when the skill calls the
prompt tool during a turn, and opening a session is not a turn — so the cards appeared only once
the user typed something. Now the unattended run's last act, after the brief file is written and
every task is at *Awaiting Approval*, is to put out the first round of cards and stop; they are
on screen when the session is opened, an unanswered card moves nothing, and the closing message
names the phrase for the rest. That phrase — "show my queue", "what's waiting", "queue", or
"ready when you are" — works in any session on the folder and rebuilds the pending items as
cards from the task registry and the latest brief's *Ready when you are* block, minus anything
done since, without re-running the brief; the draft check runs again first, since time has
passed. Where the prompt tool is unavailable in the scheduled session, the run falls back to the
numbered block with the same closing message — and never again to the claim that cards will
appear by themselves.

## 2026-09-05

Skills and `CONVENTIONS.md` only — no script or schema changed. Plugin `0.13.0`;
`requires_template` stays at **2026-09-04**. Three rules from the second live morning, all about
the brief deciding on its own that something did not need reading or doing — and one change to
how the approval queue is answered.

**The approval queue is answered through prompts, not by typing numbers.** The brief used to end
with a numbered block and "reply with the numbers you want run, or `all`". Where the host offers
a structured question prompt (the `AskUserQuestion` card in Cowork and Claude Code), the queue
now goes out as cards, one question per item, in rounds of four ordered by consequence: *Send as
drafted / Edit first / Skip today* for a draft, *Close it / Leave open* for a looks-done, *Apply
as proposed / Decline* with the value quoted for a next step, close date, amount, stage or
sentiment, and a single *Push all / Show the diff / Not now* for the CRM push. *Other* on any card
is where an edit arrives — a changed date, a dropped paragraph — and is applied to that item before
it runs. There is no "run all" first question; the one bulk option, offered only past eight
ready-to-run drafts, still runs item by item behind the fences. The numbered block stays in the
brief file as the record, and is the fallback where no prompt exists. Unattended runs ask nothing
and execute nothing, as before; the items are asked when the user next opens the session.

**Every skill asks the same way, and the written form is a setting.** The rule is now
`CONVENTIONS.md` §3b, *How the system asks*, and each skill's own asks are converted to it:
the approval-flow push and the won-deal customer and renewal rows in `opportunity-tracking`;
disqualify, hold, duplicate merge, the push and CRM conversion in `lead-tracking`; the champion,
renewal fields, next step, sentiment, push and activity log in `meeting-notes`; every clarified
term and discount in `quote-generation`; the registration decision in `partner-tracking`; the
renewal opportunity in `renewals-tracking`; the inbox-scan watchlist in `market-tracking`;
angle and type in `demand-gen`; the existing-asset offer in `content-tailoring`; goal
confirmation in `forecast-update`; and the update offer in `update-system`. A new
`approval_style:` key in `config.md` — `prompts` by default, `numbered` to have every skill ask
in prose and take the reply by number — is set in `configure-project` Track 7 and changed with one
line later; a missing key means `prompts`, and the numbered form is also the automatic fallback
on any surface without cards.

**The brief reads the whole inbox and the whole sent folder, every run.** The ingest step said
"ingest the window's email" and left the fetch to the run, and a run that searched mail per
account found only the traffic it already knew to look for — no sent follow-ups, no replies on
threads whose subject named nothing tracked. The fetch is now fixed: two queries, `in:inbox` and
`in:sent` since the last brief (seven-day cap; 90 days when the cache cannot be trusted), paged
to exhaustion, handed to the ingest as one set so direction can be derived for both sides.
Attribution stays the script's job. The brief reports what it read — in, out, attributed,
unmatched — and a run that read nothing, or read no sent mail across a working window, says so
as a failure rather than a quiet morning. Step 1's draft check, Step 1a's thread reads and Step
3's replies-owed list all run on this read and may not substitute a narrower search of their own.

**The next step is proposed for every touched record, one diff each.** In 0.11.0 the brief wrote
`next_step` automatically where a thread stated one plainly and otherwise left it alone, and a
record that had already been pushed to the CRM was treated as handled. So the deals with real
traffic — an outbound sent, a reply received — came through with yesterday's next step or none,
and the queue never mentioned them. Now every outbound the user sent and every customer reply
since the last brief produces a proposed `next_step` diff in the approval queue: current against
proposed, with the thread line behind it; stated where the thread states one, inferred and marked
so where it does not; one diff per record however many threads. Nothing exempts a record with
traffic — not an earlier CRM push, not a Tier 1 write, not a proposal approved yesterday, and not
the system's own view that the current value still looks right (that case prints as a one-line
"unchanged" so the record is visibly read). `next_step` leaves the auto tier for good.

**Renewal opportunities are out of the 14- and 30-day rules.** *Deal gone quiet* and *Follow-up
guarantee* now skip any opportunity whose `type` is the org's renewal marker (the profile's
`renewals.renewal_identification.type_value`, corroborated by its `also_check` fields; `Renewal`
or `Existing Business` in the generic enum) or whose id is a `renewal_opp_id` in the renewals
registry. A renewal's clock is the contract end date and the conversation lead time in
`renewals-tracking`, and a 14-day nudge to a customer eight months from renewal is the kind of
draft that teaches people to ignore the queue. Exempt renewals are counted and named in one
line, never silently dropped, and they no longer count toward `followup_backlog_at_enable` — a
folder that stamped that number under 0.12.0 will see it fall on the next run, and the brief says
why. *Renewal conversations due* is the one outreach rule that reaches a renewal.

**A staged draft is not unsent until sent mail says so.** A follow-up drafted by the brief and
then sent by the user from their mail client stayed at *Awaiting Approval*, was re-offered the
next morning, and its deal was still counted as untouched. Before the brief calls any staged draft
unsent — re-offers it, re-drafts for the same deal, or lets the follow-up clock run on it — it
searches the user's sent mail by the draft's recipient address from the task's created date and
reads the thread. A match closes the task with the recipient, subject and sent time as evidence,
counts as an outbound touch, and is reported under *Did automatically*. A search that could not
run leaves the item offered but marked *unverified*, never asserted unsent.

## 2026-09-04

Plugin `0.12.0`. `activity_sync.py` changed, so **`requires_template` moves to 2026-09-04**; run
`upgrade.py --apply`. Two defects from the first live morning with the follow-up rules, both of
the silent kind.

**The activity cache now lives in the folder.** It was kept in the machine's temp directory — a
shared-drive precaution — and in a sandbox whose temp directory is created per session and
discarded after it, every scheduled brief started from an empty cache, read every deal and lead
as never touched, and drafted nothing. It is now `.sales-system/cache/`, which persists; a cache
left in temp by an older version is migrated in on first use. Two users ingesting into one cache
is safe because ingest merges and dedups by event identity. `--status --json` reports
`needs_full_window`, the one bit the brief must act on.

**The follow-up floors ship enabled, and no follow-up rule may go silent.** *Follow-up guarantee*
and *Lead contact guarantee* were `enabled = no` with a four-step enable; that was the wrong
default, because a fresh folder's first week is exactly when the floor earns its keep and the
daily cap already makes it survivable. Both are on. Three rules now bind every no-activity rule:
a blank touch date on an empty or thin cache is not evidence — the brief forces a 90-day ingest
and `--lead-touch` before evaluating; a record with no recorded touch after that is **overdue by
definition** and enters the list marked *no recorded touch*, never held back as "unbaselined";
and matching more than a third of the book is a one-line warning on top of the list at the cap,
not a reason to withhold it. `followup_baseline:` / `followup_backlog_at_enable:` and their
`lead_` twins are stamped by the brief on first run if setup did not write them. Silence is the
one output a follow-up rule is not allowed to produce.

## 2026-09-03

Skills only — no script or schema changed. The version moves so this entry reaches anyone who
upgrades; `requires_template` stays at **2026-09-02**. Plugin `0.11.0`.

**The daily brief catches the records up with yesterday's email.** Step 1a reads every thread
since the last brief (capped at seven days, so a skipped day is not lost) on the user's open deals
and leads, and updates the record the way a rep would at the end of the day and usually does not.
Two tiers. Tier 1 is applied and reported: a dated append to the notes file, `next_step` /
`next_step_date` where the thread states one, a lead moved to the org's engaged status on a reply,
commitments and competitor mentions routed where they already go — all folder writes at
`pending-push`, listed under *Did automatically*, with the CRM push offered as one queue item and
never automatic. Tier 2 waits: a close date, an amount, a stage, or a Negative sentiment reading
(quote required, as with meetings) implied by a thread becomes an *edit before applying* item in
the approval queue showing current against proposed and the line that implied it; the user
approves, edits, or declines by number, and a declined proposal is noted so the same thread does
not raise it again. Governed by a new starter rule, *Update records from email* — the one rule
that ships `auto`, because its `auto` reaches only the folder. Tier 2 cannot be configured down.

## 2026-09-02

Plugin `0.10.0`. `activity_sync.py` gained lead attribution and `--lead-touch`, and the lead and
opportunity schemas changed, so **`requires_template` moves to 2026-09-02**: every folder is
behind until `upgrade.py --apply` runs. After upgrading, ingest a full history window once — the
existing cache holds no lead events, and until it does every lead reads as never touched.

**No-activity rules stop reading `last_activity_date`.** Every "deal gone quiet" test used to reach
for that column because the CRM owns it and it looks authoritative. It is not usable for the job:
it carries import and seeding stamps that are not events, it is blank on untouched rows, and it
stops moving the moment the CRM stops logging — which, in an org whose activity table is
auto-captured email noise that every query filters out, is most of the time. On one live book the
rule reported 71 of 75 open deals inactive on a day four of them had email threads running. The
failure is silent: the rule does not error, it fires on everything, and a rule that fires on
everything is one nobody can act on. Three changes, all in `opportunity-tracking` and `daily-brief`:

- The trigger is now **the last outbound touch from us** — the most recent of
  `opportunity-contacts.last_outbound_date`, an `email_out` or `meeting` event in the activity
  cache, and the CRM activity table only where the profile says it is populated.
- **A sanity check on the rule itself.** Matching more than about a third of the open book in one
  run is reported as "this signal looks broken", with the likely cause, instead of a list. A
  `daily_cap` truncated that list before; it never said why the list was long.
- **Partner-worked deals are checked before being called quiet** where `11-Partners/` exists. A
  deal moving through a distributor shows no direct customer touch, and this was the most common
  false positive in a channel-heavy book.

**The follow-up guarantee**, a second rule rather than a tighter first one. *Deal gone quiet* is
discretionary — ranked, capped, take the top N. *Follow-up guarantee* is a floor: no open deal the
user owns goes longer than the window (30 days is the suggested default) without an outbound touch,
and a breach is a system failure to report, not a judgement call. The brief drafts and stages every
follow-up the floor raises rather than naming it. It ships **disabled**, because on day one a fresh
folder has never touched anything and the rule would try to write to the whole book:
`configure-project` turns it on in four steps — ask the window and cap, stamp `followup_baseline:`
in `config.md` so untouched deals surface once as a data-quality finding rather than as breaches,
count the existing backlog and say it aloud (recorded as `followup_backlog_at_enable:` so the brief
reports "12 of 46 cleared"), then enable. The backlog is burned down at the cap, oldest and largest
first, recomputed every run and never stored. The §3b fences are restated in the rule: volume does
not relax them.

**`configure-project` now ships a starter-rules table** instead of asking each setup to improvise
one. Skills find rules by `rule_name`, never by id, since ids are whatever the guard assigned in
that folder — CONVENTIONS §3b says so.

**`on_hold = yes` is the pressure valve**, and it now exempts a deal from both rules explicitly. A
live award, a customer on leave, a pilot in flight are supposed to be silent; without the exemption
they breach every day and the whole mechanism gets ignored. `on_hold_reason` gains its own enum in
the generic schema — procurement in progress, fiscal year boundary, customer unavailable, POC or
pilot running, awaiting partner, legal or security review, other — because a folder without a CRM
picklist for it had free text, and once a rule branches on the flag the reason is data. The CRM
profile still overrides it; setup now checks whether an org's on-hold picklist is a clone of its
loss reasons and says so, rather than silently substituting values the CRM would reject on push.

**Leads get the same clock.** Nothing in the folder could say when *we* last wrote to a lead —
`last_activity_date` and `days_since_active` are CRM-calculated and carry the same defect as on
deals, and the activity cache was deal-only. Now `activity_sync.py` attributes an event that
matches no deal to a lead by the person's email address, into a sibling cache
(`activity-leads.json` — separate because `engagement.py` scores every key of the deal cache), and
`--lead-touch` writes `last_outbound_date` / `last_inbound_date` onto the lead registry. Two rules
read them, mirroring the deal pair: *Lead going cold* (14 days, the target, discretionary) and
*Lead contact guarantee* (30 days, a floor, shipped disabled, enabled by the same four steps with
`lead_followup_baseline:` / `lead_followup_backlog_at_enable:`). They share **one budget of 10
lead drafts a day, floor first**, on top of the deal drafts. The clock stops when a lead converts
or is disqualified — and *Disqualify on opt-out or refusal* now raises the disqualification itself
at `review`, quoting the opt-out flag or the reply, because "not now" and "not interested" are one
word apart. It pauses while a lead is in an active sequence, passed to a partner, or has a
`hold_until` in the future — the lead's valve, new on the schema with a `hold_reason` enum, which
the brief may propose from a reply but writes only when confirmed. First contact stays first
contact: drafted, handed over, never in the ready-to-run queue, whatever the backlog.

## 2026-08-26

Skills only — no script or schema changed. The version moves so this entry reaches anyone who
upgrades; `requires_template` stays at **2026-08-25**, so no existing folder is behind and nothing
has to be upgraded to keep working. Plugin `0.9.0`.

**The daily brief now clears work rather than describing it.** Four changes to `daily-brief`, all
pulling the same way: it should leave someone with fewer things to do than it found them with.

- **Tasks are listed, not counted.** "You have seven tasks due" meant opening a spreadsheet to find
  out what it referred to, which is the thing the brief exists to save. Every task due today or
  overdue now gets its own line — id, title, account, age, priority, `why` — overdue first and
  oldest first. Snoozed rows stay out, blocked rows get their own line carrying `blocked_reason`,
  and a task three weeks past its date is named as a decision nobody made rather than rolled
  forward again. Long lists are ranked with their length stated, never silently truncated.
- **A completion queue, gated on approval.** Where the system can actually finish a task — send a
  draft already sitting at `Awaiting Approval`, set a CRM field whose value is already known, log
  an activity — it now offers to, in one numbered block naming exactly what would happen and to
  whom. The user replies with numbers or `all`. **Silence is not approval**, and a scheduled or
  unattended run builds the queue and executes none of it.

  The §3b fences are checked per item against the record rather than inferred from how the task was
  raised: no first contact, nothing commercial, nobody whose `contactable` is no or who is mid
  sequence, nothing a rule marks `manual` or that would breach its `daily_cap`, and nothing on a
  colleague's record under `team` scope without being asked. Excluded items still appear in the
  task list with the reason, so the difference is visible, and `all` cannot reach them — which is
  what makes `all` safe to type. **A missing `task-rules.csv` is not permission**: with no rules the
  queue holds only drafts already awaiting approval.
- **Ambiguous completion evidence has somewhere to go.** Step 1 closed a task on strong evidence and
  left everything else silently open, so a sent email to the right domain but the wrong person
  closed nothing and told nobody. Suggestive-but-inconclusive evidence now surfaces in the same
  queue as a *looks done, confirm?* item with the evidence and its date named.
- **An overnight sweep, deliberately small.** Newsletters that landed since the last brief, read
  against `03-Market/watchlist`, plus a bounded set of searches: accounts with a meeting today, the
  largest deals closing this quarter, renewals inside the conversation window, and watch rows set to
  `cadence = Daily`. An item survives only if it names something tracked, or matches an enabled
  watch row with a `deal` or `both` lens and a concrete `so_what`. Everything kept is logged as a
  signal through `market-tracking` — dated on the **event** rather than the issue, and deduplicated
  against what is already there, since the same event arrives from three sources across four days.
  This step consumes that module rather than keeping a second copy of it.

  Five lines is the aim, eight the ceiling, and printing nothing on a quiet morning is a result
  rather than a failure. Eight items a day for a week means the bar is too low, and the brief now
  says so and offers to tighten the watchlist instead of carrying on.

  **This is a deliberate exception to market content belonging in the weekly**, and it is fenced on
  purpose: account-linked and actionable today. Aggregate trends and competitor positioning stay in
  `weekly-brief`. A market section that outgrows the meeting prep has turned the daily into the
  weekly printed seven times a week, and it will be skipped along with everything under it.

## 2026-08-25

**The forecast dashboard is read by the whole sales team, not by the person who runs this folder —
and it was written as though it weren't.** This release makes that the default: no record IDs, no
sync plumbing, no invented next steps, and money printed in full.

- **Money prints in full, everywhere.** `money()` no longer abbreviates: `$3,000,000` and
  `$240,570`, never `$3M` or `$240.6K`. These numbers get read aloud on a call and compared against
  figures people already hold, and `$1.2M` against `$1,165,674` is one number that reads as two.
- **Headline and stat cards were never formatted at all.** `card()` rendered its value raw, so a
  payload passing `5627000` printed `5627000` while the goal bars and renewal tracker beside it —
  which do call `money()` — printed theirs correctly. Every dashboard built before today had some
  figures formatted and some not. `card()` now formats numeric values as currency; **counts and
  percentages must be passed as strings** (`"228"`, `"33%"`), which is the same contract they
  already had in practice. If your skill or wrapper pre-formats card values or patches `money()`,
  delete that — it is now double work.
- **The deal table no longer prints opportunity IDs.** The account name identifies the deal. An
  `OPP-` number means nothing to a rep who does not work in this folder and makes the page read as
  tool output. Payloads may still carry `id`; it is simply not rendered.
- **"Next step" is now the team's own text, verbatim**, and `(none recorded)` where the field is
  empty. The forecast no longer writes next steps nobody wrote — a large deal with no next step
  recorded is itself the finding, and inventing one hid it. **"Where it stands" is countable facts
  only**: stage, days in stage, close-date pushes, days since last activity, dated events. The
  ranking still calls a cold deal Cooling; the prose no longer grades anyone's work.
- **Sync drift stays off the page.** Drift, `sync_status`, pending pushes and data-quality findings
  are reported to you in chat and recorded in the snapshot `notes` — not printed on an artifact the
  team reads. Removing something from the dashboard does not lose it: `notes` is what the next run
  reads from. Same rule for every artifact other people read — see CONVENTIONS §8, *Artifacts other
  people read*.
- **Renewals with no prior-term win are excluded from the renewal track entirely** — denominator as
  well as loss column. `08-Renewals` is built from contract end dates on opportunities, which
  happily produces a full-value renewal for a deal that never closed. A contract that never existed
  was never due, so counting one as lost overstates churn *and* drags coverage against a target
  that was never real. Exclusions go in `notes`, and the prior period is restated on the same basis
  before any movement is shown. `renewals-tracking` now applies the same test before creating a row.
- **Engagement scoring reads the customer's fiscal year, not ours.** "Waiting for the new FY" in a
  federal account approaching 30 September is a timing fact, not disengagement — and a scorer that
  counts contact in a trailing window cannot see a calendar. Where the record shows a completed
  evaluation plus a known procurement date, the date beats the activity window. This changes
  rankings: deals parked as Cooling on a fiscal-year note may now read Heating, which is what they
  were.

**Two defects that affected every skill, not just the forecast:**

- **A crashed write no longer locks a registry permanently.** `acquire_lock()` cleared a stale lock
  by deleting it, and some mounts — the Cowork device bridge among them — permit writing a file but
  not unlinking it, so the 10-minute staleness window never helped and the only way through was
  copying the registry out and back. The lease is now taken over by overwriting the lock in place
  where the delete is refused, and a clean release marks the file released rather than leaving a
  fresh-looking lock behind. A live lock still blocks, exactly as before.
- **`--partial` on `crm_sync.py` and `csvguard.py --verify-sync`.** `--refresh` only ever touched
  the records handed to it, but verifying a subset reported every row you left out as `MISSING —
  not in the CRM snapshot`, which buried the real findings and made accepting a handful of drifted
  records unsafe to do unattended. `--partial` says the snapshot is a subset: absent rows are
  counted as untouched, not missing. The `UNKNOWN` message now also names its own cure — an empty
  `crm_last_modified` baseline, which one full refresh stamps.

## 2026-08-19

**The content half of demand gen used to work out what your company could credibly talk about on
its own, from your website and your document titles. It doesn't any more — it asks you, once, at
setup.**

- **New file in your folder: `02-Context/Messaging/standing-profile.md`.** What your organisation
  can credibly speak about publicly, the evidence behind each claim and where that evidence lives,
  and — required, not optional — what's adjacent to you that you should stay out of. Written from
  your answers. `configure-project` has a new phase (Track 5a) that captures it, and that phase
  runs only when Demand Gen is enabled.
- **`demand-gen` now stops the content half if that file is missing**, and offers to capture it
  there and then. It will not infer standing in order to carry on. **Campaign measurement is
  untouched** — part one has no standing dependency and a folder that never runs content behaves
  exactly as before. If you have been running content sweeps without a standing profile, the
  assessment behind them was an inference nobody confirmed, and the angles it *declined* are the
  part worth re-reading.
- **Why this is a hard stop rather than a warning.** Surface signals under-represent what an
  organisation knows: research gets titled for its subject rather than its platform, and capability
  is not always marketed. In one real setup the inference concluded a company had no standing on a
  platform carrying roughly half its research, because the titles didn't name it — and wrote that
  conclusion into three files. A wrong exclusion suppresses a whole category of content permanently
  and silently, because nobody audits the pieces that were never suggested.
- **New column: `lens` on `03-Market/watchlist`** — `deal`, `content` or `both`. Deal signals and
  content topics are different questions with different tests, and they shared one registry with
  nothing but the `why` prose to tell them apart. **Your existing rows become `deal`, which is what
  they already meant** — every watchlist built before this column was deal-oriented, so there is
  nothing to fix by hand. Content rows also carry `evidence_ref`, naming the standing-profile claim
  behind them.
- **New column: `standing_ref` on `05-Demand-Gen/content-opportunities`** — which named claim a
  piece rests on. The guard requires it before a row can reach `Approved`, `Drafted`, `In Review`
  or `Published`, and deliberately does **not** require it on `New`, `Declined` or `Expired`: an
  untested idea has no answer yet and a passed-over one never will. A drafted piece with an empty
  `standing_ref` is the exact failure this release exists to prevent.
- **New file: `05-Demand-Gen/Content/README.md`**, carrying two rules that previously lived only in
  skill prose and were therefore re-derived every session: never comment publicly on a competitor's
  funding, win or bad news, and perishability is a deadline rather than a label.
- **Two new schema keys, usable in your own columns, documented in CONVENTIONS §3.**
  `"default": "x"` fills a blank cell and reports the fill — which is what lets a new *required*
  column arrive in an existing registry without turning every row into a `NEEDS YOU`.
  `"required_when": {"column": "status", "in": [...]}` makes a column required only at some point in
  a record's life. Both are checked on every `--check-all`. Declare a `default` only where a blank
  genuinely already meant that value; never on an amount, a date, or anything a person should decide.
- **`setup_status` scores three new steps when Demand Gen is on**, so a folder with no standing
  profile no longer reports 100%. It also now expects `content-opportunities` to exist alongside
  `campaigns` — the content half had nowhere to write and setup was calling that finished.
- **The weekly brief skips its content assessment rather than guessing** when no standing profile
  exists, and says so in one line. `market-tracking` sets `lens` on rows it adds, and won't invent
  content-lens rows against a profile that isn't there.

**Also in this release: meetings stop evaporating.** A new fifteenth skill, `meeting-notes`,
processes call transcripts and meeting notes into the record the rest of the system runs on.

- **New module: Meeting Notes, at `13-Meetings/`.** Three ways in — paste a transcript or your
  rough notes in conversation, drop exports (Otter, Teams, Gong, `.vtt`) into `13-Meetings/Inbox/`,
  or pull from a connected transcript source such as Zoom. The verbatim original is kept in `Raw/`,
  the processed note in `Notes/`, and both stay searchable — "what did they say about SSO" is now a
  question the folder can answer, with the quote, the speaker, and the date.
- **Two new registries.** `meetings` — one row per processed meeting: summary, outcome, key quote,
  attendees, risks, positives, next step. `commitments` — who promised what by when, **in both
  directions**. Yours become tasks and are verified like any task; an unmet customer commitment is
  one of the earliest stall signals a deal gives off, and the weekly brief now sweeps for exactly
  that.
- **Extraction routes to the module that owns it**: action items become tasks at your configured
  automation level; competitor mentions land on the battlecard as field intelligence; renewal-risk
  and expansion phrases are offered to the renewal row; the agreed next step is offered to the
  opportunity — and to the CRM under the usual rule: never automatic, field-by-field diff, explicit
  yes.
- **Attendance is now the strongest meeting evidence there is.** `meeting_evidence` on the contacts
  registry gains a `transcript` rung, above `opportunity-linked`. The contacts build folds the
  meetings registry in on every run, so transcript evidence survives rebuilds instead of being
  silently reverted — and `contacts_sync.py --fold` pushes it immediately, touching meeting columns
  only. Attendee rows discovered from a transcript arrive with email columns honestly blank rather
  than confidently wrong.
- **Sentiment, scored the way this system scores anything: with the receipts.** Each meeting
  carries `sentiment` (Positive / Mixed / Neutral / Negative / Unclear) beside `outcome`, and the
  guard requires `sentiment_evidence` — a quote or close paraphrase — for any non-neutral reading.
  The two columns answer different questions, and their divergence is the signal: Positive/Neutral
  is the pleasant-meetings-no-deal pattern, Negative/Advanced is a hard conversation that did its
  job. Sentiment deliberately does NOT feed engagement scoring, which stays behavioral — a cheerful
  transcript cannot inflate a number deals get ranked by.
- **Engagement finally counts the meetings the calendar never saw.** An off-calendar call whose
  only trace is the transcript is ingested into the activity cache; a scheduled meeting is marked
  `already-on-calendar` and NOT re-ingested, because meetings are the highest-weighted event in the
  score and double-counting them is the most expensive dedup mistake available.
- **The briefs read it.** Daily-brief meeting prep now leads with what happened last time and any
  unmet commitment of yours — walking in unaware of your own promise is the avoidable version of a
  bad meeting. Content tailoring reads recent meeting notes so an asset answers the question they
  asked in the room.
- **Upgrading is one `update-system` run**: two schemas arrive, `meeting_evidence` gains its rung,
  and nothing else in your folder is touched. The module stays off until you enable it, and every
  skill treats its absence as "not enabled", never as an error.

## 2026-08-18

**Money can be added up now. Before this release, on a mixed-currency book, it could not.**

- **New: a `currency` and a `converted_*` column on every registry that holds money** —
  opportunities, renewals, quotes and goals. The amount column stays in the record's own currency,
  which is the right number to quote at a customer and the wrong one to add up. `converted_amount`
  (and `converted_current_value`, `converted_proposed_value`, `converted_total`,
  `converted_target`) hold the same money in the folder's base currency, which is what every
  total, weighted forecast, coverage ratio and attainment figure is now built from. **If you have
  been reading forecasts from a folder with more than one currency in it, those totals were adding
  incompatible units.** Re-run them.
- **New file in your folder: `00-Config/fx-rates`.** Dated rates, one row per currency per rate
  change, seeded from your CRM's own currency table so your totals reconcile against your CRM's
  reports instead of quietly disagreeing with them. `rate_to_base` is a multiplier — amount ×
  rate_to_base = base — which is the **reciprocal** of what Salesforce stores in
  `CurrencyType.ConversionRate`. `fx.py --pull` does the inversion; the source's own number is kept
  verbatim in `source_rate` so you can check it against the CRM screen.
- **New setting: `base_currency:` in `00-Config/config.md`, and it has no default.** Until it is
  set, nothing converts and `fx.py` refuses rather than guessing. Setting a base currency decides
  what every number in every forecast means, so it is not a decision the system makes for you.
- **New script: `fx.py`** — `--pull`, `--convert`, `--check`, `--backfill-currency`, `--refreeze`,
  `--rates`. Run `--convert` after any import, amount change or stage change; the opportunity,
  renewal, forecast and setup skills now do.
- **Closed records freeze, and this is the part whose meaning is easy to miss.** Once a deal is
  Closed Won or Closed Lost — or a renewal resolves, a quote is sent, a goal's period ends — its
  converted figure is computed once and never recomputed, so a settled quarter reports the same
  number next month as it did on the day. A record that is merely late does **not** freeze: a deal
  whose close date has passed while it is still open is live pipeline and reconverts at today's
  rate. The freeze is on state, not on the calendar. `fx.py --refreeze --registry X --id ID` is the
  one deliberate way back through it.
- **A conversion that cannot be done is blank, never zero**, and is reported rather than absorbed.
  A record with no currency, or a currency with no rate on file, is missing from every total —
  `fx.py --check` names them, and the forecast dashboard now prints a red line saying how many were
  dropped. A zero here would have silently shrunk the forecast, which is the failure this whole
  feature exists to prevent, not one it should introduce.
- **Blank currencies are not assumed to be your base currency.** `fx.py --backfill-currency` fills
  them explicitly and tells you how many rows it touched. Turning missing information into an
  assertion is a decision, and it needs a command of its own.
- **The forecast dashboard no longer hardcodes `$`.** It takes the symbol from `base_currency` and
  states, above the numbers, which currency they are in and what was converted to get there. A
  `$` in front of a European book's total was a wrong number wearing the right punctuation.
- **`fx.py --convert` refuses to be quietly useless.** If none of a schema's declared closed states
  exist in your org's picklist — your stages are "Won"/"Lost" rather than "Closed Won"/"Closed
  Lost" — it says so instead of never freezing anything, which would look exactly like working
  correctly until a closed quarter rewrote itself. Edit `fx.freeze.values` in the schema; schemas
  live in your folder for this reason.
- **CONVENTIONS §8a rewritten.** It used to say never sum across currencies and stop there, which
  left every total in the system unbuildable on a mixed book. It now describes the conversion, the
  freeze, and the obligation to say a total is converted.
- **Rates can come from a public source instead of the CRM.** `fx.py --fetch` pulls from ECB
  reference rates (via Frankfurter), keyless, falling back to exchangerate-api's open endpoint for
  currencies the ECB does not publish. `--date 2026-03-31` fetches a historical rate, which is what
  backfilling a settled quarter needs given closed records freeze. It is the only command in this
  system that touches the network.
- **`rate_source:` in config.md decides which source converts — default `crm`, and this is the
  important sentence.** Rates from every source live in the same table side by side; the default
  stays the CRM so your folder's totals keep reconciling against your CRM's own reports. Set it to
  `market` for a folder with no CRM, or one whose currency table nobody maintains.
- **`fx.py --check` now reports rate drift between the sources on file**, past
  `rate_drift_threshold:` (default 2%). **This is the reason to hold a second opinion at all**: a
  CRM currency table nobody has touched in a year keeps converting, silently and confidently,
  several percent out, and nothing else in the system can tell. Drift is reported and never
  applied — which source is authoritative is a decision in config.md.
- **Stale rates are flagged on every conversion**, not only when asked, past
  `rate_staleness_days:` (default 30). A stale table converts exactly as confidently as a fresh one.
- Two providers quoting the same currency are **parallel opinions, not a history**: `effective_to`
  and `status` are computed within a source, so a market rate never marks the CRM's rate
  superseded, and a market fetch never reads a CRM row as "the previous rate".
- **New setup steps**: `base-currency` (required) and `fx-rates` (optional) in the Foundation
  section of the checklist.

## 2026-08-17

**The scripts were never running. Everything else in this entry follows from that.**

- **Every skill now resolves the scripts through `.sales-system/find_scripts.py`** instead of
  interpolating `$CLAUDE_PLUGIN_ROOT`. That variable is set in Claude Code and **empty in Cowork's
  bash sandbox**, where the path collapsed to `/.sales-system/scripts/csvguard.py`, python exited 2
  on a line the skill was told to run first, and the skill carried on and produced a normal-looking
  brief. **In any folder used through Cowork, every scripted step in all fourteen skills has been a
  no-op.** Registry repair, CRM drift verification and activity ingest never ran. If you have been
  reading briefs or forecasts from such a folder, they were built on unrepaired registries that
  were never checked against your CRM. Re-run them.
- **New file in your folder: `.sales-system/find_scripts.py`.** The only executable that ships into
  the folder rather than the plugin, because the project folder is the one path a skill always
  knows. It resolves outward, caches the answer in `00-Config/paths.json`, honours
  `SALES_SYSTEM_SCRIPTS`, and **exits non-zero rather than returning an empty string** — the skills
  now stop instead of producing an artifact that looks like it did the work.
- **`upgrade.py --apply` had the same bug**, calling `csvguard.py` at the in-folder path that
  stopped existing when the scripts moved. So the migration step that adds new schema columns to
  existing registries has been silently doing nothing since 2026-08-13. **If you upgraded a folder
  between then and now, its registries may be missing columns the schemas declare.** Re-run
  `csvguard.py --check-all <project>` and the columns arrive.
- **New: `setup_status.py --doctor <project>`**, and a `scripts-runnable` step in the Foundation
  section of the setup checklist. It runs one script and looks at the exit code. The whole six-day
  failure above would have surfaced on day one from that.
- **Fixed: the `system-layer` setup step was checking for `.sales-system/CONVENTIONS.md`**, which
  moved into the plugin, so it read as incomplete in precisely the folders that were correct.

**`engagement_score` and `engagement_trend` were wrong, not just missing.**

- **`activity_sync.py` was discarding inbound email.** Dedup erased direction before building an
  event key, so an outbound message and a reply to it on the same day, with the same person, on the
  same deal collapsed into one event — and the survivor was whichever arrived first in the payload,
  in practice the outbound. Direction is now part of the key. Cross-source dedup is unchanged: two
  reports of the same message always agree on direction.
- **The cost was one-sided.** `email_in` is weighted 7.0 against `email_out` at 1.5, and inbound is
  what gates `Heating` and `Warm`. Collapsing the pair turned a 7.0 into a 1.5 and deleted the
  inbound term — so **a two-way conversation read as chasing**, hitting hardest on exactly the
  engaged deals the score exists to surface. One real ingest of 94 events destroyed 15 inbound
  events across 7 deals; a $175k Commit deal with replies in both weeks scored Steady with zero
  inbound.
- **Your existing activity cache is discarded automatically.** It cannot be repaired — the replies
  were never stored. The next ingest detects the old format, wipes it, and says so. **Give it a
  full 90-day history window, not an incremental one**, or scores will be based on that window
  alone. `engagement.py` warns if it reads a pre-fix cache.
- **New: `activity_sync.py --selftest`**, run by `--doctor`, covering both directions of the dedup
  rule so this cannot silently regress.

## 2026-08-14

**Deals now track who is on them, and which of those people actually reply.**

- **New registry** `07-Opportunities/opportunity-contacts.csv`, one row per person per deal.
  Created empty; every skill tolerates it being absent, so nothing breaks in a folder that hasn't
  built it yet. Build it with `contacts_sync.py --plan` then `--build`.
- **`contacts_engaged` now means "has replied", and is populated.** It was declared and never
  written by anything, which is why `single-threaded` — a flag the opportunity skill advertises —
  had never fired in any folder. It read a blank column and evaluated to nothing, so deals with one
  contact carrying them were reported healthy. If you have ever relied on the absence of that flag,
  it was never evidence of anything.
- **New column `contacts_attached`** — everyone on the deal, from contact roles and activity
  together. The gap between attached and engaged is the interesting number; attachment alone is not
  a risk signal.
- **Four new relationship risk flags** in `risk_flags`: `single-threaded`, `no-reply-ever`,
  `ghost-roles`, `auto-reply-only`. They stay out of `close_plan_gaps`, which is hygiene.
- **New `activity` block in `crm-profile/field-map.json`**, naming the objects behind contact
  roles, email and meetings. `configure-project` introspects and confirms it. Nothing in the
  template names a CRM object.
- **`replied` and `meeting_held` are nullable on purpose.** Blank means the org's logging cannot
  establish direction — which is common — and everything downstream says so rather than reporting
  a false negative.
- **csvguard now coerces placeholder text to empty** in typed columns. `(set)`, `N/A`, `TBD` and a
  bare dash in a number or date column used to fail validation on every subsequent write, including
  writes that never touched the offending row. They now normalise to empty, reported as a repair.

## Earlier

Releases before 2026-08-14 predate this file. `manifests/` holds the published file hashes for each
of them, which is what still lets an upgrade tell an edited file from an untouched one.
