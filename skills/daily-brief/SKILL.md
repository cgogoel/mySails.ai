---
name: "daily-brief"
description: "Produce the morning brief focused on today's execution — tasks due, the emails and calls owed on specific leads and opportunities, and every meeting today with who is attending, what their role likely wants, background research on the account, relevant competitor and market context, and an offer to build tailored content for the meeting. Enforces the follow-up guarantee where it is enabled — no open deal the user owns goes past the window without an outbound touch — by drafting and staging every follow-up it raises, burning down any backlog at the cap. Reads every email thread since the last brief on the user's deals and leads, and the CRM's activity on both — colleagues' logged calls and cadence sends on the user's leads included — and catches the records up — notes for every deal and lead touched, a lead moved to engaged — proposes a next step for every deal or lead the user wrote to or heard from, one diff per record, and pauses for the user's edit on any close date, amount, stage or negative sentiment a thread implies. Never calls a staged draft unsent without first searching sent mail for the recipient. Lists every task due and overdue by name, closes the ones email, calendar and CRM activity show are already done, and offers to complete the ones the system can finish itself — waiting for approval before it acts. Also runs a required news sweep: newsletters from every Gmail category, and searches on competitors, customers, prospects and watched market themes. Use when the user asks for their daily brief, morning brief, what's on their plate today, what they should focus on, what they missed, who they need to follow up with, what they missed overnight, what tasks are due or overdue, or asks to prep or start their day. Also use when setting the brief to run each morning."
---

# Daily Brief

The daily brief answers one question: **what do I need to do today, and am I ready for it.**

It is not a status report. Trends, aggregate market movement and competitor positioning belong in
the weekly; pipeline against quota belongs in the forecast. Everything here should be actionable
before this evening, and the test is whether someone could work the whole day from it.

The one piece of market content that does belong is the news sweep in Step 6 — news that names a
customer, a prospect or a competitor, or moves a market theme the user watches, tight enough to act
on this week. The line is **named news in, general commentary out**: a breach at a prospect or a
competitor's federal award is the daily's; an industry trend piece is the weekly's. Step 6 is
required — it runs every brief, is evidenced like the ingest, and prints a coverage line even on a
quiet morning.

The bar: after reading, they know what to do first, and they walk into every meeting prepared.

## The run is bracketed — begin, then finish

Every brief, scheduled or asked for, opens with `run_integrity.py --begin` and closes with
`run_integrity.py --finish`. Nothing between them is optional, and the bracket is what makes
that true rather than merely stated: for a month in one live folder the scheduled brief wrote
"ingest not run" in its run notes nearly every morning, the 30-day floor went unmeasured, four
weekday briefs never appeared, and nothing noticed — because a skipped step cost the run
nothing. Now it costs the first line of the brief and a notification.

```bash
python3 "$S/run_integrity.py" --begin <project>       # FIRST scripted step, after resolving $S
# ... Steps 8–10 below, floor_check.py, Step 6 (market_sweep.py --plan / --record),
#     then the brief file is written ...
python3 "$S/run_integrity.py" --finish <project> --brief 09-Briefs/Daily/<date>-daily-brief.md
```

- `--begin` runs the registry check itself (Step 8), records the run, and prints **tripwires**:
  a cache whose newest event is more than 3 days old, weekday briefs missing since the last
  one, a previous run that failed or never finished. Each is a `TRIPWIRE:` line; say them at
  the top of the brief. A missing day is reported by the first run that sees it and not
  again. It also prints every `NEEDS YOU` row; name each one in the brief, not a count.
