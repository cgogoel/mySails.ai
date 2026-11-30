---
name: "forecast-update"
description: "Produce a forecast update as an HTML dashboard on any cadence — weekly, monthly, quarterly, or annual. Builds only the tracks the user runs: new business always, renewals and partners when those modules are enabled, kept as separate lines under each company and personal goal. Shows progress since the last forecast of the same cadence, renewal coverage toward 100%, new-business deals ranked by engagement from Heating to Cooling, and optionally a numbers-only reference layout with in-quarter deal tables split by a CRM segment such as region or division. Use whenever the user asks for a forecast, forecast update, forecast call prep, commit and upside, gap to quota, coverage, how they are pacing against their number, which deals are heating up or going quiet, or wants the forecast page changed — numbers only, no by-rep section, deal tables by region or division."
---

# Forecast Update

A forecast answers one question: **are we going to make the number, and what would change the
answer.** Everything else serves that.

It differs from the briefs in cadence and altitude. The daily brief is today's actions; the weekly
is trends and signals. This is the periodic reckoning against goals, produced as an HTML dashboard
because it gets read on a forecast call and referred back to afterwards.

## Who reads this

**The forecast goes to the sales team.** None of them work in this folder, and most have never
seen it. That one fact settles most of what follows: what reaches the page, what language it
uses, and what stays behind.

Nothing project-internal appears on the rendered dashboard:

| Keep out | Use instead |
|---|---|
| `OPP-`, `REN-`, `FCST-` record IDs | The account name |
| Registry, folder, schema, `csvguard`, `crm_sync`, snapshot file names | Nothing — the reader does not need the plumbing |
| CRM sync drift, `sync_status`, `last_synced`, pending pushes | Nothing. Fix the data, or record it in the snapshot row |
| Data-quality findings about how the folder is maintained | The snapshot `notes` column |
| "since the last forecast this system produced" | "since Monday 17 August" |

**Keeping something off the dashboard is not losing it.** The snapshot row is the internal record:
it is where the next run reads from, and nobody outside sees it. Anything the next forecast needs
to know — an exclusion and why, a check that could not run, a figure nobody could total — goes in
`notes`. Anything *you* need to know goes to you in chat, where the rest of the team is not
standing.

Say dates as dates. "Since Monday 17 August" is a sentence anyone can check; "since the last
forecast" means something only to whoever ran it.

## Before anything else

1. Find the project root — the connected folder containing `.sales-system/`. Then resolve the
   scripts, and **stop if that fails**:

   ```bash
   S=$(python3 "<project>/.sales-system/find_scripts.py") || exit 1
   ```

   Every command below runs as `python3 "$S/<script>.py"`. Do not interpolate
   `$CLAUDE_PLUGIN_ROOT` directly: it is empty in some sandboxes, and an empty variable does not
   fail loudly — the path collapses to `/`, python exits 2, and the skill carries on to produce
   normal-looking output that never ran the registry repair or the drift check it claims to have
   run. **A non-zero exit here is a full stop**: say so in plain terms and produce nothing. A
   brief or forecast built without registry repair and drift verification is a different artifact
   and must not be presented as the same one. A folder with no `find_scripts.py` predates this
   release — run `update-system`.
