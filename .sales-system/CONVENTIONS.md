# Sales system conventions

Every skill in this system reads this file before touching data. It exists so that ten
different skills, run weeks apart, produce a folder that still looks like one coherent thing.

If you are a human reading this: you don't need to. Open `README.md` in the project root
instead. This file is the rulebook the skills follow.

---

## 0. What lives where

Two things carry a version and they move independently. Knowing which is which prevents most
of the confusion around updating.

| | Holds | Lives in | Updated by |
|---|---|---|---|
| **The plugin** | The skills, every script, this file | The installed plugin directory | The marketplace |
| **The folder** | Registries, notes, briefs, `schemas/`, `crm-profile/`, `brand.json` | The connected project folder | `update-system` |

**Scripts run from the plugin, never from the project folder.** Finding the plugin is the
part that has to be done properly, and there is exactly one supported way to do it:

```bash
S=$(python3 "<project>/.sales-system/find_scripts.py") || exit 1
python3 "$S/csvguard.py" --check-all <project>
```

**Never interpolate `$CLAUDE_PLUGIN_ROOT` into a command.** It is set in Claude Code and
**empty in Cowork's bash sandbox**, and an empty variable is the worst kind of failure: the
path collapses to `/.sales-system/scripts/csvguard.py`, python exits 2 on a line the skill
was told to run before the real work, nothing surfaces to the user, and the brief comes out
looking entirely normal without ever having run the repair or the drift check. In one live
folder that went unnoticed for six days, during which engagement scoring never ran and two
schema violations sat unreported.

`find_scripts.py` resolves in this order — explicit override, cached answer, the documented
variable, then discovery of how Cowork and Claude Code actually lay plugins out — and exits
non-zero with an explanation when it can't. **Treat a non-zero exit as a full stop.** Say so
to the user and produce nothing: a brief built without registry repair and drift verification
is a different artifact and presenting it as the same one is the failure, not the missing
script.

It resolves *outward from the project folder*, because that is the one path a skill always
knows — it is the folder the user connected and the argument every command already takes. The
answer is cached in `00-Config/paths.json`, which is a cache and safe to delete. Override with
`SALES_SYSTEM_SCRIPTS`. To locate the plugin root itself rather than its scripts, add
`--plugin-root`.

A copy of `find_scripts.py` sits in the folder's `.sales-system/`; it is the only executable
that does, and it exists so the rest do not have to.

This is a deliberate reversal of the original design, which copied the whole layer into
every folder. That left each folder holding its own ageing copy of the scripts — including
a copy of the upgrader, so the thing meant to fix staleness was itself stale. Now there is
one copy of each script, it ships with the skills that call it, and updating the plugin
updates every folder's behaviour at once.

**Schemas are the exception and stay in the folder**, because they're meant to be edited —
add a column, extend an enum to match your CRM. That's the one thing an upgrade has to
reconcile rather than replace, and it's why `update-system` exists at all.

`plugin.json` carries `requires_template`, the minimum support-layer version the skills
need. The check is one-directional: skills newer than a folder call things that aren't
there and break; a folder newer than the skills is merely not fully used. A floor, not a
match.

## 1. The folder is the database

There is no hidden state. Everything the system knows lives in files the user can open,
read, and edit. If a skill needs to remember something, it writes it to a file in a folder
where a human would think to look for it.

Two consequences worth internalising:

- **Never store something only in a chat response.** If it matters tomorrow, it goes in a file.
- **Never write a file the user can't make sense of.** No opaque keys, no serialised blobs,
  no filenames like `data_v2_final.json`.

## 2. Two kinds of files

**Registries** are CSVs. One row per thing, one file per type of thing. They hold the
structured facts: who, how much, what stage, when. They are the files the user opens in Excel.

**Records and documents** are Markdown. They hold the narrative: call notes, research,
battlecards, briefs. They're readable in any text editor and in Finder's preview pane.

A lead has a row in `leads.csv` and, once there's anything to say about them, a note at
`06-Leads/Notes/LEAD-0042-jane-doe.md`. The row is the index; the note is the story. Link
them by putting the ID in the note's filename and frontmatter.

Drafts awaiting approval are a third case: they live in `01-Tasks/Drafts/` named
`TASK-00042-followup-acme.md`, with the task row pointing at them via `draft_path`. Keeping them
in one place means the user can review a morning's worth of drafts by opening one folder.

Never put a paragraph of narrative in a CSV cell. Never put a number that needs summing in a
Markdown file.

## 3. Registry rules

### Two storage formats, one interface

A registry lives as either **`.csv`** or **`.xlsx`**, chosen at setup and recorded as
`storage_format:` in `00-Config/config.md`. `csvguard.py` handles both through the same
commands — pass `leads.csv` and it finds `leads.xlsx` if that's what exists. **Never write a
registry file directly**; always go through the guard, or the styling contract and validation
are lost.

| | `csv` | `xlsx` |
|---|---|---|
| Opens as | Raw text | A finished-looking table |
| Greppable / diffable | Yes | No |
| Excel mangles values | Constantly; the guard repairs it | No — cells carry real types |
| Guides data entry | No | Dropdowns of the org's real picklist values |
| Needs a library | No | `openpyxl` |

The honest trade: `xlsx` is far better to work in and worse to inspect from a terminal. `csv`
is the safer default and the one that works everywhere.

Machine plumbing — the sync log, indexes, anything append-only that nobody opens — stays CSV
regardless of the setting. Schemas mark this with `browsable: false`. Turning a log file into
a binary buys nothing.

Converting is safe and reversible:

```bash
python3 "$S"/csvguard.py --convert-all <project> --to xlsx
python3 "$S"/csvguard.py --convert <path> --to csv
```

Originals are kept until the user deletes them.

### The xlsx styling contract

Everything below is derived from the schema, applied on every write, and idempotent — which
is what keeps a file readable after weeks of editing rather than decaying into a grid.

- Header frozen, filtered, and styled; each header carries the schema's note as a cell comment,
  so the guidance is where someone needs it
- Column widths by type; prose columns wrapped and wide, dates and money narrow
- Real date and currency cells, so sorting and filtering behave
- **Dropdowns on picklist columns**, populated from `crm-profile/picklists.json` — the user
  picks from the values their CRM actually accepts and can't type an invalid one
- Colour on status, health, and risk values, and on genuinely overdue dates
- `id` and derived columns shaded, to signal that editing them achieves nothing

Writes update in place, so a person's own highlighting survives. Run `--restyle <path>` if a
sheet has been mangled.

Colour is deliberately muted and applied only where it carries meaning. A sheet where
everything shouts is a sheet nobody reads, and colouring every past date — including
`created_date`, where being in the past is normal — teaches people to ignore the colour.

### Rules that apply to both formats

These exist because the user edits these files in Excel, and Excel is careless with CSVs.
`csvguard.py`, in the plugin, enforces and repairs them. Under `xlsx` most of the
repairs stop being necessary, because a real date cell can't be reformatted into ambiguity
and a real number can't acquire a currency symbol — but the rules still define the canonical
form the data is normalised to.

- **One header row.** No title rows, no merged cells, no blank spacer rows, no totals row at
  the bottom. Totals belong in a brief, not in the data.
- **Column one is `id`.** Format `PREFIX-0001`. Stable forever, never reused, never renumbered.
  If a row is deleted its ID retires with it.
- **Dates are `YYYY-MM-DD`.** Always. Excel will mangle these; the guard repairs them.
- **Money is a bare number.** `120000`, not `$120,000.00`. Currency is a separate column, and a
  derived `converted_*` column beside it holds the same money in the folder's base currency — see
  §8a. Sum the converted one.
- **No formulas.** A formula in a source file breaks every non-Excel reader. If the user wants
  a calculated view, generate a separate report file.