- `--finish` checks the **evidence** each required step leaves — the watermarks and timestamps
  the ingest, `--lead-touch` and `floor_check.py` write — not the run's account of itself, and
  writes the **Preflight line** as the brief's first line. Do not write your own Preflight
  line, edit the script's, or soften it in the prose below it. Run it after the brief file
  exists; run it again if you rewrite the file. Besides a step that did not run, it fails:
  - a mail day with sent mail and **nothing received**, or a day with no received or no sent
    query at all (re-run that day's query, below);
  - CRM activity where a fifth or more of the read sits on **records not in the registry**
    (import them and re-ingest, below);
  - floor breaches with **no follow-up draft staged** this run (a file written in
    `01-Tasks/Drafts/` after `--begin`). A run that stages none on purpose declares
    `--skip --step drafts --reason "…"`, and the run reports FAILED, which is honest;
  - **no news sweep record** written after `--begin` (`market_sweep.py --record`), or a record
    that left planned searches undone. From 10/29 to 11/16 one folder's brief carried no news at
    all — the sweep was the one section with no evidence check, and a missing section looked
    exactly like a quiet morning.
- **Numbers in the prose come from the Preflight line.** If the body says "1 inbound thread"
  and the line says "0 in", one of them is wrong and the brief reads as both. Quote the line's
  counts; add only what it cannot know.
- A required step that genuinely cannot run — connector missing, query refused after a retry —
  is declared with `--skip <project> --step gmail|calendar|crm|lead_touch|floor|drafts|market_sweep --reason "…"`.
  The run is then reported FAILED, with the reason, which is the honest result. A skip is
  not a way to make the line come out green, and nothing is ever skipped for time: the
  ingest is cheaper than the brief, and a brief without it is the wrong document.
- **`NOTIFY:` is an instruction.** Whenever `--begin` trips or `--finish` exits 3, its last line
  is `NOTIFY: <text>`. Send that text as a push notification (the `PushNotification` tool where
  the host has it) before ending the run. An unattended run whose failure reaches nobody is the
  defect this whole section exists to remove.

Required steps default to registries, mail, calendar, CRM (when the profile names one), lead
clocks, the floor, the follow-up drafts and the news sweep; `preflight_required:` in config.md
overrides the list for a folder that genuinely has no calendar or no CRM. The news sweep is not
governed by that list but by its own key, `news_sweep_required:` (default `true`), so an override
written before the sweep was a step cannot drop it by omission. `--begin` also trips when an
account is twice its search cadence behind — the sweep's budget is too small for the book (Step 6).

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
   release — run `update-system`. **A zero exit is a go, whatever stderr says**: a warning is
   something to report in one line, never a reason to skip the scripted steps.

   **Split setup — the folder is on another machine.** When the folder is reached through a
   shell on the user's computer (a device or remote shell tool) rather than the filesystem your
   own shell sees, the plugin you are running from is *not* on that machine, so every script
   command runs **through that shell, from the folder**, against the folder's **device copy**
   of the scripts (`.sales-system/scripts/` with `DEVICE-COPY.json`, installed by
   `update-system --device-copy`). `find_scripts.py` verifies the copy's hashes and resolves
   to it silently; that is the normal answer, not a fallback. If it warns that the in-folder
   scripts are *unverified* — no marker, an edited file, a version behind the folder — say so
   in one line, carry on with them (they are what the folder has), and put `update-system`
   in the brief's queue. Do not try to copy the folder's data to where the plugin is: it is
   the user's data, and a run in September that tried was rightly refused.
2. Read `$S/../CONVENTIONS.md`.
3. Read `00-Config/config.md` — `scope`, `default_automation`, and **`brief_content`**, which
   records what this user wants in daily versus weekly. Honour it; the split below is the default,
   not a rule. And `approval_style` — `prompts` (the default, and what a missing key means) or
   `numbered` — which decides how Step 5 asks. Also `followup_baseline` / `followup_backlog_at_enable` and their lead twins
   `lead_followup_baseline` / `lead_followup_backlog_at_enable`, which Step 3 needs where the
   *Follow-up guarantee* and *Lead contact guarantee* rules are enabled.
4. Read `00-Config/connections.md` so you don't retry tools that aren't there.
5. Read `.sales-system/crm-profile/field-map.json` for activity query bounds and noise filters.
6. Read `01-Tasks/task-rules.csv` — it decides what may be offered for completion in Step 5 and
   what may not. A missing rules file is not permission: with no rules, nothing is offered as
   `auto` and the queue holds only drafts already sitting at `Awaiting Approval`.
7. Read `03-Market/watchlist` for the Step 6 sweep — which newsletters are sources, and which
   themes are watched — and the `news_sweep_*` keys in config.md. No watchlist means no
   newsletter or theme sweep; competitor, customer and prospect searches still run from their
   registries.
8. Repair the registries — `run_integrity.py --begin` has already run this and printed the
   result; run it again only after a fix:

```bash
python3 "$S/csvguard.py" --check-all <project>
```

9. **Check whether anything moved in the CRM overnight** — for `opportunities` and `leads`:

```bash
python3 "$S/csvguard.py" --sync-query <project> --registry opportunities
# run that query through the CRM connector, write the result to snapshot.json
python3 "$S/csvguard.py" --verify-sync <project> \
    --registry opportunities --crm-json snapshot.json
```

Anything it reports goes at the top of the brief, with the automatic actions. Out-of-band
CRM changes are news: a deal reassigned, a stage moved by someone else, a close date pulled
in. They're also the changes least likely to reach the user any other way, which is the whole
argument for putting them in a brief rather than waiting for them to be noticed.

Keep it proportionate. Two drifted rows is a line; forty is the headline. If the check can't
run, don't stall the brief — note it in one line and carry on.

10. **Read the mail, all of it, then refresh the touch dates** the follow-up rules read. This
    runs on every brief, scheduled or not, and it is not a question for the user or a step to skip
    because the cache looks current. The read is **exhaustive over the window, both directions**:

    - **Received and sent, whole window.** Two queries against the connected mailbox — everything
      received (wherever it was filed — not just what is still in the inbox) and everything sent since the last brief (capped at seven days; 90 days when the
      cache cannot be trusted, below). Page through **every** result until the connector reports
      no more; a first page is not the window. Where the connector searches by query, that is
      `-in:sent after:<since>` and `in:sent after:<since>` (or the equivalent), not a search per
      account, per deal, or per contact — a targeted search finds only what you already knew to
      look for, and the first live mornings missed sent follow-ups and replies on threads whose
      subject named nothing tracked for exactly that reason. Include threads that look
      irrelevant; attribution is the ingest's job, not the fetch's.
    - **Every message becomes an event — through `ingest_gmail.py`, not hand-built JSON.**
      Save what the connector returned, one entry per query with the day it was bounded to
      (`{"days": [{"date", "folder": "sent"|"received", "response"}]}`, plus any `get_thread`
      results under `"threads"`), and run `ingest_gmail.py` over it with the window that was
      actually read. It derives date, direction and counterpart, drops internal-only mail,
      flags empty and saturated days, stamps the window as the watermark, and ingests.
      Matching to deals is the ingest's job — a person on the deal, then a lead's own
      address, then a domain that names exactly one open deal (from `opportunity-contacts`
      and `00-Config/opp-domains.csv`) — so do not attach `opp_id`s yourself. Where the
      connector is the mail tool described under *Mailbox connector notes* below, the window
      is read **one day at a time**. Then the calendar, then the CRM:
    - **CRM activity, whole window, deals AND leads — the read is prescribed.** Run
      `activity_sync.py --plan <project>` and execute exactly the read it prints: every activity
      record linked to an open opportunity *or to a lead in the registry*, bounded by the window
      and by the profile's query rules, paged to exhaustion. For Salesforce that is **four
      queries** — Task and Event, each once for deal links and once for lead links — because
      Salesforce rejects a semi-join inside `OR`; the plan before 0.15.0 printed the `OR` form,
      and a run that executed it got `MALFORMED_QUERY` and no CRM evidence at all. Run all four,
      merge them into one payload. Not a search per account, and not
      "the deals only": the lead link is the half that was recorded in the profile for a month
      and never read, and it is the only place a colleague's work on the user's leads exists — a
      handed-over lead whose previous owner sent six cadence emails reads as *never touched*
      without it. Map each record to an event the way the plan's kind guide says (call, meeting,
      email with direction only where the CRM states it, else `email`; a cadence send is `out`;
      the profile's noise dropped), tag it with the CRM's own ids (`opp_crm_id` from the deal
      link, `lead_crm_id` from the lead link — the ingest resolves them through `crm_id`, so no
      mapping is built by hand), carry the owner's name as `by` and the record id as `crm_id`,
      and hand the lot back as **one payload with `"source": "crm"`**. The owner clause — the
      user's id under `own` scope, `team.csv`'s ids under `team`, the same way every registry
      pull is scoped — goes on the *lead and deal* sub-selects, never on the activity: a
      colleague's call on your lead has their owner id, and it is exactly what this read is
      for. On a big book or a first 90-day read, a connector that times out is sliced by date
      (the plan says how), each slice ingested as it lands, and the brief says which slices
      ran; a partial read reported is honest, a partial read presented as whole is not.
      **Records the registry doesn't have yet.** The ingest prints `NOT IN REGISTRY:` with the
      CRM ids of deals and leads that have activity but no row — records someone created in
      the CRM since the last import. On 2026-10-29 that was 21 of 62 activities, including
      three leads the user had written to that morning, and the brief
      called them "mostly ids not in the registry" and moved on. Their activity is not lost
      to the CRM, only to the folder, and the fix is in reach of the run: fetch exactly those
      ids through the CRM connector (`WHERE Id IN (…)`, the registry's usual field set), add
      them as rows the way `lead-tracking` / `opportunity-tracking` import does (a folder
      write, `sync_status = synced`, nothing pushed), then re-run `--ingest` on the **same**
      CRM payload; dedup makes the second pass free. Say in one line which records were
      added. A record outside the user's scope (another rep's lead) is still imported, since
      the brief needs to know it exists, and is named rather than worked.
      The profile has no `activity` block and the CRM's dialect declares no defaults → the plan
      says so and exits 1; the brief then says in one line that lead and colleague activity is
      unreadable until `configure-project` fills the block, and does not pretend otherwise.

```bash
python3 "$S/activity_sync.py" --status <project> --json                     # window + full-window flags
python3 "$S/ingest_gmail.py" <project> --input mail-read.json \
        --since <first day read> --until <day after the last day read>     # gmail
python3 "$S/activity_sync.py" --ingest <project> --input calendar.json      # calendar, with "window"
python3 "$S/activity_sync.py" --plan <project>                              # prints the CRM reads
# ... run every read it prints through the CRM connector, merge into crm-activity.json ...
python3 "$S/activity_sync.py" --ingest <project> --input crm-activity.json  # source "crm", with "window"
python3 "$S/activity_sync.py" --lead-touch <project>
python3 "$S/floor_check.py" <project>                                       # Step 3's numbers
```

    Every payload carries `"window": {"since": …, "until": …}` (until exclusive) for the span
    actually read: that is the source's watermark. Without it the watermark is "today", and a
    run that read one day of a five-day gap told the next run there was nothing left to fetch.

    **The window is continuous.** It starts **on** the source's last watermark day (`--begin`
    prints it), not "yesterday" and not the day after — the last read may have ended partway
    through that day, and dedup makes the overlap free. A run that fires late, or after a gap
    of missed days, reads the whole gap. `--finish` fails a mail read that starts after the
    watermark.
    The seven-day cap above bounds Step 1a's *thread reading*, not the ingest: the ingest
    covers the whole gap, day by day, up to 90 days. A month-long gap is ~40 working-day
    queries, which is cheaper than a month of briefs built on stale clocks.

    - **Say what was read.** The Preflight line `--finish` writes carries the counts; the
      run notes add only what it cannot know. The shape: "read 212 inbox and 87 sent messages since Tue 2 Sep; 41
      attributed to 19 deals and 6 leads, 258 unmatched. CRM: 63 activities, 40 on 17 deals, 19
      on 11 leads (8 of them colleagues'), 4 unlinked." A brief that read nothing must say it
      read nothing and why — connector missing, query refused — never imply the clocks were
      refreshed. Zero sent messages over a window in which the user was working is a signal the
      sent query failed, not that they sent nothing; say so. The same goes for the CRM line: a
      CRM that auto-captures email and returned zero activities over a working week is a failed
      read, and `--status` reporting `crm_activity_synced: false` after this step means the CRM
      payload never went in — say which.

    **Check `--status` first, and force a full window when the cache cannot be trusted.** Run
    `activity_sync.py --status <project> --json`; if `needs_full_window` is true, or most of the
    owned book has no events at all, ingest **90 days** from every connected
    source — mail, calendar, CRM activity — rather than the incremental window, then run
    `--lead-touch`. If only `needs_crm_full_window` is true — mail and calendar are current but
    the CRM activity read has never been ingested, which was every folder's state before this
    release — the *CRM* read alone takes the 90-day window (`--plan` already sizes it that way
    on a first ingest) while mail and calendar stay incremental. This is not optional and not a
    question for the user: an empty cache makes every deal and lead read as never touched, and
    a brief that responds by drafting nothing has failed silently in exactly the way the
    follow-up rules exist to prevent. Say in one line that the full ingest ran and how many
    events it found — and, on the first CRM ingest, how many leads gained a touch date they did
    not have, because that number is the correction to every previous brief's "no touch on
    record" count.

    The same read feeds three later steps, so it is done once here and reused: Step 1's
    sent-mail check on staged drafts (the per-address search there confirms against the mailbox;
    the sent set read here is what makes a miss visible), Step 1a's thread reads, and Step 3's
    replies-owed list. None of those may substitute their own narrower search for this read.

### Mailbox connector notes

Observed against the Gmail connector in live runs and re-checked on 2026-10-29. They are the
reason the read is per day, and they are not obvious from the tool's description:

- **Thread search returns no message dates** — in `THREAD_VIEW_MINIMAL` or
  `THREAD_VIEW_METADATA_ONLY` — and previews only the five *oldest* messages of each thread.
  So the only trustworthy date for a search hit is the day its query was bounded to:
  `after:YYYY/MM/DD before:<next day>`. `get_thread` (`METADATA_ONLY`) does return a real date
  per message; use it where an exact date matters (a backfill read by week, a draft check).
- **Message and thread ids are not a clock.** Results do not come back in date order, and an
  id says nothing reliable about when a message was sent.
- **No page token is returned**, whatever `resultCountEstimate` says. The only way to read
  everything is a window that fits in one page: one day, `pageSize` 50. A day that returns
  exactly 50 is *saturated* — split it (`category:` tabs, or `after:`/`before:` with epoch
  seconds) rather than trusting it. `ingest_gmail.py` flags it.
- **An empty result `{}` is sometimes wrong.** Single-day queries have returned `{}` for days
  that had mail. Re-run any weekday that came back empty in both folders once before
  believing it; `ingest_gmail.py` lists them as *suspect* until passed `--confirm-empty`.
- **Don't exclude your own domain in the query.** `-to:<own domain>` drops whole threads that
  had any internal recipient, which is most customer threads with a colleague on cc. Read
  everything; the script drops internal-only mail itself.
- **A day with sent mail and nothing received is suspect.** On 2026-10-29 a run read 9
  outbound and 0 inbound and its Preflight said OK; the mailbox held three customer replies
  that day from three accounts. `ingest_gmail.py` now lists such days as
  `one_sided_days` and `--finish` fails them. Re-run that day's received query once; if it is
  still empty of outside senders, pass the day to `--confirm-empty`.
- **Your other addresses and your colleagues' other domains.** A renamed company keeps the
  old domain in live use: colleagues cc'd from it read as customers, and mail sent from the
  user's old address reads as inbound. Set `owner_aliases:` (the user's other addresses) and
  `internal_domains:` (colleagues' domains beyond the owner's) in `00-Config/config.md`,
  comma-separated. `configure-project` should ask; a brief that sees the user's own name on
  another domain proposes the setting in one line.