2. Read `$S/../CONVENTIONS.md`.
3. Read `00-Config/config.md` for `scope`, fiscal calendar, forecast cadence, and the page keys:

   | Key | Values | Default |
   |---|---|---|
   | `forecast_layout` | `full` · `numbers_only` | `full` |
   | `forecast_by_rep` | `cards` · `notes_only` | `cards` |
   | `segment_split` | `unasked` · `none` · `crm` · `owner` | `unasked` |
   | `forecast_segment_tables` | `true` · `false` | `false` |
   | `forecast_segment_window` | `quarter` · `month` · `period` | `quarter` |
   | `forecast_exclude_stages` | `none`, or stages kept out of every figure | `none` |

   **If `segment_split` is `unasked` (or missing), ask before building.** How the team splits its
   pipeline has never been recorded, and it decides whether this forecast should carry a deal
   table per region or division. Ask once, as a card:

   > How does the team split its pipeline: by region, division or sector? Tagged in the CRM
   > (name any field you can see, e.g. `Account.Division__c`) · By the territory each owner
   > covers · We don't split it

   Then ask whether the forecast should show a table for each. Record `segment_split:` and
   `forecast_segment_tables:` in `config.md`, and do the follow-up from `configure-project`
   Track 4, step e (map the CRM field, or fill `territory` on the team roster). **Never infer the
   split** from account names, countries or owners. In an unattended run nobody can answer: build
   without segment tables, put the question at the top of what you tell the user, and add it to
   the snapshot `notes`. `forecast_payload.py` prints `ASK:` and exits 1 until it is answered.

   With `segment_split: owner` the tables group deals by the owner's `territory` in
   `00-Config/team`. Deals whose owner has no territory are listed under Untagged, never dropped.

   A missing key means its default; `python3 "$S/forecast_payload.py" --check-config <project>`
   says which are missing and refuses a value it does not know. **These keys decide the page, not
   prose.** A folder whose config says in a paragraph that the page is numbers only, but whose
   `forecast_layout:` reads `full`, gets the full page — tell the user, and offer to set the key.
4. **Read `00-Config/enabled-modules.md`.** This decides which tracks the forecast has — see below.
5. Read `.sales-system/crm-profile/field-map.json` — `amount_field` and any caveat on it, the
   forecast-category mapping, activity query bounds.
6. Repair the registries:

```bash
python3 "$S/csvguard.py" --check-all <project>
```

6a. **Bring the currency conversion up to date, before any total.** Every figure in this
   forecast is a sum, and a sum is only meaningful in one currency (CONVENTIONS §8a).

```bash
python3 "$S/fx.py" --convert <project>
```

   Open records reconvert at the current rate; closed ones keep the rate they were frozen at, so
   a settled quarter reads the same number every time. A non-zero exit means some records could
   not be converted — **they are missing from every total on the dashboard**, so carry the count
   into the payload as `unconverted_records` and name them in the narrative rather than
   presenting a total that quietly excludes them. If the rate table is stale or empty, pull it:
   query the CRM's currency table through the connector and hand it over as
   `{"base":"USD","convention":"units-of-currency-per-base","rates":{"EUR":0.91}}` to
   `fx.py --pull`. In Salesforce that is
   `SELECT IsoCode, ConversionRate, IsCorporate FROM CurrencyType WHERE IsActive = true` — and
   `ConversionRate` there is the **reciprocal** of the multiplier, which `--pull` inverts for you.
   Do not invert it yourself as well. A folder with no CRM uses `fx.py --fetch` instead, which
   takes rates from a public source.

   `--convert` also warns when the rate table is past its staleness window. **Do not build a
   forecast on a stale rate table without saying so in the narrative** — the totals will look
   exactly as authoritative as they would on fresh rates. If `fx.py --check` reports drift between
   the CRM's rates and the market, that belongs in the forecast too: pipeline that appears to have
   grown because the CRM's euro rate is a year out has not grown.

7. **Verify the pipeline still matches the CRM.** This comes before any arithmetic, because
   the failure it catches is invisible afterwards — a clean registry that quietly disagrees
   with the system of record produces a confident, wrong forecast.

```bash
python3 "$S/csvguard.py" --sync-query <project> --registry opportunities
# run that query through the CRM connector, write the result to snapshot.json
python3 "$S/csvguard.py" --verify-sync <project> \
    --registry opportunities --crm-json snapshot.json
```

Repeat for `renewals` where that module is on. **Report what it finds to the user, not on the
dashboard.** Sync state is plumbing: a rep reading the forecast can neither act on it nor judge
it, and it makes the page read as tool output.

