---
name: "configure-project"
description: "Set up, reconfigure, or repair the sales management project folder, as a guided session you can pause and come back to. Walks module by module — creating each registry, importing the user's own decks, templates, price lists and customer data, pulling real records from the CRM and confirming the field mapping against them — and keeps a completion tracker at 00-Config/setup-checklist.csv with an HTML progress dashboard. Also confirms email/calendar/CRM connections, introspects the CRM to build a per-org profile, captures company and personal goals, sets CSV or styled Excel, decides brief content and forecast cadence, and sets task automation posture. Use whenever the user wants to set up, configure, initialize, continue, resume or reset their sales project, asks how far through setup they are or what's left to do, says the folder is empty, asks where something goes, wants to enable another module, wants to import their existing content or collateral, wants to change goals or brief content or forecast cadence, wants to switch registries between CSV and Excel, wants to refresh the CRM field mapping, or when another sales skill finds config.md missing or the profile stale."
---

# Configure Project

The front door. Every other skill reads what this creates, and when setup is half-finished
downstream skills degrade quietly rather than failing loudly — which is why a folder that
looks finished and isn't is worse than an empty one.

The person running this sells for a living. They should finish with a folder they can open in
Finder, browse without a guide, and edit without fear.

**Setup is a resumable checklist, not an interview.** It takes longer than one sitting: it
involves finding documents, deciding things, and waiting on connectors somebody else has to
authorise. Treat every session as a slice of it.

---

## Always start here

### 1. Bootstrap the support layer if it's missing

The **project root** is the connected folder. On a fresh install it's empty.

**Only the schemas go into the folder.** Scripts and `CONVENTIONS.md` run from the plugin, so
they update when the plugin does and there is never a stale copy sitting next to live data.
What the folder holds is the part the user is allowed to edit — their schemas — plus their CRM
profile and brand.

Resolving the plugin root is the one step that has no folder to resolve *from* yet, so it is
the one place the discovery is written out longhand. Every other skill, and every later step
here, uses `find_scripts.py` instead — which this step is what installs.

```bash
PLUGIN_ROOT=""
for c in "${SALES_SYSTEM_SCRIPTS%/scripts}" \
         "${CLAUDE_PLUGIN_ROOT:+$CLAUDE_PLUGIN_ROOT/.sales-system}" \
         "$(dirname "<project>")"/.remote-plugins/*/.sales-system \
         "$HOME"/.claude/plugins/*/.sales-system \
         "$HOME"/.claude/plugins/*/*/.sales-system; do
  [ -f "$c/find_scripts.py" ] && { PLUGIN_ROOT="$(dirname "$c")"; break; }
done
[ -n "$PLUGIN_ROOT" ] || { echo "STOP: cannot find the installed plugin. Set SALES_SYSTEM_SCRIPTS and retry."; exit 1; }

mkdir -p "<project>/.sales-system"/{schemas,crm-profile,backups,cache}
cp "$PLUGIN_ROOT/.sales-system/schemas/"*.json "<project>/.sales-system/schemas/"
cp "$PLUGIN_ROOT/.sales-system/VERSION.json" "$PLUGIN_ROOT/.sales-system/MANIFEST.json" \
   "$PLUGIN_ROOT/.sales-system/find_scripts.py" "<project>/.sales-system/"
```

**`find_scripts.py` is not optional.** It is how all thirteen other skills locate the scripts,
and a folder without it has every scripted step fail — silently, because `$CLAUDE_PLUGIN_ROOT`
is empty in Cowork and an empty variable produces a path that errors on a line nobody reads.
If the copy above didn't land, nothing downstream of this folder works and setup should stop.

If a copy fails with a permission error — some connected folders reject `cp` because it
preserves the source's read-only mode — stream the files instead:

```bash
for f in "$PLUGIN_ROOT/.sales-system/schemas/"*.json; do
  cat "$f" > "<project>/.sales-system/schemas/$(basename "$f")"
done
cat "$PLUGIN_ROOT/.sales-system/find_scripts.py" > "<project>/.sales-system/find_scripts.py"
```

Verify `schemas/`, `VERSION.json` and `find_scripts.py` are present. `MANIFEST.json` is what
lets a later upgrade tell a schema the user edited from one that hasn't been touched, so don't
skip it. Say plainly that the system layer was installed; don't expose paths unless asked.

Then record where the scripts were found, and prove they run:

```bash
mkdir -p "<project>/00-Config"
S=$(python3 "<project>/.sales-system/find_scripts.py") || exit 1   # writes 00-Config/paths.json
python3 "$S/setup_status.py" --doctor <project>
```

`--doctor` runs one script and reports its exit code, which is the check that would have caught
six days of silently skipped repairs on day one. **If it fails, fix it before continuing** —
everything after this point assumes the scripts actually execute, and the entire failure mode
being guarded against here is work that looks done and wasn't.

**If `.sales-system/` already exists**, don't re-copy anything — go to 1a.

**Never overwrite an existing `.sales-system/`.** A user may have edited a schema, and clobbering
that silently loses their work. Upgrading is its own operation, in its own skill.

### 1a. Check whether the folder has fallen behind

The plugin and the folder's schemas version independently, so check at the start of every
session:

```bash
R=$(python3 "<project>/.sales-system/find_scripts.py" --plugin-root) || exit 1
python3 "$R/skills/update-system/scripts/upgrade.py" --check <project>
```

If it reports changes, hand off to the **`update-system`** skill rather than reimplementing the
flow here — that skill owns it, including the plugin-level check and the marketplace auto-sync
explanation. Say what's waiting in plain terms first:

> Your folder is on the July build and the plugin ships August. That's the drift check against
> your CRM and the write guard, neither of which this folder has. Nothing of yours is
> overwritten — one schema you edited gets merged. Do it now, or carry on with setup?

**A folder that's behind is not broken**, so don't block on it. If they'd rather press on, note
it and carry on; just don't promise behaviour the installed layer doesn't have.

Then read `$S/../CONVENTIONS.md` — the rulebook the rest of this assumes. It lives in the
plugin, not the folder, because it has to agree with the skills that follow it.

### 2. Find out where they already are

```bash
S=$(python3 "<project>/.sales-system/find_scripts.py") || exit 1
python3 "$S/setup_status.py" --check <project>     # or --init on a first run
```

`--check` looks at the folder and marks steps complete from **evidence** — the file that exists,
the registry that has rows, the config key that's set. Never from memory of having done them. A
previous session that crashed mid-phase remembers nothing, and a user who did something by hand
last week never told anyone; both are recoverable by looking.

Then open with where they stand, not with a question:

> You're 60% through — 20 of 33 steps. Foundation and Goals are done; the CRM profile is built
> but the opportunity mapping hasn't been confirmed against real records yet.
>
> Next up is confirming that mapping — about five minutes. Or we can skip to something else.

**Never re-ask a question the checklist says is answered.** The `notes` column on each row exists
so a later session can read what was decided instead of asking again.

### 3. Work in slices, and save after every one

- **Ask in small batches.** Two or three questions, then do something visible with the answers.
- **Write the checklist after every completed step**, not at the end of the session. A session
  that ends unexpectedly should lose nothing.
- **Offer to stop.** Every three or four steps: "That's the pipeline connected — good place to
  pause, or keep going?" A folder they can grow into beats one abandoned at question fourteen.
- **Let them skip.** `Skipped` is a real status. So is `Blocked`, with a reason — use it rather
  than leaving something `Not started` forever while waiting on an admin.

```bash
python3 $S/setup_status.py --set <project> --key opportunities-mapping --status Done \
    --notes "Amount_Committed__c is the authoritative amount, not Amount"
python3 $S/setup_status.py --set <project> --key crm-connected \
    --blocked-reason "Waiting on Salesforce admin to approve the connected app"
```

Show progress when they ask, and at the end of every session:

```bash
python3 $S/setup_status.py --html <project>       # 00-Config/setup-progress.html
```

---

## Track 1 — Foundation

**Scope.** The most consequential answer, because it changes every CRM pull and every roll-up:

> Track just your own leads and deals, or your whole team's?

`individual` — pulls filter to their user ID, briefs speak in the first person.
`team` — also build `00-Config/team`, pulling the roster from the CRM role hierarchy rather than
making them type names, capturing each rep's CRM user ID. Confirm the list; hierarchies keep
people who've left.

Someone in an ops or management role often wants `team` even though they'd describe their own
quota when asked. Record as `scope:`.

**Storage format.** Registries are plain CSV or styled Excel workbooks.

| | `csv` | `xlsx` |
|---|---|---|
| Opening it | Raw text | A finished-looking table |
| Editing | Excel mangles dates and IDs; the guard repairs | Real typed cells, nothing to mangle |
| Data entry | Type and hope | Dropdowns of the org's real picklist values |
| grep / diff | Yes | No |

**Recommend `xlsx` when a CRM profile exists** — the dropdowns come from their real picklists, so
an invalid stage genuinely can't be typed. Recommend `csv` with no CRM, or if they'll grep the
folder. Write `storage_format:`. Plumbing stays CSV either way via `browsable: false`. Changing
later is safe and reversible: `--convert-all <project> --to xlsx`.

**Base currency.** Ask, and write `base_currency:` into `config.md`. It is the currency every
forecast total, goal attainment figure and pipeline number will be expressed in — records keep
their own currency, and a `converted_*` column beside each amount holds the same money in this one.
There is no default: a folder that has not been told cannot convert anything, and picking one for
them would put a number in a column meaning something they never agreed to.

If the CRM has a currency table, seed the rates from it in the same breath, so the folder's totals
reconcile against the CRM's own reports instead of quietly disagreeing:

```bash
python3 "$S/fx.py" --pull <project> --json '{"base":"USD",
  "convention":"units-of-currency-per-base","source":"CRM","rates":{"EUR":0.91,"GBP":0.80}}'
```

In Salesforce that is `SELECT IsoCode, ConversionRate, IsCorporate FROM CurrencyType WHERE
IsActive = true`; the corporate currency is the sensible default base, and `ConversionRate` is the
**reciprocal** of the multiplier the folder stores — `--pull` inverts it, so do not invert it
first as well. A single-currency org still benefits from one row at 1.0 and costs nothing.

**With no CRM, or a CRM whose currency table nobody maintains**, rates can come from a public
source instead:

```bash
python3 "$S/fx.py" --fetch <project>
```

Leave `rate_source:` unset (it defaults to `crm`) when a CRM currency table exists, so the folder's
totals reconcile against the CRM's own reports; write `rate_source: market` when it does not, or
when the user says outright that they do not trust it. Either way, **fetch the market rates as
well** — they cost one command and become the second opinion that `fx.py --check` measures the
authoritative source against. A CRM currency table set up once and never revisited is common, and
drifts several percent without anyone noticing; the drift line is how they find out. Mention
`rate_drift_threshold:` (default 2%) and `rate_staleness_days:` (default 30) only if they ask —
the defaults are reasonable and the setup conversation is long enough already.

**Folder structure.** Always `README.md`, `00-Config/`, `01-Tasks/`, `02-Context/`,
`.sales-system/`. Everything else arrives with its module, in Track 4 — an empty `05-Demand-Gen/`
in a folder belonging to someone who doesn't run campaigns is clutter that makes the whole thing
look unfinished.

Tasks sit at `01-` because it's the file opened daily. The root `README.md` is the single most
important artifact for making the folder navigable — write it in their words, name their company,
say which format the data is in and that it's safe to edit.

---

## Track 2 — Connections

Probe rather than interview. Look for email, calendar, CRM, meeting transcripts, chat,
enrichment. Report in plain language, ask about gaps, and record everything in
`00-Config/connections.md` **including what was absent**, so later skills don't retry dead tools.

Flag if **email is missing** — without it tasks can't be drafted, sent, or verified as done, and
engagement scoring loses its strongest signal.

Write the CRM sync posture to config: pulls automatic, **pushes never automatic** (field-by-field
diff, explicit yes), conflicts always surfaced, everything logged to `00-Config/sync-log.csv`.
Ask which objects are in scope and about validation rules that make writes fail.

If a connector needs authorising by someone else, mark the step `Blocked` with the reason and
carry on with what doesn't depend on it. Setup should never stall waiting on an admin.

---

## Track 3 — The CRM profile

**This is what makes a generic template fit a specific company.** Everything shipped is identical
for every user; the org's specifics live in `.sales-system/crm-profile/`. Skip entirely if no CRM.

Fetch each in-scope object's schema and read it properly — real orgs replace standard picklists
wholesale, and half the custom fields are integration-owned. **Use a subagent to extract**, asking
for exact values not summaries: every picklist's values in order, custom fields with types, what's
required on create, and any admin-authored description or help text. That last is
disproportionately valuable — it's where integration ownership and business rules are documented.

Write four files:

| File | Holds |
|---|---|
| `picklists.json` | The org's real values. These also become the Excel dropdowns |
| `field-map.json` | `crm` (which CRM this is), column mapping, `required_on_create`, `safe_to_push`, `never_push` **with reasons**, `shared_fields`, `ignore_fields`, `gotchas` |
| `contactability.json` | What blocks contact, and on which channel — look for channel-specific opt-outs |
| `profile.md` | The narrative version |