- **Received mail is not the inbox.** Per day, two queries: `in:sent` and
  `-in:sent -category:promotions -category:social` (folder `received`). Never `in:inbox`: a
  user who archives — or whose filters skip the inbox — keeps most customer replies outside
  it. Checked 2026-10-29 in a live mailbox: one thread in the inbox for the day, internal;
  the customer replies that day (five accounts) were all archived. Every brief before 0.15.0
  read `in:inbox`, which is why inbound counts — and every Heating/Warm score, which gates on
  inbound — ran low.

A brief built on a different mailbox connector follows the same rules wherever that
connector shares the limitation, and says in the read line which it used.

Briefs are written to `09-Briefs/Daily/YYYY-MM-DD-daily-brief.md`.

---

## Step 1: Close what's already done

Before showing anyone their list, sweep for evidence that items are finished. A brief that nags
about completed work gets ignored within a week, and then so does everything in it.

Check all three sources per `CONVENTIONS.md` — email for what they sent, calendar for what
happened, **CRM activity for what colleagues did**. That third one is the only source that shows
someone else's work: a call another rep logged, a next step a manager updated.

Bound every activity query per the profile, and filter auto-captured noise. Where the CRM records
who made a change, say so — "Dana updated the next step on Acme yesterday" is often the most useful
line in the brief.

**Every staged draft gets checked against sent mail before it is called unsent.** For each task
at `Awaiting Approval` with a `draft_path`, search the user's sent mail by the draft's recipient
address, from the task's `created_date` forward, and read the thread. People send from their mail
client without coming back to the queue, and a brief that then re-offers the draft — or, worse,
counts the deal as still untouched — has contradicted the one thing the user knows they did. A
sent message to that address on or after the draft date closes the task: `status = Done`,
`completed_how = user-sent`, `completion_evidence` carrying the recipient, subject and sent
time; it is an outbound touch for Step 3's clocks; and it earns a line under *Did automatically*
("you sent the Acme follow-up yourself on the 3rd — closed it"). No match means the draft is
still waiting and may be offered. A search that could not run — connector down, address missing
from the draft — is neither: say so beside the item, and offer it marked *unverified* rather than
asserting it is unsent.

Be conservative, and give ambiguity somewhere to go. Evidence strong enough to be sure closes the
task silently and earns one line in the summary. Evidence that is suggestive but not conclusive — a
sent email to the right domain but the wrong person, a meeting that happened under a different
title — does **not** close the task, and does not evaporate either: it goes to the approval queue in
Step 5 as a *looks done, confirm?* item with the evidence and its date named. A false close hides
real work; a task left silently open because the evidence was only 80% is how the list fills with
rows the user finished last week.

---

## Step 1a: What yesterday's email changed on the records

Step 10 of the setup ingested the email traffic since the last brief. Step 1 used it to close
tasks. This step uses it for what a rep would otherwise type in by hand at the end of the day and
usually does not: **the record catches up with the conversation.** Every open opportunity and
every lead the user owns that had email traffic in the window gets read — the thread, not just
the event — and updated, on two tiers that differ in exactly one way: whether the write waits — plus one
proposal that is made for every touched record, whether or not the thread says anything about it:
the next step.

The window is *since the last daily brief*, capped at seven days, not "yesterday": a brief that
was skipped on Tuesday must not lose Monday's traffic. Bound the mail query per the profile and
drop the auto-captured noise, auto-replies and bounces the same way Step 1 does.

**What to extract from each thread**, the way `meeting-notes` extracts from a transcript: the
current state in one or two sentences; a next step and its date where the thread states one;
commitments in either direction; any close date, amount, or stage the thread implies; competitor
mentions; and a sentiment reading, evidence-gated — `Negative` only with the line that supports
it, `Neutral` or `Unclear` when that is the truth. A thread that changes nothing produces nothing.

### Tier 1 — applied, then reported

Writes that catch the record up without deciding anything the person would want to decide:

- **Notes.** Append a dated entry to the deal's notes file (`07-Opportunities/Accounts/<Account>/
  OPP-nnnn-notes.md`) or the lead's, with the thread's subject and the one-line state. Append,
  never rewrite — the notes file is a log.
- **The lead's notes file is not optional, and it is created when it is missing.** The lead's
  file is `06-Leads/Notes/LEAD-nnnn-<first>-<last>.md`, frontmatter per `CONVENTIONS.md` §6
  (`id`, `type: lead`, `company`, `updated`), one `## YYYY-MM-DD` entry per touch. A brief that
  writes three deal notes and no lead notes on a morning it ingested lead events has done
  half the job — that was the live state for a month: lead events in the cache, `06-Leads/
  Notes/` empty. **Every lead with activity in the window gets its dated line**, whichever
  source saw it: the user's own thread, and equally a colleague's CRM-logged call or cadence
  send ("09/08 — Cortney Lee logged a call: left voicemail", from the `by` on the event). The
  colleague's line is the record the user reads before deciding whether to pick up that
  thread, and it exists nowhere else in the folder.
- **On a lead**: status to the org's *engaged* value when the person replied and the lead sits in
  *new* or *working*; `last_inbound_date` is already written by `--lead-touch`, and
  `last_outbound_by` with it — a colleague's touch resets the clock, and the name says whose.
- **Commitments** into `13-Meetings/commitments` where that module is on, either direction, with
  the source set to the thread.
- **Competitor mentions** routed to `competitor-tracking` as it already expects them.

All of these are folder writes with `sync_status = pending-push`. **Nothing here reaches the CRM
on its own**: the brief offers "push *N* record updates to the CRM" as **one** numbered item in the
Step 5 queue, and §7 governs the push — field-by-field diff, explicit yes. Everything Tier 1 did is
listed under *Did automatically* at the top of the brief, **per deal and per lead**, one line
each, so the user never learns about a changed record by finding it. "No record changes from
email" is only true when no deal *and no lead* had traffic; a morning that ingested two lead
events and printed that line has contradicted itself.