- **DRIFT** — someone changed the CRM. Material drift changes the numbers, so it gets resolved
  before the page is built rather than annotated onto it; a by-rep split computed over stale
  owners is wrong in exactly the way nobody checks.
- **AHEAD** — changed here, never pushed. The CRM is currently wrong and the forecast call
  will be run from the CRM.
- **CONFLICT** — show both values and ask.

Resolve it with the user, then rebuild. `crm_sync.py --refresh` accepts the CRM's version, and
**only the records you hand it are touched** — rows absent from the payload are left exactly as
they are, so accepting eleven drifted records is a safe, narrow operation. Pass `--partial`
alongside `--dry-run` or `--verify` when the payload is a subset, or every row you left out is
reported as missing from the CRM and the one real finding drowns in it. Where `crm_last_modified`
is empty across the registry the direction of a change cannot be derived at all; one full refresh
stamps that baseline and it resolves itself from then on.

**In an unattended run, never refresh on your own judgement.** Accepting drift means accepting
someone else's edit over the team's. Build on the data as it stands, put the drift count and the
records affected in the snapshot `notes`, and tell the user what is waiting on a decision. If the
check could not run at all, say so to the user and record it in `notes` — and do not present the
numbers as verified. Silence reads as confirmation.

7a. **Bring the segment tags up to date** where `forecast_segment_tables: true`. The tag rides
   along in the same `--sync-query` pull without being compared; write it from that snapshot:

```bash
python3 "$S/crm_sync.py" --fill <project> --registry opportunities --json-file snapshot.json
```

   `--fill` writes the tag column only, on rows that already exist, and never clears a local tag
   with a blank — so it is safe unattended, where `--refresh` is not (CONVENTIONS §7).

Snapshots live in **`09-Briefs/Forecast/snapshots`** — `.csv` or `.xlsx` by the folder's storage
format — and dashboards in `09-Briefs/Forecast/`. That is the only name. A prompt that says
`forecast-snapshots.xlsx` predates it: `csvguard` points any command at the right file and
`--check-all` renames a lone old one, but fix the prompt when you see it.

---

## Step 1: Decide which tracks exist

**Build only the tracks the user actually runs.** Plenty of reps carry a new-business number and
nothing else; showing them an empty renewal section, or worse a renewal section built from nothing,
makes the forecast look broken and wastes the space.

| Track | Include when |
|---|---|
| **New business** | Always. This is the core. |
| **Renewals** | Renewals module enabled **and** `08-Renewals/` has contracts in the period |
| **Partners** | Partner module enabled **and** deals carry `partner_id` |
| **Expansion** | Only if the org treats it separately — ask once and record it |

If only new business applies, produce a **single-track forecast**: omit the track `label` and pass
one headline card group. The renderer drops the redundant headings, and the result reads as one
clean forecast rather than a two-column layout with a hole in it.

If renewals are enabled but there's nothing due in the period, say "no renewals this period" in one
line rather than rendering an empty tracker.

## Step 2: Never blend the tracks you do have

Where two or more tracks exist, keep them separate everywhere — headline numbers, goals, and the
deal table.

The work is not comparable. A renewal at 90% probability and a new deal at 90% require completely
different effort and carry different risk. Blending hides both directions at once: a strong renewal
quarter masks weak new business, and a weak renewal quarter reads as a pipeline problem when it's a
retention problem.

- **Headline numbers** — one labelled group per track. New business: commit, best case, closed, new
  pipeline. Renewals: secured, coverage, at risk, lost.
- **Goals** — each owner's goals split by the `track` field on `00-Config/goals`. A single blended
  revenue goal should be the exception; if one exists, still show the split beneath it.
- **Deal detail table** — **new business only**, always. Renewals live in their own tracker;
  partner deals appear in the new-business table with the partner named, not as a separate ranking.