`field-map.json` also carries an **`activity` block** — the objects behind contact roles, email and
meetings, with the shape set out in `CONVENTIONS.md` §7a. Introspect it here and confirm it,
because three things about it are wrong more often than not:

- **Which object actually holds the email.** Most orgs have two candidates and populate one. Check
  volumes on real records rather than trusting that a field exists.
- **Whether direction can be established at all.** `email_direction_semantics` is
  `boolean_incoming`, `subject_heuristic`, or `none`. The activity object most orgs populate often
  has no direction field, and `none` is a legitimate answer — record it rather than reaching for
  the heuristic. Everything downstream then reports `replied` blank and engagement `undetermined`,
  which is the honest output and needs saying out loud here so it isn't read later as a bug.
- **How few meetings are linked to opportunities.** Count them. An org with thousands of meeting
  records and eighteen linked to a deal needs the account-linked fallback, and that number is
  usually a surprise worth showing.

**Check `on_hold_reason` against the loss-reason picklist.** Orgs that added an on-hold field by
cloning the lost-reason list are common, and the result is a picklist of reasons a deal *died*
governing a field that means *paused and expected to resume*. Every real reason then collapses to
`Other` — and once the rules branch on `on_hold`, the reason stops being a note and becomes data.
Where the two lists match, say so, show the generic enum the schema ships (procurement, fiscal year
boundary, customer unavailable, pilot running, awaiting partner, legal or security review), and let
them choose: keep the org's values, or have the field's picklist changed in the CRM and refresh the
profile. Do not silently substitute the generic list — the CRM would reject it on push.

Record the org's own auto-reply subject patterns too. An out-of-office counted as a reply marks a
departed contact's still-running mailbox as an engaged human, and that error compounds quietly.

Fill in `lead_link` — `activity_sync.py --plan` reads it to build the CRM activity read over
the user's leads, and it is the only route by which a colleague's logged call or cadence send
on a lead reaches the lead's clock. It sat unread for a month while the block said "nothing
reads it yet", and every handed-over lead read as *never touched* for exactly that time. Where
the profile ends up with no `activity` block at all, the plan falls back to the CRM dialect's
standard objects (Salesforce: Task and Event, `WhatId` for the deal, `WhoId` for the lead);
for a CRM with no dialect defaults the block is required or lead activity is unreadable, and
the brief will say so every morning until it is filled.

**Set `crm` correctly — it's load-bearing.** It selects the dialect in
`csvguard.CRM_DIALECTS`: which field holds the record identifier, which holds the
last-modified stamp, whether there's a query language, whether custom fields carry a
suffix report labels drop, and whether record IDs have more than one form. Get it wrong or
leave it out and everything still works, but generically — drift detection falls back to
matching identifier and timestamp fields by name.

If their CRM has no entry there, don't add one blind: check whether the generic behaviour
actually works against real records first. If it doesn't, put the specific keys
(`id_field`, `modified_fields`, `query_language`, `id_form`) at the top level of
`field-map.json`, which overrides the dialect without a code change.

Confirm what you found, especially anything surprising. Say which objects you profiled and which
you didn't. The mapping gets *proved* against real records in Track 4, not here — reading a
schema tells you a field exists, not that it holds what its name suggests.

---

## Track 4 — Modules, one at a time

**This is the part that used to be a single checkbox list and shouldn't be.** Enabling a module
means creating its folder and registry, getting real data into it, and confirming the data is
right. Do all of that for one module before starting the next, so a session that ends early
leaves working modules rather than eleven half-built ones.

Suggest a starting set rather than leaving them to choose blind: **Lead Tracking, Opportunity
Tracking, Daily Brief, Forecast Update** for most people, adding Renewals if they have a customer
base and Partner Tracking if they sell through channel. Record the choice in
`00-Config/enabled-modules.md`, then:

```bash
python3 $S/setup_status.py --init <project>    # adds the steps for the modules chosen
```

| Module | What it gives you |
|---|---|
| Market Tracking | Signals from your own newsletters and sources that change what to do |
| Competitor Tracking | Battlecards from your real win/loss record, stale-flagged by news |
| Demand Gen | Campaign attribution, plus turning signals into content worth publishing. The content half needs the standing conversation in Track 5a |
| Lead Tracking | Working lead list with contactability and sequence gates |
| Opportunity Tracking | Pipeline with risk flags and engagement |
| Renewals Tracking | Contract calendar, conversation commitments, churn risk |
| Partner Tracking | Sell-through and sell-with partners, kept separate |
| Quote Generation | Quotes off a real price list, with floors and approval thresholds |
| Content Tailoring | Decks, one-pagers, comparisons and follow-ups for named deals |
| Meeting Notes | Transcripts and call notes processed into action items, commitments, quotes and engagement |
| Daily Brief | Today's actions and meeting preparation |
| Weekly Brief | Trends, signals, competitor and account changes |
| Forecast Update | Pipeline against goals as an HTML dashboard |

Every module feeds the same task list.

### The four steps for each module

**a. Say what it does, in one or two lines**, and what it needs from them. Some modules need
nothing but a folder; Quote Generation needs a price list they may have to go and find.

**b. Create the folder and registry.** Omit the extension and the guard applies the project's
format:

```bash
python3 $S/csvguard.py --init <project>/07-Opportunities/opportunities \
    --schema opportunities --project <project>
mkdir -p <project>/07-Opportunities/import
```

Schema names: `team`, `goals`, `tasks`, `task_rules`, `customers`, `market_watchlist`,
`market_signals`, `competitors`, `campaigns`, `content_opportunities`, `leads`, `opportunities`,
`renewals`, `partners`, `deal_registrations`, `price_list`, `quotes`, `quote_lines`,
`content_assets`, `forecast_snapshots`, `sync_log`, `setup_checklist`, `opportunity_contacts`,
`fx_rates`, `meetings`, `commitments`.

**c. Load real data.** Through `crm_sync.py` — never a hand-written import, for the reasons in
`CONVENTIONS.md` §3c:

```bash
python3 $S/crm_sync.py --plan <project> --registry opportunities   # prints what to select
# run that query through the CRM connector, write the result to snapshot.json
python3 $S/crm_sync.py --seed <project> --registry opportunities --json-file snapshot.json
```

For a large object — leads especially — don't pull through the connector at all. Ask them to
export a report to `06-Leads/import/` and:

```bash
python3 $S/crm_sync.py --ingest <project> --registry leads --mode seed
```