`next_step` is not on this list. It used to be — applied where the thread stated one plainly —
and the first live morning showed why that is the wrong tier: a record that was written to or
replied to has a different next step than it had yesterday whether or not anyone wrote it down,
and the ones nobody wrote down are exactly the ones that go stale. It is proposed instead, every
time, below.

### The next step — proposed for every touched record, one diff each

**Every outbound the user sent and every customer reply since the last brief produces a proposed
`next_step` in the Step 5 queue, one diff per record.** Not "where the thread states one" — every
record with traffic. The step is what changed when the mail went out or came back, and it is the
field the forecast prints verbatim, so a stale one is a visible error and a blank one is worse.

Build the proposal from the thread the way a rep would after reading it: where the thread states
a step in words ("send the revised SOW by Friday"), propose that, with its date; where it does not,
propose the step that follows from what was said — a reply owed, a meeting to book, a document
promised — and say it is inferred, not quoted. The item shows the record's current `next_step` and
`next_step_date` against the proposed pair and the line from the thread that led to it. The user
approves as proposed, edits, or declines in the prompt; until then the record holds its current value.

Three things that do not exempt a record, because each one already caused a missed proposal:

- **It was pushed to the CRM earlier.** A push — yesterday's, this morning's, one from another
  skill — says the record was written, not that its next step still stands. A record that had
  traffic in the window gets a diff whether or not `sync_status` says `synced`.
- **A Tier 1 write or an earlier proposal already touched it.** A next step approved from
  Tuesday's thread does not survive Wednesday's reply. New traffic, new diff.
- **The current value looks fine.** If the proposal is the same as the current value, the diff
  says so in one line and asks nothing — but it still appears, so the user can see the record was
  read. What must never happen is the record being silently skipped on the system's own judgement
  that nothing changed.

One diff per record, not per thread: several threads on the same deal fold into one proposal
carrying the latest state. A declined proposal is noted in the notes file as "next step proposed
from email, declined" so the same traffic does not re-propose it; the next outbound or reply
re-opens it, since it is new evidence.

### Tier 2 — paused for the user's edit

Four things a thread can imply that the system must not apply on its own reading, because each
one moves the forecast or a relationship and each is easy to misread from prose:

| Signal | Why it waits |
|---|---|
| **Close date** | "We'll pick this up next quarter" is a slip, a pause, or a polite no, and only the person knows which |
| **Amount** | "We're thinking 150 seats now, not 250" changes the number the forecast runs on; the quote may not agree |
| **Stage** | The third forecast input. A backward move triggers an approval flow in some orgs |
| **Negative sentiment** | Evidence-gated: the quote is required. What to *do* about it is the rep's call |

Each becomes an **edit before applying** item in the Step 5 queue, showing the record's current
value against the proposed one, the line from the thread that implies it, and the thread date.
The user approves as proposed, edits the value, or declines — in the prompt. Until they do, the record
holds its current value and the item holds the proposal; a proposal never expires silently, it
re-appears tomorrow marked *still waiting*. A declined proposal is recorded in the notes file as
"proposed from email, declined", so the same thread does not propose it again.

Negative sentiment carries no field of its own on the deal row; the item offers what follows from
it — a `health` change, a risk flag, a task — with the quote, and the user picks.

### The rule that governs it

*Update records from email* in `task-rules`, `auto` for Tier 1, and it is the one place `auto` is
the shipped default, because Tier 1 writes only to the folder and every write is a dated append
or a field the thread states in words. It respects the ordinary fences: nothing under `team`
scope on a colleague's record unless asked (their traffic is reported, not written); nothing on a
record whose thread is with someone `contactable = no`. Flip it to `review` and every Tier 1
write joins the queue instead; flip it to `manual` and the step only reports. Tier 2 is not
configurable downward — it is `review` by construction.

The matching of a thread to a record is the ingest's attribution — deal by account, lead by the
person's address — and where a thread matches nothing it is not updated and not invented. Say
how many threads went unmatched; a large number is the account-name mismatch the ingest warns
about, and it is fixable.

---

## Step 2: Today's meetings, with real preparation

This is the heart of the brief and where most of the effort belongs. For each meeting today:

**Who's attending.** Pull from the invite, then enrich. For each external attendee: name, title, and
— this is the useful part — **what someone in that role is typically measured on**, so the user can
aim at it. A CISO is judged on risk reduction and audit outcomes; a DevOps lead on pipeline velocity
and not being the bottleneck; a procurement lead on terms and precedent. Say what they likely want
from this meeting, not just who they are.

Flag anyone new to the deal. A first-time attendee usually means either the deal is widening — good
— or the champion has brought a sceptic. Either way the user should know before walking in.

**Where the deal stands.** From `07-Opportunities/`: stage, amount, close date, last real contact,
close-plan gaps, engagement trend. Two or three sentences, not a data dump. If the deal has slipped
twice or is single-threaded, that belongs here.

**What happened last time.** If the Meeting Notes module is on, pull the account's most recent
note from `13-Meetings/` — the summary, the outcome, the sentiment with its evidence, and the
agreed agenda for this meeting — and
**open commitments in both directions** from the commitments registry. Lead with anything we
promised and haven't done: walking in unaware of your own unmet commitment is the avoidable version
of a bad meeting. A customer commitment now overdue is worth a line too — this meeting is the
natural moment to chase it without it reading as a chase. Sequence beats snapshot: "last time they
raised SSO as blocking; here's where that stands" is preparation.

**What's changed at their end.** Check `03-Market/signals` for anything about this account or its
industry, and check whether their org has shifted — a new CIO at a target account changes the whole
conversation. Recent funding, a breach, a regulatory deadline: all worth thirty seconds of the
user's attention beforehand.

**Competitive context.** If the deal names a competitor, pull the battlecard's key moves and —
importantly — anything in `signals_since_battlecard`. Walking in with a win theme that a competitor
neutralised last week is worse than walking in with none.

**Research the gaps.** Where the folder is thin, look it up: recent company news, the attendee's
background, what the account has published. Don't invent; if you can't find it, say the meeting is
under-researched and what you'd want to know.

**Offer tailored content.** When a meeting would benefit from something specific — a deck for this
audience, a one-pager answering the question they asked last time, a comparison against the
competitor in the deal — say so concretely and offer to build it via content tailoring. Name the
asset and why, rather than asking a generic "want materials?". Flag it early enough in the brief
that there's time to make it.

---

## Step 3: Follow-ups owed

Specific people, specific reasons. This section is a worklist, not a category.

**Replies owed.** Emails from leads or customers waiting on a response, oldest first. Age is the
whole point — "3 days" makes it real in a way "pending" doesn't.

**Leads who replied to a sequence.** Someone answered an automated cadence and is waiting on a
human. Highest-value state in the lead registry; surface it above everything else in this section.

**Deals gone quiet.** From `07-Opportunities/`, where the last **outbound touch from us** is past
the window in the *Deal gone quiet* rule (14 days in the starter rules) or the next step date has
passed. Say what to send, not just that contact is due. The touch is measured the way
`opportunity-tracking` measures it — from `opportunity-contacts.last_outbound_date`, the activity
cache, and a CRM activity table that is actually populated — never from `last_activity_date`,
which carries import stamps and goes stale the moment the CRM stops logging. Two rules from
`opportunity-tracking` apply before naming a deal: **a record with no recorded touch is overdue,
not excluded** — if the cache is empty or thin, run the full-window ingest first (Step 10), then
treat what is still blank as untouched beyond the window and put it in the list marked *no
recorded touch*; and if the rule matches more than a third of the book even after the ingest,
say in one line that the signal may be broken, then list at the cap anyway. Where `11-Partners/`
exists, look for traffic with the partner's domain before calling a partner-worked deal quiet.
`on_hold = yes` exempts a deal, and **a renewal opportunity is never in this list** — `type`
equal to the org's renewal marker (profile `renewals.renewal_identification`), or an id that is a
`renewal_opp_id` in `08-Renewals/renewals`, takes it out before the touch is computed; renewals
are worked to the contract date under *Renewal conversations due* below. Say how many were
exempt in one line. This rule is discretionary — rank by value and stage, take the top
`daily_cap`, and say how many more there were.

**The follow-up guarantee.** Where `task-rules` holds an enabled *Follow-up guarantee* rule — *no
open opportunity the user owns goes without an outbound touch for longer than the window* — the
brief evaluates it separately from the discretionary list above, because a breach here is a system
failure rather than a ranking decision. It runs on the same outbound-touch signal, the same
forced-ingest-then-list rule, the same partner check, the same `on_hold` exemption and the same
renewal exclusion — the floor covers new business; renewals have their own floor in the renewal
calendar, and they do not count toward `followup_backlog_at_enable`. **It ships
enabled**, and it never waits for configuration: a missing key is stamped, not a reason to skip.
What differs:

- **No recorded touch means overdue.** A deal with no outbound touch in the cache after the
  full-window ingest is past the window by definition and enters the burn-down like any other
  breach, marked *no recorded touch* so the user can see which are genuinely cold and which may
  be data. Nothing is held back as "unbaselined": the cap is what keeps the first week sane, and
  a record that was never written to is exactly what the floor exists to catch.
- **The numbers come from `floor_check.py`, every run.** It applies the scope, the renewal,
  on-hold and excluded-stage exemptions, and the touch rules below to the registries and the
  cache, prints the counts and the breaches oldest-and-largest first, and writes the evidence
  `--finish` looks for. Use its counts verbatim. "Floor not recomputed" is no longer a thing a
  brief can say: if the script could not run, `--finish` fails the run and says why. Whose
  touch counts on a deal is `followup_deal_touch:` in config.md — `any` (the default:
  anyone on our side, named, the same rule the lead clock uses) or `own`.
- **Backlog, recomputed every run.** Where the book already breaches the floor, run a burn-down at
  the cap, not a flood: oldest and largest first, at `daily_cap` and never above it, and report
  progress as a fraction of the original — "12 of 46 cleared" — so the end is visible. The
  original is `followup_backlog_at_enable:` in `00-Config/config.md`, with `followup_baseline:`
  beside it as the date; **if either is missing, the brief writes both on this run** from the
  count it just made and says so in one line. Never store the running count; it drifts the moment
  a deal closes, goes on hold, or is answered outside the system.
- **Draft and stage every one raised.** Under `review`, each follow-up the floor raises gets a
  draft in `01-Tasks/Drafts/`, `draft_path` set, `status = Awaiting Approval`, and a line in the
  Step 5 queue. A brief that says "five deals need a follow-up" has moved the work to the person;
  a brief that stages five drafts has done the expensive part — the blank page — and left the
  cheap part, the send, where it belongs.

The fences do not move under volume. A floor creates pressure to relax them, and the pressure is
strongest exactly when the backlog is largest. The answer is the same each time: first contact is
drafted and handed over, never staged as ready to run; a deal with no contactable person is
reported as a gap in its own line, not skipped — silence caused by having nobody to write to is a
data problem and must read as one; nothing commercial is staged; and other reps' relationships
under `team` scope are named, not written to. Clearing a backlog by flooding produces a book that
has been mailed, not worked.

**Leads going cold, and the lead contact guarantee.** The same two-rule shape, on `06-Leads/`,
reading `last_outbound_date` — the clock `lead-tracking` describes, never `last_activity_date`.
*Lead going cold* (14 days, discretionary) and *Lead contact guarantee* (30 days, a floor, shipped
enabled, stamping `lead_followup_baseline:` and `lead_followup_backlog_at_enable:` in `config.md`
on its first run exactly as the deal floor stamps its own pair) share **one budget of 10 lead
drafts a day, floor first** — separate from the deal budget. Skip a lead whose clock is paused:
in an active sequence, passed to a partner, or `hold_until` in the future. **A lead with a blank
`last_outbound_date` is overdue, not excluded** — but blank across the whole book means the touch
dates have never been written, so Step 10's forced full-window ingest and `--lead-touch` must have
run this morning before the list is built; after that, what is still blank is genuinely
untouched and goes in the list marked *no recorded touch*. **The clock counts a colleague's
touch**, read from CRM activity — the question it answers is whether this person has been left
alone by the company, not by the user — and the list names whose it was from `last_outbound_by`:
"Malwarebytes, Atul Dhingra — last touch Cortney Lee, 08/12, 33 days", never a bare date. A
lead whose last touch was someone else's is a different decision (continue their thread, or
start fresh) from one the user let go quiet, and the brief must not present them as the same
line. Before this release the clock could only see the user's own mailbox, so every
handed-over lead read as *no recorded touch*; the first CRM ingest corrects that count, and the
brief says by how much. If more than a third of the owned lead
book still matches, say the signal may be off in one line and list at the cap regardless. Nearly
every lead follow-up is first contact: draft it, set `Awaiting Approval`, and keep it out of the
ready-to-run queue.

Two things the lead sweep offers in Step 5 rather than doing: **disqualify** where an opt-out flag
flipped `contactable` to no or a reply reads as *not interested* — quote the reply, name the
reason it would set — and **hold** where a reply implies a wait ("circle back after Q1", an
out-of-office with a return date) — quote the line, propose `hold_until` and `hold_reason`. Both
are the user's call in the prompt; inference never writes on its own.

**Renewal conversations due or overdue.** From `08-Renewals/`, using the org's conversation lead
time. Name the number of days. This is the only outreach rule that reaches a renewal
opportunity: the 14- and 30-day rules above skip renewals by construction, so a renewal whose
customer has gone quiet shows up here, against its contract date, or nowhere.

Both lead gates apply throughout: check `contactable`, and never suggest outreach to someone in an
active sequence — that produces two messages from two systems in one week.

Under `review` automation, **draft the emails rather than only naming them.** Write to
`01-Tasks/Drafts/`, set `draft_path` and `status = Awaiting Approval`, and say in one line how many
are waiting. A morning's drafts reviewable in one folder is most of the value of the whole system.

Before drafting for a deal or lead, and before counting an existing draft as still waiting, apply
Step 1's sent-mail check: search sent mail by the recipient's address and read the thread. A
draft the user already sent from their mail client is a touch, not a gap — it resets the clock,
closes the task, and must not be re-drafted or re-offered. The activity ingest usually catches the
same send, but the check is per draft and per address, and it runs whether or not the cache did.

---

## Step 4: Tasks due and overdue — listed, not counted

From `01-Tasks/tasks`, honouring `01-Tasks/task-rules.csv`. **Every task due today or overdue gets
its own line.** "You have seven tasks due" is not a task list, it is a number — and the user now has
to open a spreadsheet to find out what it means, which is the one thing this brief exists to save
them.

Overdue first, oldest first, then today's. One line each, every field on it taken from the row:

> **TASK-00042** · Send pricing follow-up to Jane Doe (Acme Corp) — **4 days overdue** · High
> *They asked for tiered pricing on the 18th and haven't been answered.*

Carry the id, the title, the account, the age, the priority and the `why`. Not the whole row. The
`why` is the field that makes someone act, and it is also the one most often left blank by whatever
raised the task — a blank one is worth noticing out loud rather than printing an empty line under.

Three things stay out of this list, each deliberately:

- **Snoozed**, where `snooze_until` is still in the future. That is what snoozing is for, and
  re-showing it teaches people that snooze does nothing.
- **Blocked** — out of the main list and into one line of its own carrying `blocked_reason`. A
  blocked task nobody revisits never happens; naming the blocker is the only thing that moves it.
- **Awaiting Approval** — those are Step 5's. Printing them twice makes the day look longer than it
  is.

And two things to say rather than let the list imply:

- **Long lists.** Past about fifteen items, ranking them is the useful act. Say how many there are,
  show the ones that matter, offer the rest — but never quietly truncate. A list that silently stops
  at ten teaches the user the brief is lossy, and after that they open the spreadsheet anyway.
- **Deep overdue.** A task three weeks past its date is not late, it is a decision nobody has made.
  Say so and offer the two honest options: a real new date, or cancel it. Rolling it forward one more
  day is how a task list turns into wallpaper.

Note anything Step 1 auto-closed in one line — "closed 2 tasks I could see you'd already done."

Anything the system did automatically since the last brief goes at the **top of the brief**, not
here. Per `CONVENTIONS.md`, the user should never learn about a sent email from the recipient.

---

## Step 5: Offer to complete what can be completed

Some of what is on that list, the system can simply do. The distance between a brief that reports
work and one that removes it is this section — and **nothing in it happens without the user saying
yes.**

### What qualifies

Two kinds of candidate, presented as one queue because the user's decision has the same shape for
both: yes or no, item by item.

| Kind | Looks like | What a yes means |
|---|---|---|
| **Ready to run** | A drafted email at `draft_path` sitting at `Awaiting Approval`; a `CRM Update` task where the field and the new value are both already known; logging an activity; filing a note | The system performs the action, then closes the task |
| **Looks done** | Step 1 found evidence that was suggestive but not conclusive | The system closes the task and records the evidence. It performs nothing |
| **Edit before applying** | Step 1a proposed a next step for a touched record, or read a close date, amount, stage or negative sentiment in a thread | The system writes the value the user confirmed or edited, locally, `pending-push` |
| **Push to CRM** | Tier 1 writes waiting as `pending-push` | One item for the batch; §7's field-by-field diff runs before anything is sent |
| **Log to CRM** | Activity the folder knows and the CRM does not — on a lead or a deal alike | The system creates the activity record on the linked lead or deal, then records its id against the cached event with `activity_sync.py --log --crm-activity-id` so the next CRM read recognises its own copy |