- **Empty means unknown, not zero.** Don't fill blanks with `0` or `N/A` or `TBD`.
- **Multi-value fields are semicolon-separated** — `single-threaded;no-close-plan`. Not commas.
- **Enum columns have fixed values** listed in the schema. Match case-insensitively when
  reading, write the canonical casing.

### User-added columns are sacred

If someone adds a `My Own Notes` column, it stays. The guard preserves unknown columns by
moving them to the end rather than dropping them. Never delete a column you don't recognise —
assume the user put it there on purpose.

### Always run the guard first

Before reading any registry:

```bash
python3 "$S"/csvguard.py --check-all <project>
```

Or for one file: `--check <path>` to inspect, `--repair <path>` to fix in place (it backs up
to `.sales-system/backups/` first, keeping the last 20 versions per file).

To add a row, use `--append <path> --json '{...}'` rather than writing CSV by hand. It
allocates the next ID, validates fields against the schema, and backs up before writing.
To get an ID without writing: `--next-id <path>`.

To add or update *many* rows, use `--upsert`, never a loop of appends and never a rewrite:

```bash
csvguard.py --upsert <project>/06-Leads/leads --key crm_id --json-file records.json
```

It matches on the key, updates matched rows in place, mints IDs only for genuinely new
ones, and never renumbers. This matters more than it sounds: **an ID is a promise**. Tasks,
notes and cross-references all point at it, so a bulk load that reassigns IDs by position
orphans every one of them silently.

Report repairs to the user in one line — "tidied up three dates Excel had reformatted" — and
move on. Don't lecture them about CSV hygiene. The whole point is that they don't have to
think about it.

### The destructive-write guard

Validation proves a registry is well-formed. It cannot prove it is *right*, and the way
data actually gets lost here is a script that rebuilds the file from a snapshot taken
earlier — every row valid, every row stale. The result validates perfectly clean
afterwards, because it is clean. It's just wrong.

So every full-file write is diffed against the file it replaces, matched on `id`, and
refused if the change has the shape of an accident:

| Trips on | Because |
|---|---|
| More than 10% (min 2) of rows disappearing | Rows don't vanish during an edit |
| More than 20% (min 10) of rows changing value | A fifth of the book moving at once is a rebuild |
| More than 20 non-empty cells being blanked | A feed missing a column looks exactly like this |
| **Any** closed record returning to an open state | A stale snapshot overwriting a decision |

The refusal prints the diff. Read it before doing anything else — if it's a rebuild from an
old snapshot, forcing past it reverts live edits and leaves no trace. To proceed anyway:
`--force`, or `SALESOS_FORCE_WRITE=1` for a script.

Two paths are deliberately exempt, and nothing else should be: normalisation repairs (they
touch cells but never identity — no row dropped, no value blanked) and archiving (removing
rows is the point, and they've just been written to `99-Archive`).

### Column ownership

Every column in every schema declares an `owner`:

| `owner` | Meaning | On a refresh |
|---|---|---|
| `crm` | The CRM is the source of truth | Overwritten |
| `local` | Authored here — `notes`, `health`, judgement calls | Never touched |
| `derived` | Computed here from activity, dates or pipeline | Never touched, and its churn is not evidence of data loss |

`local` is the default, because a field nobody has classified is safer left alone than
overwritten by an import. This is the knowledge that used to live only inside whatever
import script a session happened to write.

### `default` and `required_when`

Two optional per-column keys, both enforced by the guard on every `--check-all`. They exist because
a rule that lives in skill prose gets re-derived from a paragraph by every session, and a rule that
depends on being remembered is a rule that is sometimes not applied.

**`default`** — a blank cell in this column is filled with this value, and the fill is reported as
a repair. It runs before the `required` check, which is the whole point: when a new **required**
column ships into an existing registry, header reconciliation adds it blank to every row, and
without a default every one of those rows becomes a `NEEDS YOU` on the next run — in every skill,
since they all run the guard first.

Declare one **only where the value is genuinely the right reading of a blank.** `lens: deal` on
`market_watchlist` qualifies: every watchlist built before that column existed was deal-oriented,
so `deal` is not a guess, it is what those rows already meant. Never declare a default on an
amount, a date, a currency, or anything a person is supposed to decide — turning missing
information into an assertion is the failure mode this whole system is built against, and §8a
exists because of it.

**`required_when`** — required only at some point in a record's life:

```json
"required_when": {"column": "status", "in": ["Approved", "Drafted", "Published"]}
"required_when": {"column": "status", "not_in": ["New", "Declined"]}
```

`standing_ref` on `content_opportunities` is the case it was built for. A `New` idea hasn't been
tested against the standing profile yet and a `Declined` one never will be, so requiring it
outright would flag rows that are correct. A **drafted** piece with no named justification is
precisely what the column exists to catch. If the trigger column is missing or its cell is blank,
the gate holds no opinion — a check that fires because someone renamed the column it watches is
worse than one that stays quiet.

## 3a. Scope: whose pipeline is this?

`00-Config/config.md` carries a `scope` field that is either `individual` or `team`. It changes
how every skill behaves, so read it before pulling or summarising anything.

**`individual`** — the folder holds one seller's book. CRM pulls filter to their user ID. The
`owner` column exists but is nearly always the same person, so don't clutter output with it.
Briefs speak in the first person: "you have three deals slipping."

**`team`** — the folder holds a whole team's book, and `00-Config/team.csv` lists the reps.
Then:

- CRM pulls filter by the team's user IDs (or the manager's role hierarchy), not one person.
- `owner` becomes a real dimension. Roll-ups break out by rep, and coverage and quota
  attainment are computed per rep against `team.csv`, not just in aggregate. Computed is not
  the same as printed: on a page the whole team reads, a row of per-person totals turns a
  pipeline review into a leaderboard — and a misleading one, where one large renewal outranks a
  full book. The forecast's `forecast_by_rep:` decides whether they reach the page; either way
  they are recorded in the snapshot notes, and owner still shows per deal.
- Briefs speak about the team: "Dana has three deals slipping; the team is 68% to number."
- Flag rep-level anomalies a manager would want — someone with no activity this week, a rep
  whose forecast moved more than the rest, an unowned record.
- Never write to a record owned by someone else without saying whose it is first.

A team-scoped folder can still answer individual questions ("show me just my deals"), but an
individual-scoped folder genuinely lacks the data to answer team ones. When in doubt about which
a user wants, ask — and if they're in an ops or management role, `team` is the likelier default.

## 3b. Tasks — the layer that spans every module

Tracking data is inert. Tasks are how the system turns what it knows into what happens next, and
they are deliberately **one registry, not one per module**: `01-Tasks/tasks.csv`. A seller has one
day, not nine. Any skill may raise a task; any skill may close one. The user can add a row in
Excel and the system will pick it up.

Tasks sit at `01-`, immediately after config, because it's the file a person actually opens daily.

### Linking back

Every task carries `related_type` + `related_id` (`opportunity` / `OPP-0031`) plus a denormalised
`account_name`. The denormalisation is on purpose: a spreadsheet full of `OPP-0031` is unreadable,
and the whole premise is that this file makes sense when opened by a human with no tooling.

### The three automation levels

| Level | What the system does | Fit for |
|---|---|---|
| `manual` | Raises the task and gets out of the way | Calls, meetings, judgement calls |
| `review` | Drafts the artifact, sets status `Awaiting Approval`, waits | Almost everything involving a customer |
| `auto` | Executes without asking, then reports what it did | Internal, reversible, low-stakes work |

**`review` is the default and should stay the default.** Drafting is where most of the value is —
the blank page is the expensive part, not the send button. When in doubt, draft and wait.

### Constraints on `auto`