Tell them the export **must include the record ID column**, or nothing can be matched. Read the
list of unmapped columns it prints back to them: an unmapped column is data silently not
imported, and it's their field names, so they'll spot what matters.

**d. Confirm the mapping against real records — the step that earns its place.** Show three
actual rows and walk the columns that matter:

> Here are three of your opportunities as they landed:
>
> | | Amount | Stage | Close date | Owner |
> |---|---|---|---|---|
> | Northwind Platform | 240,000 | Negotiation | 2026-09-30 | you |
> | Contoso Expansion | 0 | Proposal | 2026-08-31 | Dana |
> | Fabrikam Renewal | 85,000 | Discovery | 2026-12-15 | you |
>
> Contoso shows 0 — your org has both `Amount` and `Amount_Committed__c` and I've mapped
> `Amount`. Which one do you forecast on?

Reading a CRM schema tells you a field exists. Only a person can tell you which of four
amount fields the business actually uses, whether "Qualification" comes before or after
"Discovery" in their process, or that a whole stage is legacy and nobody uses it. **A mapping
error found here costs a minute. Found in a forecast, it costs the forecast** — and it will be
believed, because everything about the output looks right.

Then reconcile once, so the folder starts life provably in agreement:

```bash
python3 $S/csvguard.py --verify-sync <project> --registry opportunities --crm-json snapshot.json
```

Record what was decided in the checklist's `notes` — "forecast on `Amount_Committed__c`; `Amount`
is the list price before discount" is exactly the sort of thing that would otherwise be
rediscovered painfully in three months.

**e. How the pipeline is split — always ask, never assume.** Every folder with an opportunities
registry gets this question, in every scope, and the answer is recorded as `segment_split:` in
`config.md`. Until it is, the key reads `unasked` and the setup dashboard keeps the step open.
Don't skip it because the team looks small, and don't infer the answer from account names,
countries or owners: a team that runs its forecast call region by region shouldn't have to find
the option on its own, and a guessed split puts deals in the wrong region's list.

**Look first, so the question can offer what is already there.** Before asking, check for:
- a region, division, sector or territory field on the CRM Account or Opportunity. Read
  `crm-profile/profile.md` and the object schema, and look for names like `Division__c`,
  `Region__c`, `Territory__c`, `Sales_Segment__c` or `Theater__c`, plus their picklist values;