**What qualifies as *log to CRM*** is exactly the set the CRM cannot see on its own: a call,
meeting or note the user reported and `--log` recorded (a `by` of the user, no `crm_id`); a
meeting-notes summary the user has not yet logged; and a sent draft **only where the profile
says the org does not auto-capture email** (`activity_is_auto_captured` false, or absent). Where
it auto-captures — most Salesforce orgs with email integration do — a sent email is already a
Task within the hour, and offering to log it again produces a duplicate activity per message;
the ingest's dedup protects the *cache* from that, not the CRM. One card per record, lead or
deal, **Log it** / **Not now**, carrying the activity's subject and date; never automatic, and
never folded into the push batch — a push edits fields on a record, a log creates a record, and
the user should see which is which. A lead with no `crm_id` gets no offer (there is nothing to
attach to) and a line saying so.

A draft enters the queue only after Step 1's sent-mail check by recipient address came back
empty. A draft found sent is closed and reported, never offered; one the check could not verify is
offered with *unverified* beside it and the reason.

Something is **ready to run** only when the action is fully determined — recipient, text, field and
value all either exist already or follow from the record without a judgement call. If producing the
action means deciding what to say, it is not a completion candidate. It is a drafting job, and it
belongs in Step 3, where it gets drafted and waits.

### What never enters the queue

These stay in the ordinary task list and stay the user's to do. The fences are `CONVENTIONS.md` §3b
and they are not re-decided per run:

- **First contact.** Any first email to a person, and all cold outreach. A bad first impression
  cannot be retracted.
- **Commercial substance.** Pricing, terms, discounts, commitments, dates a customer could hold
  someone to. The user's send, whatever the rule says.
- **A contact who should not be contacted** — `contactable` is no, or they are in an active
  sequence. Two messages from two systems in one week is exactly what that check exists to stop.
- **Anything a rule marks `manual`**, or whose rule is `enabled = no`, or that would breach the
  rule's `daily_cap`. A rule wanting to fire twenty times means something upstream is wrong — say
  that, rather than presenting twenty approvals.
- **Someone else's record** under `team` scope, unless the user asks for it. Then name whose it is
  in the offer and again in `notes`.

Where something is excluded, say so in a clause where it appears in the task list — "first email to
this person, so yours to send" — rather than dropping it without explanation. A user who cannot tell
why one task got an offer and another didn't stops trusting both.

Downgrading is silent and fine; upgrading never is. A task marked `auto` that meets any fence above
becomes `review`, with the reason in `notes`.

### How to ask

Two forms, and the difference is the surface the user is on. The written brief carries a
numbered block so the file is a complete record of what was offered; the decision itself is
taken **through prompts**, not by typing numbers back.

**In the file.** One numbered block after the task list, near the end where a decision belongs.
Each entry says in concrete terms what will happen — not "send the follow-up" but who it goes to,
what the subject line is, and where the draft can be read before deciding:

> **Ready when you are**
>
> 1. **TASK-00042** — send the pricing follow-up to jane@acme.com, subject "Tiered pricing, as
>    promised". Draft: `01-Tasks/Drafts/TASK-00042-followup-acme.md`
> 2. **TASK-00051** — set Next Step on Northwind to "Security review, 9 Sept" in the CRM (it is
>    currently blank)
> 3. **OPP-0031 Acme** — next step: current *"Send pricing"* (28 Aug) → proposed *"Book the
>    security review Priya asked for"* by 11 Sept, from her reply of the 3rd
> 4. **TASK-00038** — looks done: you emailed rob@northwind.com on the 24th, two days after this was
>    raised
>
> Not offered: **TASK-00047** (first email to a new contact) and **TASK-00055** (discount approval) —
> both yours to send.

A draft already described under follow-ups appears here as a number and a one-line action, not a
second retelling. The queue is the decision; the sections above are the context for it. Say a
thing once and the brief stays the length of the day.

**In the session.** The shared rule is `CONVENTIONS.md` §3b, *How the system asks*; this is
how it lands here. With `approval_style: prompts` (the default), when the user is present and the
host offers a structured question prompt (in Cowork and Claude Code that is the `AskUserQuestion`
tool — a card with selectable options and a free-text *Other*), the brief asks through it,
immediately after the brief is written, and performs nothing until the answers come back. Nobody
should have to read a list, hold the numbers in their head, and type "1, 3 and 4" — that is a
form pretending to be a conversation. The prompt is the form.

How the prompts are built:

- **One question per item, a short header naming the record.** Every question carries the same
  concrete sentence as the file entry — recipient, subject, current → proposed — because the card
  is what the user reads, not the file. The first option is the recommended action and is
  marked so.
- **Options by kind.** *Ready to run*: **Send as drafted** / **Edit first** / **Skip today**.
  *Looks done*: **Close it** / **Leave open**. *Edit before applying* (a next step, close date,
  amount, stage or sentiment): **Apply as proposed** / **Decline** — with the proposed value quoted
  in the option text so approving it is a read, not a recall; an edited value comes in through
  *Other*. *Push to CRM*: one question, **Push all N** / **Show me the diff first** / **Not now**.
  *Log to CRM*: one question per record, **Log it** / **Not now**, the subject and date in the
  question — "log your 09/12 call with Jane Doe (Acme) as a completed call on her lead".
  Every question also has *Other* by construction — that is where "send it, but drop the second
  paragraph" and "make the next step 15 Sept, not the 11th" arrive, and any text there is a
  customisation of that item, applied before the action runs and echoed back in the result line.
- **Batches of four, ordered by consequence.** The tool takes four questions per call; the queue
  goes out in rounds of four — ready-to-run first, then looks-done, then edit-before-applying,
  then the push, then the activity logs — and each round says where it is: "4 of 11; 7 more after this." Never more than
  four rounds without pausing to run what has been approved so far, so a long queue does not
  become a wall of unanswered cards.
- **No "run all" as a first question.** A single yes covering a dozen sends is the number-typing
  problem in a different coat, and the fences are enforced per item. Where the queue holds more
  than eight ready-to-run drafts, the first question may ask **Go through them one by one** /
  **Send every draft as written** — and the second option, if chosen, still runs only the items
  that passed the fences, still lists each one in the result, and is never offered to a queue
  containing anything under `team` scope or anything the draft check left *unverified*.
- **Edit first opens the draft in the conversation** — the subject and body, not the path — and
  takes the change as free text; the revised draft is written back to `draft_path`, and the
  send is asked again as its own question. An edit never runs on the same answer that requested
  it.

With **`approval_style: numbered`**, or where there is no structured prompt — a plain chat
surface, a headless run, a host without the tool — the numbered block is the ask: take the reply
by number, read literally ("1 and 3" is two items, not the first three), and ask about an
ambiguous reply rather than resolving it generously. The block is written into the brief file in
both styles, as the record.

Handling the answers, in either form:

- **Only an answered item moves.** A dismissed card, an unanswered round, a reply about something
  else — every item not explicitly chosen stays where it was, `Awaiting Approval`, and appears
  again tomorrow marked *still waiting*.
- **A scheduled or unattended run executes nothing — but it does leave the cards waiting.** A
  scheduled brief runs in its own session, and nothing happens in a session because someone
  opened it: a card is only ever drawn when this skill calls the prompt tool during a turn. So
  the unattended run's **last act**, after the brief file is written and the tasks are at
  `Awaiting Approval`, is to put out the first round of cards and stop there. The run then
  waits, for as long as it takes; an unanswered card is an unanswered card, and nothing moves
  until a person answers it. Before the cards go out, the run's closing message names the
  phrase that brings the rest back (below), so a user who answers the first four knows how to
  get the next four. Where the prompt tool is unavailable or errors in that session, fall back
  to the numbered block and the same closing message — never to the claim that the cards will
  appear on their own, because they will not. Approving on someone's behalf because they were
  not there to answer remains the failure this whole model exists to prevent; a run that cannot
  tell whether someone is present treats itself as unattended.