Auto-sending on someone's behalf is the one capability here that can cause damage you can't take
back. A misjudged follow-up costs a relationship, and the system's read of "this needs a nudge"
will sometimes be wrong. So `auto` is fenced:

- **Never the default.** It is only ever set by the user explicitly, per rule, in `task-rules.csv`.
- **Never for first contact.** Cold outreach and any first email to a person is `review` at most,
  regardless of rule. A bad first impression can't be retracted.
- **Never for commercial substance.** Pricing, terms, commitments, dates you'd be held to,
  anything a customer could reasonably treat as a promise — `review`, always.
- **Capped.** `daily_cap` on the rule limits how many a rule may fire per day. If a rule wants to
  fire twenty times, something upstream is wrong; stop and tell the user instead.
- **Reported.** Everything `auto` did appears at the top of the next brief, not buried. The user
  should never learn about a sent email by hearing it from the recipient.
- **Reversible where possible.** Prefer scheduling a send with a delay over sending instantly, so
  there's a window to catch a mistake.
- **Killable.** If the user says stop, set `enabled` to `no` on the relevant rules immediately and
  confirm what's now dormant.

If a task's automation is `auto` but any of the above applies, downgrade it to `review` and say why
in `notes`. Silently downgrading is fine; silently upgrading never is.

### How the system asks

Every skill that waits for a yes — an approval queue, a push, a field it proposes, a list it
found and wants confirmed — asks the same way, so the user learns one habit rather than fifteen.

**Prompt cards by default.** Where the host offers a structured question prompt (the
`AskUserQuestion` card in Cowork and Claude Code — selectable options plus a free-text *Other*)
and the user is present, the ask goes through it: **one question per decision**, a short header
naming the record, the concrete sentence of what will happen in the question text, the
recommended action as the first option and marked so, and *Other* as the path for a
customisation of that item ("the 15th, not the 11th", "drop the second paragraph"), applied to
that item before it runs and echoed in the result. The tool takes four questions per call, so a
queue goes out in rounds of four ordered by consequence, each round saying where it is. A list
to confirm — newsletters found in the inbox, probable duplicates, entries for a profile — is one
multi-select question when it fits in four options and rounds of four when it does not. A
decision the user should take deliberately (a push that starts an approval flow, an irreversible
CRM conversion, a customer-visible number) gets a card of its own, never folded into a batch,
and its option text says what the consequence is.

**Prose is the backup, and it is the user's to choose.** `approval_style:` in `config.md` is
`prompts` by default; `numbered` switches every skill to the written form — a numbered block,
the user replies with numbers, read literally ("1 and 3" is two items, not three), an ambiguous
reply asked about rather than resolved generously. The written form is also the automatic
fallback wherever no prompt exists: a plain chat surface, a host without the tool, or an
unattended run. A missing `approval_style:` key means `prompts` — this is the one setting with a
shipped default, so its absence is not a question to ask mid-brief. Briefs write the numbered block into the brief file in **both** styles, as the
record of what was offered.

**What never changes with the style.** Only an answered item moves; a dismissed card or an
unanswered round leaves everything at `Awaiting Approval`, to be asked again next time marked
*still waiting*. A scheduled or unattended run executes nothing; it writes the queue, says how
many are waiting, and **ends by putting out the first round of cards and stopping** — a card is
drawn only when a skill calls the prompt tool in a turn, so a run that merely promises cards on
"next open" has promised something no session can do. An unanswered card leaves everything at
`Awaiting Approval`. "Show my queue" (or "what's waiting", "queue", "ready when you are") in any
session on the folder rebuilds the pending items as cards from the registries and the latest
brief file, without re-running the skill that raised them; the state lives in the folder, not
the conversation. A run that cannot tell whether someone is present treats itself as unattended. No single yes covers a batch of customer-facing sends; the one bulk
option a brief may offer (past eight ready drafts) still runs item by item behind the fences and
is never offered when the queue holds a colleague's record or an unverified draft. The fences of
§3b are checked per item on every ask, whichever surface it goes out on.

### Lifecycle

```
Open ──> Drafted ──> Awaiting Approval ──> Done
  │                        │
  │                        └─> (edited, re-drafted) ──> Awaiting Approval
  ├─> Scheduled ──> Done            (auto, with a send delay)
  ├─> Snoozed  ──> Open             (snooze_until passes)
  ├─> Blocked  ──> Open             (blocked_reason cleared)
  └─> Cancelled
```

Set `completed_how` when closing so the record shows who actually did it: `user-approved`,
`system-auto`, `user-manual`, or `detected`.

### Detecting work the user did themselves

This is what keeps the list honest. People do things without telling the system, and a task list
that nags about work already finished gets abandoned within a week.

Before showing anyone their open tasks, sweep for evidence that they're already done. Each task
carries `verify_by` and `verify_target` describing what to look for:

| `verify_by` | Look for |
|---|---|
| `email-sent` | A sent message to `verify_target` after `created_date` |
| `email-reply` | A reply from `verify_target` — often better proof than a send |
| `calendar-event` | A past event matching `verify_target` that wasn't declined |
| `crm-activity` | A logged activity on the linked record |
| `crm-field` | The named field now holding a different value |
| `file-created` | A file existing at `verify_target` |
| `manual-only` | Nothing to detect; only the user can close it |

**Check the CRM as well as email and calendar.** Three sources carry evidence, and they see
different things:

- **Email** — what the user personally sent from their own mailbox.
- **Calendar** — meetings that happened, and whether they were declined.
- **CRM activity** — logged calls, auto-captured email, and field changes. Crucially this is the
  only source that shows **someone else's** work: a colleague who called the account, a manager who
  updated the next step, an SE who logged a POC outcome.

Under `team` scope the CRM is the primary source rather than a supplement, since a rep's mailbox
isn't visible and their work only shows up as activity records.

A field update is evidence too. If the task was "update the close date on Acme" and the close date
now differs, that's done — regardless of who did it. Where the CRM stamps an author (many orgs track
who last changed a next step), say who: "Dana updated the next step on Acme yesterday" is often more
useful than closing the task silently.

Activity tables are large and frequently auto-populated by email capture, so the profile may carry
query bounds and noise-filtering guidance. Honour both — an unbounded activity query can time out,
and unfiltered auto-captured email will bury the handful of records that mean anything.

When you find evidence, close the task with `completed_how = detected` and put the specific proof
in `completion_evidence` — "email to jane@acme.com sent 2026-08-04 09:12", not "found evidence".
The specificity is what lets the user overrule you when you're wrong.

Be conservative. A false close hides real work, which is worse than a task that lingers a day
longer. If the evidence is ambiguous — an email to the right domain but a different person, a
meeting that may have been about something else — leave it open and mention the near-match rather
than deciding. Never close a task because time passed.

### Raising tasks well

A task list is only trusted if every row earns its place. Before raising one, ask whether the user
would thank you for it.

- **Fill in `why`.** One line of justification. A task with no reason gets ignored, and one ignored
  task teaches people to skim the whole list.
- **Be specific in `title`.** "Send pricing follow-up to Jane Doe (Acme)" beats "Follow up on Acme."
  The title should be actionable without opening anything else.
- **Don't duplicate.** Check for an open task with the same `related_id` and `task_type` first. If
  one exists, raise its priority or update its due date instead of adding a second row.
- **Respect the caps** in `task-rules.csv`. A brief that generates thirty tasks has generated zero.
- **Prefer fewer, better tasks.** If you can only raise three, raise the three that matter.

### Tasks that also live somewhere else

`external_system` and `external_id` let a task carry a pointer to a copy in Todoist, Reminders,
Asana, or wherever the user actually looks. Blank means the task exists only here.