Where two tracks move in opposite directions, **say so in the headline.** That's the single most
useful observation a split forecast produces and it's invisible in a blended one.

## Step 3: Confirm the goals

**A forecast against the wrong number is worse than no forecast.**

On first run, ask for both levels — company and personal or team — and **only for the tracks that
apply**. Don't ask a new-business-only rep about renewal retention; it signals the system isn't
paying attention.

Capture metric, track, period, target, dates into `00-Config/goals`. Set `last_confirmed` and
`confirm_cadence` (quarterly default), then check freshness on every run and ask once, briefly, if
stale — one card per goal with the current target as the first option, **Still <target>** /
**It changed**, *Other* carrying the new number (`CONVENTIONS.md` §3b).

When a target changes, don't overwrite: mark the old row `Superseded`, record `original_target`,
`revised_date`, `revision_reason`, and create the new one. A goal that moved mid-quarter is part of
the story.

With no goals at all, report absolute numbers and label them as such.

## Step 4: Work out the comparison period

Compare like with like — a weekly against the previous weekly. Read
`09-Briefs/Forecast/snapshots` filtered to the same `cadence`. If there's no prior snapshot of this
cadence, say it's the first rather than substituting another cadence.

### Cadence changes what counts as meaningful

| Cadence | Include | Leave out |
|---|---|---|
| **Weekly** | Meetings held, replies received, quotes sent, stage moves, per-deal engagement | Long-run trends |
| **Monthly** | The above aggregated, plus conversion and cohort movement | Individual email counts |
| **Quarterly** | Stage conversion, win rates, segment patterns, forecast accuracy vs commit | Meeting counts |
| **Annual** | Attainment, growth, retention, structural shifts in revenue mix | Anything operational |

A quarterly opening with "6 meetings held" has buried its own point. **Longer cadences report only
what's meaningful** — "steady, no structural change" is a legitimate quarterly forecast.

## Step 5: Build the picture

### New business

Use the profile's `amount_field`; if it carries an unconfirmed caveat, surface that once,
prominently. Commit, best case, weighted, closed in period, gap to goal, coverage. Honour the
forecast-category API mapping — filtering on a display label rather than the stored value silently
drops a category.

**Sum `converted_amount`, never `amount`.** `amount` is the deal in its own currency and is the
right number to quote back to the customer and the wrong number to add up. Every total, weighted
figure, gap and coverage ratio on this dashboard is built from the converted column. A deal whose
`converted_amount` is blank is not a zero — it is a deal nobody can total, and it belongs in the
narrative, not silently in the denominator. Goal attainment compares against `converted_target`
for the same reason.

**Never total from an ungrouped CRM aggregate.** In a multi-currency org `SUM(Amount)` converts
each record at the CRM's own static rates before adding — a £95,115 deal came back as 118,893.75 —
so adding that figure to folder-converted totals mixes two rate sets without a trace on the page.
Select the records and let `fx.py --convert` work, or `GROUP BY` currency and convert each native
subtotal at the folder's rates (CONVENTIONS §8a). The same goes for closed-won figures pulled for
goal attainment.

Put the currency picture in the payload so the dashboard can state it: `base_currency`,
`currency_mix` as `{"USD": 12, "EUR": 3}` counted across the records in scope, `rates_as_of` from
the newest `effective_from` in `00-Config/fx-rates`, and `unconverted_records`. A converted total
that does not say it is converted is as unreadable as one that never converted.

Run the engagement scorer:

```bash
python3 "$S/engagement.py" --score <project> --window 14 --apply
```

It weights **inbound above outbound**: outbound volume measures effort, replies and meetings measure
interest. A deal with five chasing emails and no reply will not read as heating up. Use
`--explain <OPP-id>` when a ranking looks wrong — showing the working is what makes the column
trusted.

#### Whose fiscal year is this?