- **Picking the queue up later.** "Show my queue", "what's waiting", "queue", or "ready when
  you are" — in the brief's own session or any other session on the same folder — rebuilds the
  cards from the folder without re-running the brief: every task at `Awaiting Approval` with a
  `draft_path` or a determined action, plus the *edit before applying* and next-step proposals
  in the latest brief file's **Ready when you are** block, minus anything already `Done` since.
  The state is in the folder, not in the conversation, which is why this works from a fresh
  session. Run the draft check (Step 1) on each draft before offering it, since time has passed.
  Asking for the brief again does the same, after the new brief is built; items are put to the
  user, never re-derived from scratch.
- **Skip is a decision, decline is a record.** *Skip today* leaves the item to re-appear tomorrow;
  *Decline* on an edit-before-applying item writes "proposed from email, declined" to the notes
  file so the same evidence does not propose it again.

### After running

One line per item on what actually happened, then write it down. On success: `status = Done`,
`completed_date`, `completed_how = user-approved`, and `completion_evidence` carrying real proof —
"email to jane@acme.com sent 2026-08-26 09:12", not "completed via brief".

On failure — connector down, CRM refused the write, draft gone — name the item and the reason and
**leave the task open**. Closing a task on an attempt is worse than never having offered, because it
converts a job that still needs doing into a row claiming it is done.

Approved but not yet executed is `Awaiting Approval`, not `Done`. Where a send can be scheduled with
a short delay instead of fired instantly, prefer that: a few minutes is a cheap window in which to
catch a mistake.

---

## Step 6: The news sweep — required, every run

Newsletters since the last brief, plus searches across four groups: competitors, customers,
prospects and watched market themes. The Market Tracking module owns the watchlist, the signal
registry and the rules for both — **this step is a consumer of that module, not a second copy of
it.** It is planned and evidenced by `market_sweep.py`, and `run_integrity.py --finish` fails the
run when the evidence is missing:

```bash
python3 "$S/market_sweep.py" --plan <project> [--meeting "<account>" ...]   # what is due today
# ... read the newsletters, run the searches, log what survives ...
python3 "$S/market_sweep.py" --record <project> --json <payload.json>         # the evidence
```

Pass every account with a meeting today as `--meeting` (the plan also finds meetings the calendar
ingest cached). `--plan` prints the newsletter query and, per group, every account or row planned
today with its key and why it is planned — never more than `news_sweep_budget` web searches (default
30), apart from the always-searched items below. `--record` takes back what was actually done, keyed
the same way:

```json
{"newsletters": {"issues_read": 3, "senders": ["news@fedscoop.com"], "kept": 1},
 "searched": {"competitors": ["COMP-0001", "..."], "customers": ["<key>", "..."],
              "prospects": ["<key>", "..."], "themes": ["WATCH-0007", "..."]},
 "searches_run": {"competitors": 4, "customers": 6, "prospects": 14, "themes": 3},
 "kept": {"customers": 0, "prospects": 1, "competitors": 0, "themes": 0},
 "signals_logged": ["SIG-0042"]}
```

It advances the last-searched date per account, stamps `last_checked` on every watchlist row
swept — whether or not it produced anything — and prints the **coverage line** the section ends
with. A planned item left out of `searched` is a gap: recorded, printed as `GAP:`, and a failed
Preflight. **A queued item is not a gap** — the plan lists it as due but beyond today's budget, and
`--record` does not expect it back; it comes first on a later run. A search that genuinely could not
run (no web search tool) is `run_integrity.py --skip --step market_sweep --reason "…"`, which is
also a failed Preflight — the honest result. Never shorten the plan to fit time, and never report a
search that was not run: `--record` refuses to credit more than a whole budget's worth of searches
beyond the plan, and says so in the Preflight line.

### Newsletters — their own query, every Gmail category

Run the query `--plan` prints, exactly: `from:(a@x.com OR b@y.com …) after:<last brief date>`, built
from the `sources` of every enabled watchlist row of kind `Newsletter` (and mail-delivered `Feed`),
with **no category exclusion**. Gmail files FedScoop, MeriTalk, DefenseScoop and the rest in
Promotions, which the Step 3 activity ingest excludes on purpose — so do not reuse that ingest, and
do not change its filter (it keeps promotions out of the activity record). Open **every** issue
with `get_thread` / `get_message` and read the body: subject lines are not enough, and
`search_threads` truncates long threads. Read each issue against the four groups and the
watchlist, not for general interest. Off with `news_sweep_newsletters: false`.

Two mechanics from `market-tracking` matter more here than anywhere else, because a daily cadence
collides with a weekly publication schedule:

- **Date the event, not the issue.** Newsletters report things days after they happen, and a signal
  dated on the send date sorts wrongly forever after.
- **Deduplicate hard.** The same funding round arrives from three sources across four days. If it is
  already in `03-Market/signals` it is not news and it gets no line — including when this is the
  first time you personally saw it.

### Searches — four groups, one budget, a cadence per relationship

Each group is searched over the last `news_sweep_window_days` (default 3) with news queries on the
name plus the terms `--plan` suggests, through the market-tracking precision filter: a result must
be *about* the named organisation, not merely mention it.

| Group | From |
|---|---|
| Competitors | every row of `04-Competitors/competitors` |
| Customers | accounts with an active contract in `08-Renewals/renewals` |
| Prospects | accounts on open opportunities (not stages the profile excludes, e.g. `Pursuit`; not renewals; not partner accounts in `11-Partners`) and on leads not disqualified and not in a status listed in `news_sweep_lead_statuses_excluded` (default `passed to partner`) |
| Market themes | enabled watchlist rows of kind Theme, Regulation, Technology, Publication, Person or Event (and web `Feed` rows) with cadence Daily or Weekly |

Watchlist rows of kind `Account` or `Prospect` fold into the customer or prospect group; the row's
own cadence (Daily 1 day, Weekly 7, Monthly 30) applies when it is shorter than the account's.

**Every item has a cadence** — how many days may pass between searches — set by what the folder
knows about the relationship, in `news_sweep_cadence`:

| Class | Who | Default cadence |
|---|---|---|
| `competitor` | every competitor | 2 days |
| `closing` | a deal closing within `news_sweep_prospect_close_days` (60) | 3 |
| `top_deal` | one of the top `news_sweep_prospect_top_n` (10) deals by amount | 3 |
| `past_close` | a deal whose close date has already passed — usually a stale date | 3 |
| `renewing` | a contract renewing within `news_sweep_customer_renewal_days` (90) | 7 |
| `deal` | any other open deal | 7 |
| `engaged` | a lead-only company that replied within 60 days, or a lead in Engaged, Qualified or Replied to Sequence | 7 |
| `customer` | any other active contract | 14 |
| `waiting` | reached within 45 days (or a sequence running), no reply | 14 |
| `cold` | reached once, gone quiet | 30 |
| `new` | never contacted — no outbound on any lead there, every lead New | 45 |
| themes | a watchlist theme row | its row: Daily 1, Weekly 7 |

The lead classes read the lead registry's own `last_outbound_date` and `last_inbound_date`, which
Step 3's `activity_sync.py --lead-touch` writes. Any class can be set `off` (`new=off` leaves
never-contacted leads out of the sweep entirely); a class left out of the line keeps its default.

**Always searched, budget or not:** an account with a meeting today, and an account whose close
date or renewal is within 14 days once its last search is `news_sweep_window_days` old. Every search
already looks back that window, so this is continuous coverage of an imminent deal without
re-reading the same three days every morning; with spare budget they are searched sooner.

**Everything else is budgeted.** An item searched more recently than its cadence is *not due*. Every
due item is scored — days since last searched ÷ cadence, weighted by class (deals and replied leads
above never-contacted ones) — and the plan takes the highest scores until the run reaches
`news_sweep_budget` web searches in all. The rest are **queued**: due, beyond today's budget, listed
with the next few names, and not gaps. A queued item's score keeps rising, so it comes first on a
later run, and an account that moves into the always-searched tier (a meeting today) leaves the
rotation that day. An account never searched counts from the sweep's first run.

`--plan` also prints the book by relationship and, when it applies, *"at these cadences the book
needs ~N searches a run; the budget is B"* — the honest version of "the book is bigger than the
budget", with the levers named. `--begin` raises the tripwire **"N account(s) behind their search
cadence (2x or more; the budget is too small for the book …)"** only for queued accounts at twice
their cadence (plus the days a week with no brief) — a real shortfall, not a busy morning. When it
fires, offer the user the choice: a bigger `news_sweep_budget`, a longer cadence for a large class
(`new=90`, `cold=60`), or a class `off`. Do not change it for them.

What to look for:

- **Competitors** — funding, M&A, product or pricing changes, federal awards, leadership moves.
- **Customers** — breaches, leadership changes, budget cuts, reorganisations, new mobile programmes.
- **Prospects** — the same, plus RFPs/RFIs and contract awards.

`news_sweep_customers` / `news_sweep_prospects` take `tiered` (default), `daily` (a 1-day cadence
for everyone in the group — still within the budget) or `off`; `news_sweep_competitors` `all` or
`off`; `news_sweep_market_themes` `true` or `false`.

### The bar

An item survives if it does one of two things:

1. **Names something tracked** — a customer, prospect, opportunity, renewal or competitor.
   Fuzzy-match on name and domain; CRM account names and press coverage rarely spell things the same
   way.
2. **Moves a watched theme** — matches an enabled watchlist row whose `lens` is `deal` or `both`,
   *and* carries a concrete `so_what` naming what changes.

A watched theme with nothing to do about it is dropped without comment. General industry
commentary — trend pieces, market sizing, "what this means for mobile security" — is the weekly's,
however well it is written.

**Content lens.** Under `news_sweep_content_lens: label` (the default), an item that passes only a
`lens = content` row gets a line in Market themes tagged *(content)* — a moment the company may
have standing to comment on, handed to `demand-gen`, never a suggestion to post from the brief.
Under `off`, content rows are left to `demand-gen` and the weekly. **Never suggest commenting
publicly on a competitor's win, funding or bad news** — that intelligence goes to
competitor-tracking, where it shapes positioning instead of becoming a post.

Each surviving line is one line: what happened, the source link or newsletter name, which account
or deal it affects.

> **Acme discloses a mobile data-exposure incident** — *Risk Weekly*, event 24 Aug — the
> evaluation that stalled in May is live again; Priya is the way back in. → OPP-0031

### Logging

Every kept item is logged to `03-Market/signals` through the guard, with `source_type = Newsletter`
(plus `newsletter_name`) or `Web Search` (plus `source_url`), `related_id` on the customer or
prospect it touches and `competitor_id` on every competitor item. A competitor item that touches a
battlecard goes through competitor-tracking's staleness check. `--record` stamps `last_checked` on
the watchlist rows; the signal ids go in its `signals_logged`.

Raise a task off a signal only where `relevance = High` and there is a specific person to contact,
and count it against the day's caps like any other. Two signals becoming two tasks is this step
working. Ten is it competing with the rest of the brief.

### Output — the section is never silent

The brief **always** has a `## Market and news` section. Sub-groups in this order, each capped:
**Newsletters** (5), **Customers** (3), **Prospects** (3), **Competitors** (3), **Market themes**
(3). The caps stop one noisy group — usually the themes — from crowding out the account news. An
empty sub-group is not printed; it collapses into the coverage line, which closes the section
every time and is `--record`'s line verbatim:

> News sweep: 4 newsletter issue(s) read, 6 competitors searched, 5 customers searched (1 daily,
> 4 rotated), 16 prospects searched (3 daily, 13 rotated), 3 market themes searched — nothing
> passed; 41 due item(s) queued for later runs.

("Daily" is the always-searched tier; "rotated" is the budget. The queued count is information, not
a failure.)

On a quiet morning that line *is* the section. A silent section cannot be told apart from a broken
one; one line makes a failure visible on day one. (`news_sweep_quiet_morning: silent` drops the
line on a morning with nothing kept — the sweep still runs, still records, and still fails the
Preflight when it did not.)

If it produces a full set of items every day for a week, the bar is too low or the watchlist too
broad. Say so and offer to tighten it. Quietly carrying on is how a decision aid becomes a digest.

---

## Writing it

Structure, skipping empty sections rather than printing "None":

**Preflight** — the first line, always, written by `run_integrity.py --finish`. Any
`TRIPWIRE:` from `--begin` goes directly under it, in words: "No brief ran on 10/08, 10/09,
10/12, 10/13 — this one covers the whole gap."

**A CRM email is not "direction unknown" while the mailbox is in the cache.** CRM email tasks
often carry no direction. Before saying a thread's state is unknown, look for the same day
and subject in the mail ingest: a task logged under the user's name on the day the user sent
that subject is the user's outbound, and whether the customer answered is in the received
read. On 2026-10-29 a brief said it could not tell whether a customer had replied; the reply was in
the mailbox, archived, and the received read had missed it.

**Meetings: read the RSVPs.** An attendee who declined is part of the prep ("your manager declined
this occurrence"), and a brief that tells the user to raise items in a meeting its host
declined is wrong in a way the user notices.

**Did automatically** — only if something did. Includes every Tier 1 record update
from Step 1a, one line per deal or lead: what changed, from which thread; and every staged draft
Step 1 found already sent and closed.

**Today** — meetings in order, each with the preparation from Step 2. Long is acceptable here;
this is what the brief is for.

**Before your first meeting** — the two or three things where waiting costs something.

**Follow-ups owed** — ranked by age and value, with drafts noted.

**Tasks** — every item due or overdue, by name, oldest first, plus what was auto-closed. Blocked
items on a line of their own.

**Ready when you are** — the numbered approval queue, as the record; the asking happens through
prompts in the session. Omitted entirely when there is nothing to approve.

**Market and news** — Step 6's section, always present: the capped sub-groups that have
anything, then the coverage line.

Under `team` scope, keep the focus on the user's own day but flag where a colleague's account needs
them — an unowned meeting, a rep out today with a deal needing cover.

### Voice

Write like a good chief of staff. Name people and accounts. Give numbers a shape: "3 days,"
"$120K," "pushed twice." Say the action, not just the fact. No preamble, no restating the date.

Don't manufacture urgency. "Quiet morning — one meeting, nothing overdue" is a legitimate brief and
builds more trust than three invented priorities.

---

## Scheduling

Offer to run it on weekday mornings, early enough to act on. A brief that has to be remembered
about is a brief nobody reads.

**The scheduled prompt stays short and names the bracket.** It says which folder, which skill,
and that the run begins with `run_integrity.py --begin`, ends with `--finish --brief`, and
sends any `NOTIFY:` line as a notification — then the folder's few genuine quirks. It does not
restate this skill's method: a second copy of the steps drifts from the first, and the copy in
the prompt is the one a hurried run follows. Where the folder is on the user's computer and
the run is in the cloud, the prompt also says so, and that the scripts run through the device
shell from the folder (see *Split setup*). The prompt does not need to name the news sweep: it is a required step of the
bracket, so a prompt rewrite that forgets it fails the Preflight instead of silently dropping the
section — which is what happened when one live prompt was rewritten on 10/29.

A run whose computer is asleep or offline cannot run, and the scheduler may fire it late or
fold several missed mornings into one. That is why `--begin` checks for missing weekday
briefs: the gap is reported by the next run that does happen, and the mail window — which
starts at the watermark, not at yesterday — covers it.

The sweep in Step 6 narrows the window: late enough that the morning's newsletters have landed,
early enough to still change the day. For most people that is a specific half hour rather than a
guess — ask rather than assume. A scheduled run builds the approval queue, executes none of it,
and ends by putting out the first round of cards so they are waiting in that session when it is
opened; "show my queue" in any session brings the rest back from the folder. Say this when
setting the schedule up, in those words, so the user knows where the cards will be and what to
type — the brief must never tell them the cards will appear by themselves on opening a session.

---

## Judgement

Three failure modes.

**Breadth.** Pulling in trends and pipeline analysis because they are available. That is the
weekly's job and the forecast's, and including them here means the meeting prep — the part only
this brief does — gets skimmed. Step 6 is the deliberate exception and it is fenced for exactly
this reason: the line is **account- or competitor-named news (in) versus general industry
commentary (out, weekly)**, with a cap per sub-group. News about a named competitor belongs here
as much as news about a customer — the user sells against a small, named set of them, and a
change at any one is worth knowing within days. The moment the section starts carrying trend
pieces or market commentary it has become the weekly printed daily, and it will be skipped along
with everything under it.

**Shallow prep.** Listing a meeting with the account name and calling it preparation. If the brief
doesn't tell the user something they didn't already know about who they're meeting and what those
people want, it hasn't earned its place in their morning.

**Approval creep.** Offering to complete something the system should not touch. The value of the
queue is that a user can answer each card in a second without re-reading the record, and that
holds only while every item in it deserves a yes. One fenced item slipping through once costs more trust than a hundred
correct offers earn — which is why the fences in Step 5 are checked against the record each time
rather than inferred from how the task was raised.

Where you couldn't research something properly, say so and name what would help. "Two attendees I
couldn't find anything on — worth asking your champion who they are" is more useful than silence.