There is no bridge built yet — these columns exist so that adding one later is a small job rather
than a schema migration. If you do build one, the hard part isn't the plumbing, it's deciding
which side wins. Say so rather than papering over it: this folder has to be the source of truth
for anything the system drafts or verifies from email, because the external app can't see that
context. A mirrored copy is a convenience, not a second master.

### Rules are configuration, not code

`01-Tasks/task-rules.csv` holds the policy: what conditions raise what tasks, at what automation
level, with what caps. It's a CSV so the user can open it and change `automation` from `review` to
`manual`, or flip `enabled` to `no`, without asking anyone. Read it before raising tasks and honour
what it says, including when it says don't.

If the user asks for behaviour that isn't in the rules, add a rule rather than hard-coding the
behaviour into a one-off — that's what makes it inspectable and reversible later.

Skills refer to rules by `rule_name`, never by id — ids are whatever the guard assigned in that
folder. Four names the daily brief, `opportunity-tracking` and `lead-tracking` look for: *Deal
gone quiet* and *Lead going cold* (the discretionary 14-day lists, ranked and capped) and
*Follow-up guarantee* and *Lead contact guarantee* (floors, **shipped enabled**, reporting
progress against `followup_backlog_at_enable:` / `lead_followup_backlog_at_enable:` in
`config.md`, which the brief stamps itself if setup did not). The two lead rules share one budget
of 10 drafts a day, floor first; the deal rules have their own. Any rule whose trigger is "no
activity" is worded as **no outbound touch from us** and computed from contacts, the activity
cache (`activity_sync.py --lead-touch` for leads) and a populated CRM activity table — not from
`last_activity_date`. Three things such a rule must never do: trust a blank on an empty cache
(force a full-window ingest first), exclude a record because it has no recorded touch (that
record is overdue by definition, and is listed as *no recorded touch*), or withhold the list
because it matched too much (warn in one line, then list at the cap). Silence is the one output
a follow-up rule is not allowed to produce. `on_hold = yes` exempts a deal; a future
`hold_until`, an active sequence, or a partner-held status exempts a lead. **A renewal
opportunity is exempt from both deal rules by construction** — *Deal gone quiet* and *Follow-up
guarantee* are new-business rules. A renewal's clock is the renewal conversation window
(`renewals-tracking`, `renewal_conversation_lead_days` against the contract end), which is a
different question from "has anyone written to them lately", and drafting a 14-day nudge to a
customer whose contract runs eight more months is noise that trains people to ignore the queue.
A deal is a renewal when its `type` is the org's renewal marker (the profile's
`renewals.renewal_identification.type_value`, with `also_check` fields corroborating; `Renewal`
or `Existing Business` in the generic enum) **or** its id appears as `renewal_opp_id` in
`08-Renewals/renewals`. Either is sufficient. Exempt renewals are counted and named in one line
("6 renewal opportunities exempt — tracked by the renewal calendar"), never silently dropped, and
they stay out of `followup_backlog_at_enable`.

*Update records from email* is the one rule that ships `auto`, and its `auto` means folder writes
only — a dated notes append, a lead to engaged — reported at the top of the brief with the CRM
push offered as a single queue item. The next step is never among the auto writes: **every
outbound the user sent and every customer reply since the last brief produces a proposed
`next_step` in the queue, one diff per record**, current against proposed with the line behind
it — regardless of whether the record was pushed to the CRM, written by Tier 1, or proposed
earlier. Close date, amount, stage and negative sentiment read from a thread are never applied on
the system's reading: they wait as *edit before applying* items with current, proposed, and the
quote. That tier cannot be configured down. And before any brief calls a staged draft unsent —
re-offers it, counts its deal as untouched — it searches sent mail by the recipient's address and
reads the thread; a draft the user sent from their mail client is closed with the evidence and
counted as a touch.

## 3c. Seeding is not refreshing

These are different operations and confusing them is the single most expensive mistake
available in this system. Both fill a registry with CRM data; only one of them is safe to
run twice.

| | Seed | Refresh |
|---|---|---|
| When | First load, once | Every time after |
| Against an existing registry | **Refuses** | Expected |
| Writes | Every column | Only `owner: crm` columns |
| Local edits since last sync | Destroyed | Preserved |
| IDs | Minted | Never renumbered |

```bash
crm_sync.py --plan    <project> --registry opportunities        # what to pull
crm_sync.py --seed    <project> --registry opportunities --json-file recs.json
crm_sync.py --refresh <project> --registry opportunities --json-file recs.json
crm_sync.py --verify  <project> --registry opportunities --json-file recs.json
crm_sync.py --ingest  <project> --registry leads --file <export.csv> --mode refresh
```

**Never write your own import.** If `crm_sync.py` can't do what's needed, extend it — a
one-off script in a session is exactly how a seeder gets re-run as a refresh months later
by someone who assumed it was idempotent. Any script that rebuilds a registry from a
snapshot is a seeder, must refuse to run against a registry that already has rows, and
must say so rather than helpfully proceeding.

**The CRM read belongs to the skill, the comparison belongs to the script.** The CRM is
reachable only through a connector the agent holds, so the flow is always: run `--plan` to
learn what to select, query through the connector, write the result to JSON, hand it to
`--refresh` or `--verify`. The scripts never talk to a CRM, which is what keeps them
CRM-agnostic and testable. `--plan` prints a ready-made query only where the CRM has a
query language the profile names; otherwise it names the fields and leaves the asking to
whatever the connector offers, because a query invented for an unknown API looks
authoritative and doesn't run.

### Bulk loading through a report export

Pulling records through a connector costs roughly a thousand tokens each — fine for 200
deals, absurd for 27,000 leads. For anything large, have the user export a report to
`<module>/import/` and run `--ingest`, which handles what exports generally get wrong:
cp1252 encoding rather than UTF-8, `M/D/YYYY` dates, booleans that arrive as `0`/`1` in one
column and `true`/`false` in the next, field labels instead of API names, title rows above
the header, and "Grand Totals" or confidentiality lines below the data. None of that is
particular to one vendor; it comes from the export machinery.

**The export must include the record ID column.** Without it nothing can be matched, and
rows will be skipped rather than guessed at. Ingest reports every column it could not map —
read that list, because an unmapped column is data silently not imported.

### Vendor quirks are named, not assumed

Nothing in this system is built for a particular CRM. But individual CRMs do have quirks
that silently corrupt an import, and pretending otherwise doesn't help anyone — so each is
declared against the CRM it belongs to in `csvguard.CRM_DIALECTS`, keyed on `crm` in
`field-map.json`, and applied to that CRM alone. An unrecognised CRM, or none at all, gets
generic behaviour throughout.

What a dialect declares: the record's identifier and last-modified field names, the query
language if it has one, whether custom fields carry a suffix or namespace that report
labels drop, and whether record IDs have more than one form.

That last one is currently Salesforce only. It has two forms of every ID — reports export
15 characters, the API returns 18 — which compared raw never match, so an import that
assumes one form loads every record twice. **Matching is on `crm_key()`, never on `crm_id`
directly.** `crm_key` changes nothing by default: an ID is an opaque string, and guessing
at its structure is how unrelated records get merged. Even for Salesforce it only collapses
18 to 15 when the last three characters verify as that CRM's checksum of the first fifteen.

Any of it can be overridden per org by putting the same keys at the top level of
`field-map.json` — which is how a CRM with no dialect entry, or one whose API has been
customised, gets handled without a code change.

## 4. IDs by type