- `territory` filled in on `00-Config/team` rows;
- prose in `config.md` or a scheduled prompt that already describes a split ("three division
  tables: APAC, Public Sector, Commercial").

Then ask (as a card, CONVENTIONS §3b), naming anything you found:

> How does the team split its pipeline: by region, division or sector?
> - **Tagged in the CRM.** A field on the account or deal, e.g. `Account.Division__c` with
>   APAC / US Public Sector / Commercial *(name the field you found)*.
> - **By who owns the deal.** Each person covers a territory, and the split follows the owner.
> - **We don't split it.**
> - *(Other: they describe it.)*

Record the answer and do the follow-up for that answer:

| Answer | `segment_split:` | Then |
|---|---|---|
| Tagged in the CRM | `crm` | Map the field (below), fill the column once, offer the forecast's segment tables |
| By owner | `owner` | Fill `territory` on each active `00-Config/team` row, confirming each one with them, and offer the segment tables |
| Not at all | `none` | Nothing else. Forecasts won't offer segment tables |
| They'd *like* to split but it isn't recorded anywhere | `owner` if territories by person fit, otherwise `none` | Say the dependable fix is a field in the CRM that their admin adds. Note what they want in the checklist `notes` so a later session can offer it once the field exists |

For **`crm`**, record the field on the opportunities object in `field-map.json`:

```json
"segment_field": "Account.Division__c",
"segment_labels": {"US Public Sector": "Public Sector"},
"segment_order": ["APAC", "US Public Sector", "Commercial"]
```

`segment_labels` is display only; `segment_order` is the order the forecast's tables appear in.
The tag is used **as recorded**. It is never reclassified by geography or account name, so show
them a handful of tagged accounts and let them spot anything odd. An odd tag gets fixed in the CRM,
not here. Then fill the column once from the reconciliation pull:
`crm_sync.py --fill <project> --registry opportunities --json-file snapshot.json`.

Whichever way they split, ask the follow-up straight away: **"Should the forecast show a deal
table for each one?"** Record `forecast_segment_tables: true | false`, and `forecast_segment_window:`
if the answer isn't the current quarter (Track 7 has the keys).

### Module-specific notes

- **Leads** — expect sparse data and high volume. Derive `contactable` from
  `contactability.json` and say how many are contactable, in sequence, and have no email. That
  sentence tells them whether the list is worth working.
- **Opportunities** — recompute `risk_flags`, `close_plan_gaps`, `days_in_stage` after loading.
  Then create `opportunity-contacts` and build it, or the `single-threaded` flag has nothing to
  read and quietly reports every deal as fine:

  ```bash
  python3 $S/csvguard.py --init <project>/07-Opportunities/opportunity-contacts \
      --schema opportunity_contacts --project <project>
  python3 $S/contacts_sync.py --plan  <project>     # what to query, from the activity block
  python3 $S/contacts_sync.py --build <project> --input contacts.json
  ```

  Show them one deal's contacts afterwards, ideally one where `source` is `activity-only` — the
  gap between who the CRM lists and who is actually emailing is the thing that makes this land.
- **Demand Gen** — two registries, `campaigns` and `content-opportunities`, because it is two
  jobs. Create both here; the content half is then configured in **Track 5a**, which is not
  optional if they enabled this module. A folder with campaigns and no standing profile runs the
  measurement half correctly and the content half on an inference nobody checked.
- **Renewals** — often not a CRM object at all. Ask how renewals are tracked before assuming; a
  contract end date on the closed-won opportunity is the common answer.
- **Partners** — territories, named accounts and margin are authored here, not imported. Budget
  time for it or mark it `In progress` and move on.
- **Quotes** — needs a real price list with floors. If they don't have one to hand, mark it
  `Blocked` with what's needed rather than inventing prices.
- **Meetings** — create `13-Meetings/{Inbox,Raw,Notes}` alongside the two registries
  (`meetings`, `commitments`), and ask one question: **where do their call recordings and notes
  actually come from?** Zoom via a connector, exports from Otter or Teams dropped into the
  Inbox, or typed notes — record the answer as `meeting_sources:` in config so the skill offers
  the right pull instead of asking every time. If a transcript connector was found in Track 2,
  name it here and confirm it works by listing recent recordings. No import step: the registries
  fill as meetings happen, and an empty meetings registry at setup is the normal state, not a
  gap.
- **Briefs and forecast** — run each once at the end of the session. It's the fastest way to find
  out whether the data behind it is good enough yet, and it's the moment the whole thing starts
  looking worth having.

---

## Track 5 — Their own content

Everything generated for a customer reads from `02-Context/`. An empty context library produces
generic output, which is the fastest way for someone to conclude this doesn't work.

Two ways in, and offer both:

**Scan a folder they already have.** Ask whether their collateral lives somewhere — a Drive
folder, `~/Documents/Sales`, wherever the deck they last sent came from. Inventory it, propose a
filing, and get one confirmation before copying:

> I found 23 files. My reading:
>
> - **Corporate** (3) — company overview, the customer logo slide, the funding announcement
> - **Product** (6) — platform deck, two datasheets, the security whitepaper, two demo scripts
> - **Templates** (4) — intro email, follow-up, the MSA, an SOW
> - **Messaging** (2) — positioning doc, competitive matrix
> - **Not obviously useful** (8) — expense forms, an old org chart, four screenshots
>
> Copy the first four groups in?

Copy rather than move — never reorganise someone's own folders. Say plainly that copies are
copies and won't update when the originals do.

**A standing drop-box.** Create `02-Context/Inbox/` with a README saying what it's for. Anything
dropped there gets classified and filed on the next setup or content run. This is what makes the
library grow instead of being a one-time snapshot — most people won't have everything to hand
during setup, and asking them to go and find it stalls the session.

Sweep the inbox at the start of every resumed setup session and mention what turned up.

**The library:**

```
02-Context/Company/         Who you are, what you sell
          Messaging/        Positioning verbatim + messaging-summary.md
          Templates/        Emails and documents you already send
          Presentations/Corporate/   Who we are — executives want this
                        /Product/    What it does — evaluators want this
          Customers/        customers registry, from the CRM if connected
          Inbox/            Drop things here; they get filed
```

The Corporate/Product split matters: a deck mixing them lands badly with both audiences.

Copy any positioning doc **verbatim and** write a distilled `messaging-summary.md` — a 40-page
deck is too expensive to load on every request, and paraphrasing without keeping the original
loses the exact words someone chose.

For anything they don't have, create the folder with a README explaining what belongs there.
An empty folder with an explanation is an invitation; an empty folder is a gap.

---

## Track 5a — Content standing

**Only when the Demand Gen module is enabled.** Skip it otherwise, and say nothing about it —
campaign measurement has no standing dependency and a folder that never runs content should not
be asked these questions.

It sits here, after the context library, because the material just filed is what makes these
questions answerable rather than abstract.

### Do not infer standing. Ask.

> Surface signals systematically under-represent what an organisation knows. Research is titled
> for its subject, not its platform. Capability is not always marketed. A company can have half
> its evidence on a topic its published titles never name.

Proposing candidates from the context library is fine and often helps someone think. **Writing one
down before they have confirmed it is not.** What makes this worth a phase of its own is the shape
of the error: an inferred exclusion suppresses a whole category of content indefinitely, silently,
and nobody audits the pieces that were never suggested. So anything the user has not confirmed is
either left out or marked `Asserted` — never promoted quietly to fact.

### The questions, in order

1. **"What can you talk about publicly that a competitor couldn't?"** Open. For each answer,
   follow up twice: *"what's the evidence — data, research, a pattern across customers?"* and
   *"where does that live?"* The second follow-up is the one people skip and the one that matters:
   a standing claim whose evidence cannot be located cannot be used.
2. **"What's adjacent to you that you should stay out of?"** This populates the exclusions table,
   and it is **required, not optional** — a profile with no exclusions has not been thought about,
   and the exclusions are what stop news-hijacking. Prompt with the obvious traps: general
   commentary on their sector, policy at large, whatever topic is fashionable this month.
3. **"Is there anything you know that's hard to find internally?"** Populates the third section.
   Expect a real answer here; most organisations have one. Flagging it is the difference between
   a module that under-performs mysteriously and one whose limits are written down.
4. **Channel and voice** — where content publishes, under whose name, and who approves it.
5. **Sweep cadence** — standalone, or riding inside a brief they already run.

### Write the profile from their answers

```bash
mkdir -p "<project>/02-Context/Messaging"
cat > "<project>/02-Context/Messaging/standing-profile.md" <<'EOF'
# Standing profile

What this organisation can credibly speak about publicly, and the evidence behind each claim.
Captured at setup on <date>. Confirm quarterly — evidence accumulates and standing widens.

Answered by the person who runs this folder. Nothing here was inferred from the website, from
document titles, or from the product list, and nothing should be added that way later.

## Where we have standing

| Topic | Why us | Evidence | Where the evidence lives | Confidence |
|---|---|---|---|---|
| <topic> | <the specific claim only this org can make> | <data, research, customer pattern> | <path or URL> | Confirmed / Asserted |

## Where we do NOT have standing

| Topic | Why not |
|---|---|
| <adjacent topic> | <e.g. we sell into this market but hold no evidence about it> |

## Evidence that exists but is hard to find

<Anything the organisation knows but cannot easily locate or cite. An unlocatable claim cannot be
used, and this is where a content module quietly under-performs.>
EOF
```

Then fill it in with what they actually said, and enforce three rules:

- **Every row in the first table names a locatable artifact.** "We have a lot of research" is not
  evidence. A path or a URL is.
- **`Asserted` means they stated it and the artifact wasn't verified.** Allowed — they know things
  the folder does not — but marked, so a later sweep knows which claims have been checked.
- **The exclusions table is not optional.** If they can't think of one, prompt until they can.

### Seed the content-lens watchlist rows

One row per standing area, so market tracking is looking for the things they could actually speak
to rather than only the things that move deals:

```bash
python3 $S/csvguard.py --check-all <project>     # after adding the rows
```

Each carries `lens: content` (or `both`, where the term also matters to a named account) and an
`evidence_ref` naming the profile row that justifies it. A content row with no `evidence_ref`
hasn't passed the gate. Leave the deal-lens rows built in Track 4 alone — they default to `deal`,
which is what they were.

### Seed the content folder

```bash
mkdir -p "<project>/05-Demand-Gen/Content"
cat > "<project>/05-Demand-Gen/Content/README.md" <<'EOF'
# Content

Drafts live here — social posts, blogs, webinar briefs, signal-led outreach. One file per piece,
linked back to its row in `../content-opportunities` by `draft_path`.

Every piece has to name the standing-profile claim it rests on, in `standing_ref`. If no claim
fits, the answer is no piece rather than a weaker piece. Widening the profile is a conversation,
not a decision made mid-draft.

Two rules that are not preferences:

**Never comment publicly on a competitor's win, funding round or bad news.** It reads as rattled
rather than authoritative, and buyers notice. That intelligence is genuinely useful — it belongs
in competitor tracking, where it shapes positioning instead of becoming a post.

**Perishability is a deadline, not a label.** An `Hours` or `Days` item moves now or gets declined
and marked `Expired`. A breach comment written a fortnight late is worse than silence: it
announces you weren't paying attention. Leaving perishable items sitting in `New` until they rot
is the most common way this folder wastes a good angle.
EOF
```

### Record it in config

Written as bullets like the rest of `config.md`, so the skills can read it and a person can too:

```markdown
### Content

- standing_profile: 02-Context/Messaging/standing-profile.md
- content_voice: <person's name / corporate>
- content_publisher: <who approves and publishes>
- content_destination: <blog, LinkedIn, newsletter>
- content_sweep_cadence: <standalone / inside the weekly brief>
- content_automation: review
```

`review` is not a default worth changing here. Content goes out under someone's name, and the
week spent watching what the system *would* have published is cheap.

---

## Track 6 — Goals

**A forecast against the wrong number is worse than no forecast.** Ask for both levels:

> What are you measuring against?
> - **Company goals** — the number the business carries this year and this quarter
> - **Personal or team goals** — your own quota, or your team's
>
> Either or both. I'll frame every forecast against them and check back each quarter.

Capture metric, period, target and dates into `00-Config/goals`. Set `last_confirmed` and
`confirm_cadence` (quarterly default) — goals move mid-year, and an unconfirmed goal quietly
makes every forecast wrong. When one changes later, mark the old row `Superseded` rather than
overwriting; a goal that moved is part of the story.

For renewals the goal is **100%** — every renewal not secured is leakage, not a deal lost. Track
it separately in the forecast rather than as a currency target.

Set the goal in the base currency unless there is a reason not to. A target denominated in another
currency is converted like everything else, which means it moves during its own period as the rate
moves — defensible for reporting, uncomfortable for a quota, and worth saying out loud before they
choose.

---

## Track 7 — Tasks, automation and cadence

| Level | What happens | Good for |
|---|---|---|
| `manual` | Raises the task, you do it | Calls, meetings, judgement calls |
| `review` | Writes the draft, you approve | Almost everything customer-facing |
| `auto` | Acts, then reports | Internal, reversible, low-stakes |

Recommend **everything at `review`**: drafting is where most of the value is, and a week of
watching what the system *would* have sent is the cheapest way to learn whether you'd trust it
to send.

If they want `auto` on customer email immediately, say plainly that a misjudged follow-up is a
relationship cost that can't be undone — then if they still want it, apply the fences from
`CONVENTIONS.md`: never first contact, never pricing or commitments, `daily_cap` on every rule,
everything reported at the top of the next brief, delayed send where possible.

**How they want to be asked.** Everything at `review` ends in a question, and there are two ways
to put it (`CONVENTIONS.md` §3b, *How the system asks*). Record the answer as `approval_style:`:

| | What it looks like | Good for |
|---|---|---|
| `prompts` (default) | A card per decision with selectable options and a free-text *Other* for edits; rounds of four | Anyone working in Cowork or Claude Code |
| `numbered` | A numbered block in the text; reply with the numbers to run | People who read the brief as a file and answer from their phone, or a host with no prompt cards |

Ask this as a card itself — it is the first one they see, and it shows the default rather than
describing it. Say that `numbered` is also what every skill falls back to on a surface without
cards, so choosing `prompts` never strands them.

```bash
python3 $S/csvguard.py --init <project>/01-Tasks/tasks --schema tasks --project <project>
python3 $S/csvguard.py --init <project>/01-Tasks/task-rules --schema task_rules --project <project>
mkdir -p <project>/01-Tasks/Drafts <project>/.sales-system/cache
```

Populate starter rules matched to the modules enabled, wording triggers with the org's own
picklist values — a rule referencing a status the CRM doesn't have never fires. Start from this
table and drop the rows whose module is off. The guard assigns ids; the skills find rules by
`rule_name`, so keep the names as written.

| `rule_name` | Trigger | Task type | Automation | Cap | Enabled | Raised by |
|---|---|---|---|---|---|---|
| Reply owed | Inbound email from a lead or customer unanswered for 2 business days | Email Follow-up | review | 10 | yes | daily-brief |
| Sequence reply | Lead reached the org's *replied to sequence* status with no human touch since | Email Follow-up | review | 10 | yes | daily-brief, lead-tracking |
| Meeting prep | Meeting today with a tracked account | Meeting Prep | auto | — | yes | daily-brief |
| Deal gone quiet | Open **new-business** opportunity with no **outbound touch from us** for 14 days; renewal opportunities excluded | Email Follow-up | review | 10 | yes | daily-brief, opportunity-tracking |
| Close date pushed | `close_date_pushes` reaches 3 | CRM Update | manual | 5 | yes | opportunity-tracking |
| Single-threaded | One replying contact past the early stages | Call | manual | 5 | yes | opportunity-tracking |
| Renewal conversation due | Contract end inside the conversation lead time with no renewal opportunity | Call | manual | 5 | if renewals | renewals-tracking |
| Stale battlecard | Competitor with a logged signal newer than its card | Research | auto | 3 | if competitors | competitor-tracking |
| Follow-up guarantee | Open **new-business** opportunity the user owns with no outbound touch from us for the window (30 days unless they choose otherwise); no recorded touch counts as overdue; renewal opportunities excluded | Email Follow-up | review | 10 | yes | daily-brief |
| New lead untouched | Lead in the org's *new* status with no outbound touch for 2 days | Email Follow-up | review | 10 | yes | daily-brief, lead-tracking |
| Lead going cold | Lead the user owns, not in sequence, not on hold, no outbound touch for 14 days | Email Follow-up | review | 10, shared with the lead guarantee | yes | daily-brief, lead-tracking |
| Lead contact guarantee | Lead the user owns with no outbound touch for the window (30 days unless chosen otherwise), not in sequence, not on hold, not passed to a partner; no recorded touch counts as overdue | Email Follow-up | review | 10, shared, floor first | yes | daily-brief |
| Disqualify on opt-out or refusal | Opt-out or unsubscribe flag set `contactable = no`, or an inbound reply reads as not interested | CRM Update | review | 10 | yes | daily-brief, lead-tracking |
| Bounced address | Bounce flag set on a lead | Research | manual | 5 | yes | lead-tracking |
| Update records from email | Email traffic since the last brief on an owned deal or lead | CRM Update | auto | — | yes | daily-brief |

Three rows need their reasoning written into the rule's own `notes`, so the person who opens the
CSV a month later finds it next to the setting.

**`Update records from email` is the one shipped `auto`, and it writes only to the folder.** The
daily brief reads every thread since the last run on an owned deal or lead and catches the record
up — a dated note, a lead moved to engaged — with everything listed at the top of the brief and
the CRM push offered as one queue item, never automatic. The next step is never written on the
system's own reading: every record the user wrote to or heard from gets one proposed next-step
diff in the queue, current against proposed, whether or not the thread states a step and whether
or not the record was pushed earlier. A close date, an amount, a stage, or a negative reading in
a thread is likewise never applied unasked: those pause as *edit before applying* items showing
current against proposed with the line that implied it. Say this at setup, because "auto" alarms people until
they hear what it is allowed to touch; `review` makes every write wait, `manual` makes it only
report.

**Every no-activity trigger is worded as *outbound touch from us*, never as `last_activity_date`.**
That column looks authoritative because the CRM owns it, and it is not usable for this: it carries
import and seeding stamps, it is blank on untouched rows, and it stops moving when the CRM stops
logging. `opportunity-tracking` says how the touch is actually computed, that a record with no recorded
touch counts as overdue rather than excluded, and that a rule matching more than about a third of
the book after a full-window ingest is flagged as a possible broken signal *and still listed at
the cap* — a warning explains a long list; silence never does.

**The two guarantees ship enabled, and the cap is what makes that safe.** *Follow-up guarantee*
covers deals; *Lead contact guarantee* covers leads, on its own budget, with its own pair of keys
(`lead_followup_baseline:` / `lead_followup_backlog_at_enable:`). Each is a floor — a breach is a
system failure, not a ranking call. On day one every record in a fresh folder has "never been
touched", and the floor treats that as what it is: overdue. It does not flood, because the daily
cap is the number of drafts that will appear each morning, and it does not skip, because a
record with no recorded touch is the case the floor exists for. Setup's job is to make the first
week legible rather than surprising:

1. **Confirm the window and the cap** — 30 days and 10 are the defaults, and the user can change
   either. Keep the cap where they set it even when the backlog is large — clearing a backlog by
   flooding produces a book that has been mailed, not worked.
2. **Make sure the touch dates exist before anything is counted.** Ingest a full 90-day window of
   email, calendar and CRM activity through `activity_sync.py --ingest`, then `--lead-touch`. A
   blank `last_outbound_date` on an empty cache is not evidence; the brief will force this ingest
   itself if setup did not, but doing it here means the number in the next step is real.
3. **Compute the backlog and say the number out loud.** Count the open deals and leads they own
   whose last outbound touch is older than the window — including those with no recorded touch,
   named as such, and **excluding renewal opportunities**, which the renewal calendar works to the
   contract date and which never enter either deal rule — and tell them: "46 of your 74 open deals are already past 30 days, 17 with no
   contact on record; at a cap of 10 that is about a week of drafts." Write
   `followup_baseline:` (today) and `followup_backlog_at_enable: N`, and the `lead_` pair, so the
   brief can report progress as a fraction of the original. A person told that upfront
   understands the next week; one who is not discovers it as a wall of drafts. If setup never
   ran this step, the brief stamps the keys on its first run and says so.
4. If they want a floor off, `enabled = no` on that rule is the switch, and `on_hold` /
   `hold_until` are the per-record valves — say both, because a user who cannot find the valve
   disables the rule.

**Say what `on_hold` and `hold_until` are for.** Some deals are supposed to be silent — a live
award, a customer on leave, a pilot running, a budget cycle not yet open. `on_hold = yes` exempts
a deal from *Deal gone quiet* and *Follow-up guarantee* both, with `on_hold_reason` recording
why. A lead's valve is `hold_until` with a `hold_reason`: the clock is silent until that date and
restarts the day after, and the brief may propose one from a reply ("back in Q1") but writes it
only when the user confirms. A lead in an active sequence or passed to a partner is paused
without any of that. A user who does not know the valves exist disables the rules instead, so
mention them here and put them in each rule's `notes`.

**The lead clock needs the lead cache.** `activity_sync.py --lead-touch` writes
`last_outbound_date` from events matched to leads by email address, and a cache built before this
release holds no lead events. On a folder that already has an activity cache, ingest a full
history window (90 days) once, then `--lead-touch`, before enabling any lead rule — otherwise
every lead reads as untouched and the first brief is a wall of first-contact drafts.

**Briefs.** Three outputs with different jobs, and the split between them follows each org's
business rhythm — so ask rather than assuming.

| | Answers | Default cadence |
|---|---|---|
| **Daily brief** | What do I do today, and am I ready for my meetings | Weekday mornings |
| **Weekly brief** | What's changing around us, what should we do differently | Friday PM or Monday AM |
| **Forecast update** | Are we making the number, what would change the answer | Matches the forecast meeting |

> **Daily** — tasks due, follow-ups owed, today's meetings with attendee research and prep,
> and the news sweep (newsletters; competitors, customers and prospects; watched market themes)
> **Weekly** — trends, market signals, competitor news, changes at key accounts, content worth writing
> **Forecast** — pipeline against goals, renewal coverage, deals ranked by engagement
>
> Some people want pipeline movement in the weekly; others only in the forecast. Where would you
> put it?

Record as `brief_content:` — a short list per brief. Every brief skill reads it and honours it
over its own defaults.

**Confirm the news sweep.** It is a required step of the daily brief — the run fails its
Preflight without it — so say what it covers and confirm the keys rather than leaving them in
skill prose, where they disappear the first time a scheduled prompt is rewritten:

> Every morning the brief reads your newsletters (all Gmail categories — they live in
> Promotions) and runs up to 30 news searches. Accounts with a meeting that day, and deals or
> renewals inside two weeks, are always covered. The rest of your book is searched on a cadence
> that follows the relationship — competitors every 2 days, deals closing soon every 3, other
> deals and leads who replied weekly, customers and leads you're waiting on every two weeks, cold
> leads monthly, never-contacted leads every 45 days — most overdue first. Whatever doesn't fit a
> morning waits for the next one; it is not a failure. Items that only touch your content themes
> are shown, labelled, for demand-gen. Change any of that — the number of searches, a cadence, or
> leaving a group (never-contacted leads, say) out?

Use the user's answer for `news_sweep_budget` (how many searches a run their brief can carry) and
`news_sweep_cadence`. A large lead book needs one of the two: ~400 never-contacted leads at 45 days
is about 12 searches a run on its own. `market_sweep.py --plan` prints what the book needs at the
chosen cadences, so run it once and read the figure back to the user before moving on.

Write their answers — or the defaults — as flat keys under `### News sweep (daily brief)` in
`config.md`:

```markdown
### News sweep (daily brief)

- news_sweep_required: true
- news_sweep_window_days: 3
- news_sweep_newsletters: true
- news_sweep_competitors: all   # all | off
- news_sweep_customers: tiered   # tiered | daily | off
- news_sweep_prospects: tiered   # tiered | daily | off
- news_sweep_market_themes: true
- news_sweep_customer_renewal_days: 90
- news_sweep_prospect_close_days: 60
- news_sweep_prospect_top_n: 10
- news_sweep_quiet_morning: coverage_line   # coverage_line | silent
- news_sweep_content_lens: label   # label | off
- news_sweep_lead_statuses_excluded: passed to partner   # comma-separated lead statuses left out of the prospect sweep
- news_sweep_budget: 30   # web searches per run, all groups; a meeting today and a close or renewal inside 14 days are never left uncovered, the rest go most overdue first
- news_sweep_cadence: competitor=2, closing=3, renewing=7, top_deal=3, past_close=3, deal=7, engaged=7, customer=14, waiting=14, cold=30, new=45   # days between searches by relationship class; class=off leaves a class out
```

`python3 "$S/market_sweep.py" --add-config <project>` writes any of these that are missing, with
the defaults, and never touches one already there. Newsletter sources come from the watchlist
(market-tracking's first run); with no watchlist the competitor, customer and prospect searches
still run from their registries.

**Ask when the forecast call is** and schedule the forecast to land a few hours before it. A
forecast produced after the meeting is a record, not a tool. Record `forecast_cadence:` and
`forecast_day:`. Offer quarterly and annual runs too — those are the ones people mean to do and
don't.

Then ask how the page is used, because it decides the layout:

> On the forecast call, is the page something people read, or something they look things up in
> while someone talks? And should it show each person's pipeline total?

Write the answers as keys under `### Forecast page (forecast-update)` in `config.md`:

```markdown
### Forecast page (forecast-update)

- forecast_layout: full   # full | numbers_only
- forecast_by_rep: cards   # cards | notes_only
- segment_split: unasked   # unasked | none | crm | owner (asked in Track 4, step e)
- forecast_segment_tables: false   # true | false — needs segment_field in crm-profile/field-map.json
- forecast_segment_window: quarter   # quarter | month | period
- forecast_exclude_stages: none   # none, or comma-separated stages kept out of every figure
```

`numbers_only` is the reference sheet — figures and deal tables, with the commentary going to the
user in chat instead. `notes_only` keeps per-person totals off a page the team reads; they are still
recorded. Segment tables need the tag from Track 4, step e (opportunities). `python3 "$S/forecast_payload.py" --add-config
<project>` writes any of these that are missing, with the defaults, and never touches one there.
**Record them as keys, not as a paragraph.** A layout described only in prose is followed when
someone remembers it and silently lost when a scheduled prompt is rewritten.

---

## Track 8 — Verify and hand off

```bash
python3 $S/csvguard.py --check-all <project>
python3 $S/setup_status.py --html <project>
```

Read the guard's warnings, not just its errors. Then show the tree, present the README, open the
progress dashboard, and name the two or three things to do next. Under `xlsx`, describe what
they'll see when they open a workbook — the dropdowns especially, since that's the feature people
don't discover on their own.

Offer to schedule the briefs and the forecast.

**If setup isn't finished, say so plainly and say what's missing.** "You're at 78% — everything
you need for the daily brief and the forecast is working. Renewals is enabled but empty, so leave
it out of anything you rely on until we load it." That's a usable folder with a known edge. A
folder presented as complete when it isn't produces confident output built on nothing.

---

## Reconfiguring later

Everything above works as an edit. Show the current setting, ask what to change, run only those
steps, never silently overwrite — show before and after.

Common asks and where they land:

| They say | Do |
|---|---|
| "How far through am I?" | `setup_status.py --check` then `--html` |
| "Update my sales system" | `upgrade.py --check` then `--apply`; the plugin manager updates the skills, this updates the folder |
| "Turn on renewals too" | Add to `enabled-modules.md`, `--init`, run Track 4 for that module only |
| "My quota changed" | Track 6; supersede the old goal row, don't overwrite it |
| "Change the follow-up window / cap" | Edit the rule row; the floors are on by default, so this is a number, not a switch |
| "Less news in the brief" / "search my whole book daily" / "the sweep never finishes" | The `news_sweep_*` keys in `config.md` — `news_sweep_budget` (searches a run), `news_sweep_cadence` (days between searches per relationship class; `new=off` drops never-contacted leads), a group `off`, a shorter window, or `daily` for a group. `market_sweep.py --status` says what the book needs a run at the current cadences. `news_sweep_required: false` turns the step off and is said in the Preflight line by its absence |
| "We split by region now" / "we stopped splitting by division" / "use territories, not the CRM field" | `segment_split:` plus the follow-up in Track 4, step e |
| "Just numbers on the forecast" / "no by-rep section" / "tables by region" | `forecast_layout: numbers_only`, `forecast_by_rep: notes_only`, `forecast_segment_tables: true` in `config.md`; the last needs `segment_field` (Track 4, step e) |
| "Stop asking me with cards / start asking with cards" | `approval_style:` in `config.md` — `numbered` or `prompts`; one key, every skill reads it |
| "Why did the brief draft no follow-ups?" | Almost always an empty activity cache: `activity_sync.py --status`, then a full 90-day ingest and `--lead-touch`. A blank touch date is overdue, never a reason to skip |
| "Move to Excel" | `csvguard.py --convert-all <project> --to xlsx` |
| "The stages are wrong" | Re-run Track 3 for that object, then re-confirm against real records |
| "We can talk about X now too" | Track 5a; add the row with its evidence, and seed the content-lens watchlist row |
| "Start over" | Confirm first. Keep their data and context; rebuild config and checklist |

`--init` is safe to re-run at any time: it adds steps for newly enabled modules and never resets
anything already done.

---

## Working with registries humans edit

Under **`xlsx`** most hazards disappear: real typed cells, dropdowns preventing invalid values,
styling reapplied on every write, and a person's own highlighting preserved because writes update
in place.

Under **`csv`** Excel is hostile — it rewrites dates, coerces IDs, adds currency symbols. The
system normalises on read rather than forbidding edits.

Either way `csvguard.py` repairs what it can, preserves user-added columns, backs up before
writing, and refuses any write that looks like an accident rather than an edit. **Never write a
registry file directly** — go through the guard, or validation, styling and that protection are
all lost.

Mention repairs in one line and move on. Never lecture about how to save a file.