Before scoring engagement or questioning a close date, work out which fiscal calendar the
**customer** runs on. Ours is in `00-Config/config.md`; theirs usually is not, and the two are
routinely different — a US federal book runs to 30 September while the company's own year runs to
31 December, and both are in play in every forecast.

This matters because the scorer counts contact in a trailing window and cannot see a calendar.
"Waiting for the new fiscal year", "funds not available until FY27", "standby until the new FY" in
an account whose year turns over shortly is a **timing fact, not disengagement** — especially where
the technical work is already done. A deal whose evaluation closed with no open questions and whose
procurement opens in about thirty days is heating up, however quiet the inbox has been.

So where the record shows a completed evaluation plus a known procurement date, **the date beats
the activity window.** Say which fiscal year you are reading and what it implies — "federal FY27
money releases 1 October, about 30 days out" — and set the close date to match rather than pushing
the deal out of the period. Where the calendar is unclear, ask; do not assume it is ours.

### Renewals — only if the module is on

Measured against **100%**. Every renewal not secured is leakage, not a deal you didn't win.

**First, drop the renewals that were never renewals.** A renewal line exists because something was
won before and is now due again. Where there is no prior-term win behind it — no `original_opp_id`
pointing at a closed-won deal, and no other evidence the customer ever bought — it is not a
renewal. `08-Renewals` produces these on its own, because it is built from contract end dates on
opportunities that may never have closed.

Exclude them from the renewal track **entirely — from the denominator as well as the loss column.**
A contract that never existed was never due, so counting one as lost is wrong twice: it overstates
losses and it drags coverage down against a target that was never real. Then:

- Record the exclusion and the reason in the snapshot `notes`, or a later run will helpfully
  reinstate it.
- **Restate the prior period on the same basis before showing movement.** Comparing a corrected
  period against an uncorrected one manufactures a swing that never happened, which is worse than
  the error it fixes.

From `08-Renewals/`: value due in the period, secured, at risk, and where the number sat at the last
forecast so movement shows — from `converted_current_value` and `converted_proposed_value`, on the
same rule as new business.

Called out by name: **at risk**, from the renewals module's own flags with value and reason; and
**resolved since the last forecast**, with what it did to the tracker. "US Army renewed five weeks
early — coverage moved from 20% to 50%" is the sentence someone repeats on the call.

An early renewal is good news and should read that way. A renewal lost deserves more attention than
a new deal lost of the same size, because it was already earned.

### Partners — only if the module is on

Partner-attributed pipeline as its own cut, with **sell-through and sell-with separated** and
sell-through discounted more heavily than direct. Say plainly that you're discounting it and why.

## Step 6: Assemble and render

**Build the payload with the generator, not by hand.** Every total, goal bar, the engagement table,
the renewal bar, per-owner figures, the segment tables and the snapshot row come out of the folder
the same way every week:

```bash
python3 "$S/forecast_payload.py" --build <project> --out payload.json \
    --artifact 09-Briefs/Forecast/YYYY-MM-DD-<cadence>-forecast.html
# full layout only: write judgement.json, then rebuild with --merge judgement.json
python3 "$S/forecast_dashboard.py" \
  --render payload.json --out 09-Briefs/Forecast/YYYY-MM-DD-<cadence>-forecast.html
```

`--build` prints a report for you — unconverted records, deals with no segment tag, owner
changes since the last forecast of this cadence, renewal lines excluded, the by-owner line — and
none of it reaches the page. **Read it before you render.** It exits 1 when something in it needs
a human.