| Prefix | Registry | Lives in |
|---|---|---|
| `REP` | team roster (team scope only) | `00-Config/team.csv` |
| `TASK` | tasks | `01-Tasks/tasks.csv` |
| `RULE` | task rules | `01-Tasks/task-rules.csv` |
| `CUST` | customers | `02-Context/Customers/customers.csv` |
| `SIG` | market signals | `03-Market/signals.csv` |
| `COMP` | competitors | `04-Competitors/competitors.csv` |
| `CMP` | campaigns | `05-Demand-Gen/campaigns.csv` |
| `LEAD` | leads | `06-Leads/leads.csv` |
| `OPP` | opportunities | `07-Opportunities/opportunities.csv` |
| `REN` | renewals | `08-Renewals/renewals.csv` |
| `ASSET` | content assets | `10-Content/asset-index.csv` |

Cross-references use the ID: a lead that converts gets `converted_opp_id = OPP-0031`. A
renewal points at `customer_id = CUST-0009`. This is what lets a brief walk from a calendar
event to a deal to the account's history without guessing.

## 5. Naming

- Folders: `Title Case With Spaces`, prefixed with a two-digit number for sort order.
- Registry CSVs: `lowercase-plural.csv`.
- Record notes: `<ID>-<slug>.md` — `OPP-0031-acme-platform.md`.
- Dated outputs: `YYYY-MM-DD-<slug>.md` — `2026-08-03-daily-brief.md`.

Numbered folder prefixes are there so the folder opens in a sensible order in Finder rather
than alphabetically. The numbers aren't meaningful beyond that.

## 6. Markdown records carry frontmatter

```markdown
---
id: OPP-0031
type: opportunity
account: Acme Corp
updated: 2026-08-03
---
```

Skills use this to find records without parsing prose. Keep it minimal — the registry holds
the structured data, frontmatter just makes the file findable.

## 7. CRM sync

This project is configured for two-way sync. The asymmetry is deliberate and load-bearing:

- **Pulls are automatic.** Reading from the CRM needs no permission.
- **Pushes are never automatic.** Before writing anything to the CRM, show a field-by-field
  diff — current CRM value, proposed new value — and get an explicit yes. Batch pushes get a
  summary table and one confirmation for the batch.
- **Conflicts go to the user.** If both the folder and the CRM changed since `last_updated`,
  don't pick a winner. Show both and ask.
- **Log everything** to `00-Config/sync-log.csv`, pulls included.

### Both sides, same action

> Any change to a synced record is applied to **both** the local registry and the CRM in the
> same action. Never one alone, never "push it later". Where a push is refused or blocked — a
> duplicate rule, a validation error, a departed contact — record the failure on the local row
> so the folder is never silently ahead of the CRM.

"Push it later" is how a folder ends up confidently reporting numbers the CRM disagrees with.
If the push can't happen now, set `sync_status` to `pending-push` and say so in the same
breath as reporting the local change — an unpushed edit is a half-finished action, not a
completed one.

### The four states, and keeping them true

Each synced row carries `crm_id`, `sync_status`, `crm_last_modified` and `last_synced`:

| `sync_status` | Meaning |
|---|---|
| `local-only` | Exists here, not in the CRM. Never pushed. |
| `synced` | Matched the CRM as at `last_synced`. |
| `pending-push` | Changed here since then; the CRM is currently wrong. |
| `conflict` | Both sides changed. Needs a human. |

These are only worth anything if they're maintained. **Set `pending-push` on every local
edit to a CRM-owned field, and clear it only on a confirmed push.** A column where every row
says `synced` forever answers no question at all.

`crm_last_modified` holds the CRM's own timestamp as at the last sync, and `last_synced`
when the row was last reconciled. Together they make drift computable rather than guessable:
if the CRM's current timestamp has moved past `crm_last_modified`, the change came from over
there; if `last_updated` is later than `last_synced`, it came from here.

A row with an empty `crm_id` has never been pushed. Don't create CRM records as a side effect
of some other task — creating records in a system of record is its own decision.

### Tags the folder never edits: `--fill`

Some CRM-owned columns are tags rather than deal facts — the account's segment, region or
division. Nobody edits them in the folder, so there is no local value to protect, and a drift
check on them would only produce noise: a tag column added by a template update arrives blank in
every existing row, and the first verify afterwards would report the entire registry as drifted.
Those columns ride along in the `--sync-query` pull without being compared, and
`crm_sync.py --fill` writes them — that column only, existing rows only, no sync stamps, and a
blank in the CRM never clears a local value. Because nothing local can be lost, `--fill` is safe in
an unattended run where `--refresh` is not.

The segment tag is declared once in `crm-profile/field-map.json`, as `segment_field` on the
object (`Account.Division__c`, say), with optional `segment_labels` for display and
`segment_order` for the order tables appear in. It is stored **as tagged** and never
reclassified — not by geography, not by account name — so a split built on it matches the CRM's
own reports. A tag that looks wrong is something to raise with the user, not to correct.

Whether a team splits its pipeline at all, and how, is recorded as `segment_split:` in
`config.md`: `crm` (the tag above), `owner` (the `territory` each person covers on the team
roster), or `none`. It starts as `unasked`, and **it is asked, never inferred** (§9). Setup asks it,
the upgrade that adds it asks it, and the forecast asks it before building until someone answers.

### Verify before you report

**Run a drift check at the top of every brief and every forecast**, before computing anything
from a synced registry:

```bash
csvguard.py --sync-query <project> --registry opportunities     # what to select
# ... query the CRM through the connector, write the result to snapshot.json ...
csvguard.py --verify-sync <project> --registry opportunities --crm-json snapshot.json
```

Three outcomes, and the distinction decides what to do:

| | What happened | Response |
|---|---|---|
| **DRIFT** | The CRM changed since the last sync — someone else edited it | `--refresh` to accept, or push if the local value is the right one |
| **AHEAD** | Changed here and never pushed | A push failed or was skipped; the CRM is currently wrong |
| **CONFLICT** | Both sides changed | Show both and ask. Never pick a winner |

Lead with what it found — **to the user.** "16 opportunities changed owner in the CRM since your
last sync" is exactly what they need; the same run reporting a quietly wrong by-rep split is worse
than no report, because it will be believed. But sync state belongs in the conversation and in the
snapshot row, **not on an artifact other people read** (§8, *Artifacts other people read*): resolve
material drift before building, rather than printing it on the page.

`--refresh` touches only the records handed to it — rows absent from the payload are left exactly
as they are — so accepting a handful of drifted records is a narrow, safe operation. When the
payload is a subset, pass `--partial` to `--verify` and `--dry-run` as well, or every row left out
is reported as missing from the CRM and the real finding is lost in the noise. Where
`crm_last_modified` is empty the direction of a change cannot be derived at all; one full refresh
stamps the baseline and it resolves from then on. **Never accept drift unattended** — that is
accepting someone else's edit on the user's behalf. Record it and ask.

If a check can't run — no connector, no profile, the user in a hurry — say so in one line
and label the numbers as unverified. Silence reads as confirmation.

### Fields the profile says to ignore

`field-map.json` may carry an `ignore_fields` block. Those fields exist in the CRM and are
deliberately excluded from this system — not unmapped, not forgotten, excluded.

This usually happens where an org has accumulated several fields claiming the same meaning, and the
user has picked one. Honour that: don't import them, don't display them, and don't offer to
reconcile them against the field that was chosen. Re-importing a rejected field rebuilds exactly
the ambiguity the user resolved.

If someone asks about an ignored field, say the system tracks the chosen one only and offer to
query the CRM directly. That answers the question without quietly adding a second source of truth
to the folder.

## 7a. Activity, contacts, and evidence that may not exist

Some of the most useful things this system says — who is on a deal, whether they answer, whether
a meeting happened — are not fields in a CRM. They are inferences from the activity record, and
the activity record is the messiest data any org owns. Three rules keep the inferences honest.

### The `activity` block names the objects

Contact roles, email and meetings are named differently in every CRM, so nothing in the template
may hardcode an object name. `field-map.json` carries an `activity` block that
`configure-project` fills by introspection:

```json
"activity": {
  "contact_role_object": "...",
  "contact_role_fields": {"id": "...", "opportunity": "...", "contact": "...",
                          "role": "...", "primary": "...", "name": "...",
                          "title": "...", "email": "..."},
  "email_object": "...",
  "email_fields": {"direction_flag": "...", "opportunity_link": "...",
                   "account_link": "...", "lead_link": "...", "from": "...",
                   "to": "...", "subject": "...", "date": "..."},
  "email_direction_semantics": "boolean_incoming | subject_heuristic | none",
  "meeting_object": "...",
  "meeting_fields": {"opportunity_link": "...", "account_link": "...",
                     "lead_link": "...", "attendee": "...", "subject": "...",
                     "date": "..."},
  "auto_reply_subject_patterns": ["Automatic reply%", "Out of office%"],
  "bounce_subject_patterns": ["Undeliverable%"],
  "meeting_subject_patterns": {"accepted": ["Accepted:%"], "invitation": ["Invitation:%"]}
}
```

`lead_link` is read by `activity_sync.py --plan`, which builds the CRM activity read over the
user's leads from it. It was recorded for a month under the note "nothing reads it yet", and
in that month no CRM activity was ingested for leads *or* deals — the mailbox read was spelled
out and ran every morning, the CRM read said "per the profile" and never ran once. Introspect
the block once and fill every link; introspecting twice is how two versions end up disagreeing.

`email_direction_semantics` is the load-bearing one. It is the difference between a reliable
answer and a guess, and **whatever consumes it must say which one it is giving.**

### The CRM activity read is prescribed, and it covers leads

The same rule as the mailbox read below, for the same reason: a fetch that is not written down
is a fetch that does not happen. **Every run of a brief ingests the CRM's activity for its
window over both registries** — every activity record linked to an open opportunity *or to a
lead in the registry* — as `activity_sync.py --plan` prints it: bounded by the profile's query
rules, paged to exhaustion, handed back as one payload with `"source": "crm"`, each record
tagged with the CRM's own ids (`opp_crm_id`, `lead_crm_id`) for the ingest to resolve through
`crm_id`, the owner's name as `by`, the record's id as `crm_id`. Never a query per account, and
never the deals alone. For Salesforce the plan prints **four** statements — Task and Event,
each once for deal links and once for lead links — because Salesforce allows a semi-join only
at the top level of a WHERE clause, never inside `OR`. Every one of them runs. Where no `activity` block exists and the CRM's dialect declares no
defaults, the plan exits 1 and the brief says lead and colleague activity is unreadable — it
does not improvise an object name.

Why leads, specifically: the mailbox and the calendar see the user's own traffic, and for a
deal that is most of the evidence. For a lead it is often none of it. A handed-over lead, a
lead a colleague called, a lead in someone else's cadence — that work exists only as CRM
activity, and a clock fed from the mailbox alone reads every one of them as *never touched*.
`--status --json` reports `needs_crm_full_window` separately from `needs_full_window`: a cache
that has never taken a CRM payload takes the full 90-day window for the CRM read while mail and
calendar stay incremental.

**A colleague's touch counts, and is named.** The lead clock measures whether the company has
left this person alone, so a colleague's logged call or cadence send resets it. Because the
decision it feeds is different — continue their thread, or start fresh — `last_outbound_by`
carries the name, blank meaning the user's own mailbox or calendar, and every list that shows
the date shows the name.

**What the folder knows and the CRM does not goes the other way, on the user's yes.** A call
or off-calendar meeting the user reports is recorded with `activity_sync.py --log` — same key,
same dedup, lead or deal — so the clock moves on the user's word. Whether it is also logged to
the CRM is an offer under §7: one card per record, never automatic, never folded into a field
push. Only what the CRM cannot see is offered — reported calls, meetings and notes, and sent
email only where the profile says the org does not auto-capture it; where it does, a second
Task per message is a duplicate the cache's dedup would hide and the CRM would keep. On yes the
CRM's activity id goes back onto the cached event so the next read recognises its own copy.

### The mailbox read is exhaustive, every run

The activity cache is only as good as what the briefs hand it, and the fetch is the one part
the script cannot check. So the rule for the fetch is fixed: **every run of a brief reads all
received mail and the whole sent folder for its window** — two queries, received
(`-in:sent`, wherever it is filed; never `in:inbox`, which misses every archived reply) and `in:sent`
since the last run (capped at seven days; 90 days when `--status` says the cache cannot be
trusted), paged until the connector has no more. Never a search per account, deal or contact
as the primary read: that finds only what was already known to look for, and it misses the
sent follow-up whose task still says *Awaiting Approval* and the reply on a thread whose subject
names nothing tracked. Both directions must be present in the same ingest, because direction is
derived from the user's address and an inbox-only read leaves every outbound clock blank. The
brief says what it read — counts in, counts out, how many attributed, how many unmatched — and
a run that read nothing says so rather than implying the clocks moved. Zero sent messages over
a working week is a failed query, not a quiet user.

The read is turned into events by `ingest_gmail.py`, never by hand: it takes what the
connector returned per query-day, derives date, direction and counterpart, and stamps the
window that was read as the source's watermark. Every ingest payload carries
`"window": {"since", "until"}` (until exclusive); the watermark is the end of what was read,
not the day the ingest ran, and the next run's window starts on that day (one day of
overlap, which dedup absorbs, because the last read may have ended partway through it) — so a gap of missed
mornings is read in full by the next run that happens. Where the connector cannot date a
search hit or page past one result page (the Gmail connector, as of 2026-10), the window is
read one day at a time; the daily-brief skill keeps the connector notes.

Mail reaches deals by the strongest evidence available: a deal id, the account name, the
address of a person on the deal (`opportunity-contacts`), then — after a lead's own address
has had its chance — a domain that names exactly one open deal (`opportunity-contacts`
addresses and `00-Config/opp-domains.csv`, one `opp_id,domain` per row). A domain that names
two open deals stays unattached and counted, except that the user's own mailbox credits the
one of them the user owns.

### A run proves what it did

A step that can be skipped silently will be, the first morning a run is short of time. So
every brief is bracketed by `run_integrity.py`: `--begin` runs the registry check, records
the run and reports tripwires — a cache whose newest event is more than three days old,
expected brief days with no brief, a previous run that failed or never finished — and
`--finish` checks the evidence each required step leaves (the watermarks and timestamps the
ingest, `--lead-touch`, `floor_check.py` and `market_sweep.py --record` write) and writes the brief's first line, the
**Preflight line**, itself. A step that cannot run is declared with `--skip` and a reason,
and the run is reported FAILED. Any tripwire or failure ends with a `NOTIFY:` line that the
run sends as a notification. The rule underneath: a brief that did less than a full run
must look different from one that did a full run, on its first line, and someone must be
told. The corollary for output: **a section that can legitimately be empty prints its
coverage when it is** — the news sweep's quiet morning is one line saying what was read and
searched, never nothing, because a silent section cannot be told apart from a broken one.

### Three states, not two

`replied` and `meeting_held` are nullable bools and mean **yes, no, and not determinable**.
Blank is a real answer: the object most orgs actually populate frequently has no direction field,
and `Re:` matches your own replies as readily as theirs.

Forcing an unknown to `false` manufactures a risk flag out of a logging gap. That is the same
class of error as a flag that never fires — a confident statement the data does not support —
and it is worse than saying nothing, because nobody audits a flag that looks plausible.

### Record which rung the evidence came from

Where evidence has a fallback chain, the rung is stored beside the value. Meetings are the
standard case: on the record in a processed transcript (`transcript`, the strongest — the person
is heard speaking in the room, which no calendar inference can match), linked to the opportunity
(strong), linked to the account and dated inside the deal's life (weaker), or recovered from
accepted-invitation email subjects (weakest). All four produce `meeting_held = yes`. They are not
the same claim, and a rep deciding whether to trust it deserves to know which they are looking at.

Transcript evidence lives in the meetings registry (`13-Meetings/meetings.csv`), and the contacts
build **folds it in from there on every run** rather than trusting rows previously written to the
contacts registry. That is a deliberate shape: the build is an upsert that recomputes derived
columns, so evidence held only in the rows it overwrites would silently revert. Evidence belongs
in a source the build reads; then no rebuild can lose it. The same registry deliberately does
NOT flip `meeting_held` to "no" for everyone else — two processed transcripts prove attendance
for their attendees without proving absence for anybody who wasn't in them.

The same applies to attribution. Activity that names a customer with two open deals is left
unattached and counted, not assigned to whichever deal looked likelier. A guess reported as a
fact is the one output this system must not produce.

## 8. Writing for the user

The person using this is selling for a living and reading your output between meetings.

- Lead with the answer. The three things that matter go at the top.
- Say what to do, not just what is true. "Acme has gone quiet for 12 days" is an observation;
  "Acme has gone quiet for 12 days — worth a check-in before Thursday's forecast call" is useful.
- Cite the file. When a claim comes from a record, name it so they can go look.
- Flag thin evidence. If a conclusion rests on one stale field, say so rather than laundering
  it into confident prose.
- Don't invent pipeline. If the data isn't there, say the data isn't there.

### Artifacts other people read

Chat output has an audience of one — the person who runs this folder. Rendered artifacts often do
not: a forecast dashboard goes to the sales team, a battlecard goes to reps, a one-pager goes to a
customer. Before rendering anything, ask who reads it, and write for them.

- **No internal plumbing on the page.** Record IDs (`OPP-`, `REN-`, `FCST-`), registry and file
  names, script names, schema fields, sync state, drift counts, "since the last brief this system
  produced". None of it means anything to the reader, and all of it makes the artifact read as tool
  output rather than as the thing it claims to be.
- **Absolute dates, not relative-to-this-system ones.** "Since Monday 17 August", never "since the
  last run".
- **Removing it from the page is not losing it.** It goes to the user in chat, and into the
  snapshot or record row the next run reads from.
- **Report, don't grade.** The bullet above — say what to do, not just what is true — is advice to
  the user about their own book. It does not license telling a team what their deals are worth or
  what to do about them in a document they all read. Verbatim is the default for anything a human
  already wrote; where a field is empty, say `(none recorded)` rather than filling it in.

## 8a. Money and currency

Amounts are bare numbers in the record's own currency; `currency` is a separate column, and orgs
with multi-currency CRMs will have mixed books. **Never sum the raw amount column across
currencies.** A €80K and a $120K deal do not make "200K" of anything.

That rule used to end there, which left every total in the system unbuildable on a mixed book. It
now has a second half: the folder converts, once, into one currency, and totals are built from the
converted column.

- **`base_currency:` in `00-Config/config.md`** is the currency every total is expressed in. There
  is no default. A folder that has not been told cannot convert, and guessing puts a number into a
  column meaning something nobody agreed to.
- **`00-Config/fx-rates`** holds dated rates, one row per currency per rate change per source.
  `rate_to_base` is a **multiplier**: amount × rate_to_base = amount in base. Most CRMs, Salesforce
  included, store the reciprocal, as do both public providers; `fx.py --pull` and `--fetch` invert
  it and keep the source's own figure verbatim in `source_rate` beside the convention it follows.
  Inverting it twice is the likeliest way to produce a confident wrong total.
- **Where rates come from is a separate question from which ones convert.** The table holds every
  source side by side — `CRM` from the CRM's currency setup, `API` from a public market feed via
  `fx.py --fetch`, `Manual` from a human. **`rate_source:` in config.md names the one that
  converts, and it defaults to `crm`**: totals that reconcile against the system of record are
  worth more than totals that are marginally more accurate and match nothing. Set it to `market`
  for a folder with no CRM, or one whose currency table nobody maintains.
- **The sources that are not converting are not decoration.** `fx.py --check` compares them and
  reports any gap past `rate_drift_threshold:` (default 2%). This is the only way anyone finds out
  that a CRM currency table last touched a year ago has been converting several percent out —
  silently, confidently, on every deal. It reports and never applies: which source is authoritative
  is a decision in config.md, not something a drift check gets to overrule. `rate_staleness_days:`
  (default 30) does the same job for age, and fires on every conversion rather than waiting to be
  asked, because a stale table converts exactly as confidently as a fresh one.
- **Only `--fetch` touches the network.** ECB reference rates by default, because it is the one
  free source with a historical endpoint, and history is what a system that freezes closed records
  needs — backfilling a settled quarter means asking what March was, not what today is. It covers
  around thirty currencies on business days; anything it does not publish falls back to a wider
  provider, and the mixed provenance is stated rather than hidden.
- **Each record carries `converted_*` beside its amount**, plus `fx_rate`, `fx_rate_date` and
  `converted_currency`, so any converted figure can be reconstructed without guessing which rate
  was in force. Opportunities, renewals, quotes and goals each declare what converts in an `fx`
  block in their schema.
- **Closed records freeze.** Once a deal is Closed Won or Closed Lost — or a renewal resolves, or a
  quote is sent, or a goal's period ends — the converted figure is computed once and never
  recomputed. Last quarter's attainment has to be the same number every time someone reads it. A
  record that is merely *late* does not freeze: a deal whose close date has passed while it is
  still open is live pipeline, and belongs in the forecast at today's rate, not at the rate of a
  date it failed to close on. The freeze is on state, not on the calendar. `fx.py --refreeze` is
  the one deliberate door back through it.
- **A conversion that cannot be done is blank, never zero.** No currency on the record, or no rate
  for it, and the converted column stays empty and gets reported by `fx.py --check`. A zero would
  pass silently through every sum and shrink the forecast — the exact failure this machinery
  exists to prevent.
- **Say the total is converted.** A blended figure that does not name its base currency, its rate
  date and what it was converted from is not readable, and the reader has no way to tell it from
  one that was never converted at all.

Quotes are the exception worth stating: only the total converts, for reporting. Line items,
discounts and subtotals stay in the currency the customer agreed to, because a converted discount
percentage is a number nobody quoted.

Run `fx.py --convert <project>` after any import, amount change or stage change, and before
building anything that adds up.

**A CRM's aggregate query is not a converted total.** In a multi-currency org, `SUM(Amount)` and
its relatives do not add the native amounts: the CRM converts each record first, at **its own**
rate table, and returns the sum in the corporate currency. Salesforce does this at the static
`CurrencyType` rates — a £95,115 deal came back as 118,893.75, which is neither the pounds nor the
folder's conversion of them. Add that figure to totals built from `converted_amount` and the page
quietly mixes two rate sets, and nothing on it looks wrong. So, from a CRM query, either select
the records and let `fx.py --convert` do the conversion, or group the aggregate by currency
(`GROUP BY CurrencyIsoCode`) and convert each native subtotal at the folder's rates. Never take an
ungrouped aggregate over a mixed book as a figure.

- **Money is printed in full, everywhere, with a symbol and thousands separators.** `$3,000,000`
  and `$240,570`, never `$3M` or `$240.6K`. These figures get read aloud and compared against
  numbers people already hold, and an abbreviation is a rounding nobody agreed to: `$1.2M` against
  `$1,165,674` is one number that reads as two.
- **Formatting belongs to the renderer, not the payload.** A skill that pre-formats some figures
  and passes others through produces a page where half the numbers are formatted and half are not —
  which is harder to spot, and worse, than none being formatted. Where a renderer takes a value that
  might be money, a numeric value is money and a string is printed as written; counts and
  percentages are passed as strings.