What is left to you is judgement, and it goes in through `--merge judgement.json`:
`headline`, `alerts`, `period_narrative`, `track_narratives` (keyed by track),
`goal_notes` (keyed by goal label), `deal_summaries` (keyed by account or CRM id — richer, dated
"where it stands" than the record's own fields), `renewal_at_risk`, `renewal_closed_since`,
`renewal_note`. Numbers do not go in through `--merge`; the one exception is `overrides`, a dotted
path to a value you are correcting by hand, which the report lists so a typed figure never passes
as a computed one. If the generator's arithmetic is wrong, say so to the user rather than
overriding it quietly.

### The two layouts

`forecast_layout: full` prints everything above: alerts, narratives, the currency band, the
renewal at-risk and resolved lists.

`forecast_layout: numbers_only` makes the page a **reference sheet for the call** — header with a
one-line numeric headline, headline cards, goal bars with their figures ("Gap $2,376,465 · 37 days
left"), the renewal coverage bar, stat cards and the deal tables. Nothing else, even if the
payload carries it: the renderer skips alerts, every narrative, goal prose notes, the renewal note
and lists, and the currency band. On a live call people scan for a figure or a deal, and
paragraphs push the tables below the fold.

The commentary still gets written — which deals are not real, what moved and why. **In
numbers_only it goes to the user in chat and into the snapshot `notes`**, not into the payload.
Skip `--merge` for prose; it would never print.

Whichever layout, the footer states the currency and what was converted. Dropping the band never
drops the disclosure.

### By owner

In a `team` scope the generator computes open pipeline per owner every run and puts it in the
period's `by_rep` key. `forecast_by_rep: cards` prints it as a row of cards; `notes_only` keeps it
off the page. **Either way the by-owner line goes into the snapshot `notes`** — the next forecast
and any 1:1 prep read it from there. Owner still shows per deal in the tables.

On a team call a row of per-person totals turns a pipeline review into a leaderboard, and often a
misleading one: a CSM carrying one large renewal outranks an AE with a full book. That is the
user's call to make, which is why it is a key.

### Owner changes

The generator records each run's owner per deal in `.sales-system/cache/forecast-state-*.json`
and compares against the last run of the same cadence; the report lists every change. **Do not
rely on CRM field history for this.** Whether ownership changes are tracked at all is an org
setting, and a field-history query that returns nothing is indistinguishable from a week in which
nothing moved — on 23 November one did, while two owners had changed. Report owner changes to the
user and in `notes`; a by-owner comparison computed over stale owners is wrong in exactly the way
nobody checks.

`headline_cards` takes a dict keyed by track — pass one key for a single-track forecast. Each period
takes a `tracks` list; the renewal track carries `renewal_tracker`. Sections nest by horizon, and
shorter sections drop out at longer cadences.

**Card values: a number is money, a string is printed as written.** The renderer formats any
numeric `value` as full currency — `5627000` renders as `$5,627,000` — so counts and percentages
belong in the payload as strings: `"228"`, `"33%"`, `"12 deals"`. Do not pre-format currency
yourself and do not abbreviate anywhere: the dashboard prints full figures with separators
throughout, deliberately, because these numbers get read aloud and compared on a call and `$1.2M`
against `$1,165,674` is one number that reads as two. Deal entries may still carry `id`; it is not
rendered.

**Promote material quarter or annual movement to the alerts at the top**, naming which track moved.
Someone reading a weekly won't scroll to the annual section. In a numbers_only folder there are no
alerts on the page; the same movement leads what you tell the user in chat.

### The deal table — new business only

This is the **engagement ranking**, and it is new business only because a ranking has to compare
like with like. It is not a rule that renewals stay off the page — the segment tables below list
them.

Ranked Heating → Cooling, identified by account name, with two written columns. Both are tightly
constrained, because this table is where a forecast most easily turns into an agent telling a sales
team what it thinks of their deals.

**"Where it stands"** — **countable facts only.** Stage, days in stage, close-date pushes and by how
much, days since the last recorded activity, the close date, and concrete dated events ("technical
evaluation closed 12 August", "quote sent 19 August"). Two or three sentences, every one of which
someone could check against the record. No judgement about whether the deal is real, no advice, no
adjectives grading the work.

**"Next step"** — the team's own `next_step` text, **verbatim**. Where the field is empty, print
`(none recorded)`. Never write a next step no human wrote: a large deal with no next step recorded
is itself the finding, and inventing one hides it.

Keep the *ranking* honest — a cold deal still ranks Cooling and the trend column still says so.
Let the numbers carry it.

Filter renewals out. If a renewal needs deal-level attention it belongs in the at-risk list with a
reason, not in an engagement ranking built for a different motion.

### Segment tables — where `forecast_segment_tables: true`

One table per value of the split recorded in `segment_split:`: the CRM's segment tag
(`segment_field` in `crm-profile/field-map.json`) for `crm`, or the owner's `territory` on the team
roster for `owner`. Each table is
an **inventory** of the open deals closing in the window `forecast_segment_window:` names —
`quarter` (the current fiscal quarter, the usual one), `month`, or `period` (the fiscal year).
**Every type is in it**: new business, renewals, expansion. A regional or sector lead runs their part
of the call from their own list, and the renewals in their region are part of their quarter. An open
deal whose close date has already passed stays in, with the date in red — it is still owed.

Columns: account, type, owner, stage with forecast category beneath, close date, converted amount
with the original currency beneath where it differs, close-date pushes, the next step verbatim, and
a total row. No ranking, no trend, no "where it stands": it is a list, not a judgement. Rows run
most advanced stage first, then by amount. Labels come from `segment_labels`, order from
`segment_order`; deals with no tag are listed under **Untagged** rather than dropped, and named to
the user.

**Use the tag as recorded. Do not reclassify by geography or by name.** The split has to match the
CRM's own reports. If a UK ministry is tagged US Public Sector, it is listed under Public Sector;
point the odd tag out to the user in chat, and leave fixing it to whoever owns the account record.

## Step 7: Record the snapshot

```bash
python3 "$S/forecast_payload.py" --snapshot-row payload.json      # prints the row as JSON
python3 "$S/csvguard.py" --append <project>/09-Briefs/Forecast/snapshots.csv --json '<row>'
```

The row arrives with totals, renewal figures, counts, `artifact_path`, a headline and `notes`
already holding the by-owner line, owner changes, exclusions, unconverted and untagged records.
**Add your own commentary to `notes` before appending** — in a numbers_only folder that is where the
judgement that left the page lives — along with drift waiting on a decision and anything the next
run must not undo. Activity counts (meetings held, quotes sent, stage moves) are not computed by the
generator; fill them where you counted them.

Write the row to `09-Briefs/Forecast/snapshots` — position by track, activity counts, renewal figures
where applicable, headline, `artifact_path`. This lets the next forecast say what changed and makes
forecast accuracy reviewable: what was committed in week one against what closed.

Offer that backward look at quarter end. Most teams never check whether their commits were right.

## Scheduling

Match the business rhythm and land it **before** the meeting it feeds. Offer quarterly and annual
runs too — those are the ones people mean to do and don't.

---

## Judgement

**Don't launder the number.** The pull is toward the version that sounds better — counting a deal as
commit because the quarter needs it, quoting created pipeline as revenue, letting renewals carry a
weak new-business quarter. A forecast's only value is being believed, and it's believed because it
was right when the news was bad.

**Separate what you know from what you think.** Closed-won is a fact. Commit is a judgement. Best
case is an upper bound, not a plan.

**Be specific about what would change the answer.** "We're short" is a status. "$188,000 short on
new business; Acme at $120,000 is the largest open deal in the period" is a forecast someone can
act on. Name the arithmetic, not the remedy — which deal to push is the team's call, and they make
it on the call.

**Report, don't grade.** The numbers and the ranking already carry the judgement. Prose telling the
team a deal is not credible, or handing them instructions, is the agent forming opinions about
other people's work, and it is the quickest way for a forecast to stop being read. Where you have a
real concern, bring it to the user in chat — not onto a page the whole team is reading.

When a period is genuinely uneventful, a short forecast saying so is the correct output.