## 8b. Archiving — registries must not grow forever

Rows accumulate; a tasks file gains rows daily, and a registry with thousands of rows gets slow to
open and slower to style. Each schema carries an `archive` policy (closed states + age). Run:

```bash
python3 "$S"/csvguard.py --archive <project> [--dry-run]
```

Rows move to `99-Archive/<registry>-<year>` in the same schema and styling — still openable, still
queryable. **Open items never archive regardless of age.** Quote lines follow their quote. A good
cadence: monthly for tasks, quarterly for the rest; the weekly brief may suggest it when a registry
is getting heavy. Derived stats (competitor win rates, partner totals) should be computed across
live + archive where history matters — say when a number excludes archived years.

## 8c. Shared drives and multiple users

The folder can live on OneDrive/SharePoint/Drive and be shared, with guardrails — this makes
sharing *safe*, not *simultaneous*. It's a small team taking turns cleanly, not Google Sheets.

- **Write leases.** Every registry write acquires `.sales-system/locks/<file>.lock`. A locked file
  produces "locked by dana@laptop-2, retry shortly" instead of silent last-writer-wins. Stale locks
  (10 min) are stolen automatically — and where the mount refuses to unlink the lock file (some
  bridges and network shares permit writing a file but not deleting it), the lease is taken over by
  overwriting it in place, and a clean release marks the file released rather than leaving a
  fresh-looking lock behind. Without that fallback one crashed write locks a registry permanently
  and no amount of waiting clears it.
- **Excel-open detection.** A `~$` file next to a workbook means someone has it open in Excel;
  writes refuse rather than racing a live session.
- **Sync-conflict copies.** `--check-all` finds `-Copy` / `(1)` / "conflicted copy" forks of
  registries and demands a merge — nothing reads a fork, so edits in one are otherwise lost.
- **The activity cache lives in the folder** (`.sales-system/cache/`), since 2026-09-04. It was
  per-machine temp before that, which was fine on a laptop and fatal in a sandbox whose temp
  directory is discarded with the session — every scheduled brief started empty and drafted
  nothing. Two users ingesting into one cache is safe: ingest merges and dedups by event
  identity, so the result is the union of their evidence. Still cheap to rebuild via
  `activity_sync.py --rebuild` if it ever looks wrong.
- **Quotes that were sent are immutable.** `quote.py --freeze-check <project>` recomputes every
  Sent/Accepted quote from its lines and flags mismatches. Changes go in a new version, never an
  edit.

## 8d. Fresh installs and template distribution

`make_template.py <project>` packages the generic layer (scripts, schemas, CONVENTIONS, VERSION —
no profile, no brand, no data) into `sales-system-template.zip`. Setting up a new project means
unpacking that zip into `<project>/.sales-system/` and running configure-project — **never**
regenerating the scripts from memory, which produces something subtly different every time. The
zip is safe to share outside the company.

### Upgrading a folder that already exists

Updating the plugin brings every script and skill forward everywhere at once. What it can't do
is reconcile a folder's **schemas**, because the user is allowed to edit those. That's the
`update-system` skill's job:

```bash
R=$(python3 "<project>/.sales-system/find_scripts.py" --plugin-root) || exit 1
python3 "$R/skills/update-system/scripts/upgrade.py" --check <project>
python3 "$R/skills/update-system/scripts/upgrade.py" --apply <project>
```

The upgrader lives in the skill rather than in this layer, so there is only ever one copy of
it and it always agrees with the skills it ships beside.

Each schema is classified before anything is written:

| | Meaning |
|---|---|
| `ADD` | Not installed yet |
| `SAME` | Already identical, or reconciled by an earlier upgrade with neither side moving since |
| `UPDATE` | Byte-identical to what was published at install, so replacing it loses nothing |
| `MERGE` | An edited schema. New columns arrive; the user's columns, extra enum values and ownership choices stay |
| | — unless the new schema's `corrections` block names a key. That is for the case where what a folder holds was never a choice, it was a defect the template shipped; preserving it forever means the fix never reaches the folders that need it. Corrections are announced in the upgrade output, never silent. |
| `KEEP` | An edited script or document. Left alone, with the new version written alongside as `<name>.new` |

That distinction rests on `MANIFEST.json`, a hash per shipped file written at package time, plus
`manifests/<version>.json` for every past release — so a folder installed before manifests existed
still has a baseline and doesn't have to assume the worst about every file. The manifest records
both what the template published and what the folder actually holds, which is what makes a second
run a clean no-op rather than re-reporting the same merge forever.

Never touched: `crm-profile/`, `brand.json`, `backups/`, `cache/`, `locks/`, and every registry,
note and brief. What's about to be replaced is copied to
`backups/upgrade-<from>-to-<to>-<stamp>/` first, and `csvguard --check-all` runs afterwards so
new schema columns reach the existing registries.

**A file reported as `KEEP` means the folder is still running the user's version of it.** Say so.
Silently leaving someone on an old file while reporting a successful upgrade is the same class
of mistake as a silent revert.

**Split setup.** Where the skills run in one environment and reach the folder through a
shell on another machine, the plugin is not where the scripts must run, so the folder carries
a **device copy**: `.sales-system/scripts/` plus `CONVENTIONS.md`, installed and refreshed by
`upgrade.py --apply --device-copy`, with `scripts/DEVICE-COPY.json` recording the plugin
version and a hash per file. `find_scripts.py` verifies those hashes and the folder's
template version on every run and resolves to a verified copy silently; it warns only about a
copy it cannot verify. A device copy is never "leftover": `--prune-scripts` leaves it unless
`--drop-device-copy` is passed.

Folders set up before scripts moved into the plugin still contain `.sales-system/scripts/`,
with no `DEVICE-COPY.json`. Nothing reads them. `--check` reports them and `--prune-scripts` retires them to `backups/` —
opt-in, because it's a deletion inside someone's folder. Leaving a stale `csvguard.py` next to
live registries is an invitation to run last month's guard against this month's data.

`csvguard --check-all` prints a one-line note whenever a folder's layer is older than the
plugin's. Every skill runs that before touching data, which is how the warning reaches all of
them without thirteen preambles having to remember to ask. It never blocks: a folder that's
behind still works.

## 9. When configuration is missing

If `00-Config/config.md` doesn't exist, the project hasn't been set up. Don't improvise a
folder structure — run the `configure-project` skill instead. Half-configured projects are
worse than unconfigured ones because they look finished.

### Missing configuration is not an invitation to infer it

The general rule: **when a decision was never recorded, the answer is to ask, not to work it out.**
A skill that derives a missing setting from whatever is to hand and then writes it into the folder
has converted a guess into a durable fact, and the folder gives no sign of which is which.

`02-Context/Messaging/standing-profile.md` is the sharpest case, and the one that taught this. It
records what the organisation may credibly speak about publicly. Absent it, the content half of
`demand-gen` **stops** rather than assessing standing from the website, the product list or
document titles — because surface signals systematically under-represent what an organisation
knows. Research is titled for its subject rather than its platform; capability is not always
marketed. A company can hold half its evidence on a topic its titles never name.

The cost is asymmetric, which is why this is a rule rather than a preference. A wrong inclusion
produces one bad post somebody notices. A wrong **exclusion** suppresses a category of content
permanently and silently, because nobody audits the things that were never suggested.

The same reasoning applies to `base_currency` (§8a), to `brief_content`, and to the CRM field
mapping: say what's missing, name the skill that captures it, and produce nothing that depends on
it. `Asserted` is the marker for a value the user stated but the folder could not verify — allowed,
because they know things the folder does not, and marked rather than silently promoted.
