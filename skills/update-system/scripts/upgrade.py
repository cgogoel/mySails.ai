#!/usr/bin/env python3
"""
upgrade.py — bring a project folder's support layer up to the version the plugin ships.

Two things carry a version and they update by different means. The **plugin** — the
skills and the scripts they run — is the plugin manager's job. The **schemas** inside each
project folder are not: `configure-project` writes them once at setup and then never
overwrites them, because a user may have edited one and clobbering that silently loses
their work. Which is correct, and left no way to move a live folder forward.

This is that way. It is careful about exactly one thing: telling a file the user changed
from a file that has not been touched since it was installed.

  --check   say what would change, touch nothing
  --apply   do it, after backing up what it's about to replace

How a file is classified:

  ADD      the folder doesn't have it yet
  SAME     already identical to the shipped copy
  UPDATE   unchanged since install, so replacing it loses nothing
  MERGE    an edited schema — new columns come in, your edits and columns stay
  KEEP     an edited file we won't overwrite — left alone, new copy written alongside as
           <name>.new for you to diff

Provenance comes from MANIFEST.json, a hash per shipped file written at package time,
plus the published manifest of every past release. Only when neither exists is a file's
history genuinely unknown, and the report says so plainly.

**This script lives in the plugin, not in the project folder.** That is deliberate: when
the upgrader shipped inside the thing being upgraded, every folder held a stale copy of
it and the whole affordance depended on remembering to run the right one. Here there is
only ever one copy and it is always current.

Since 2026-08-13 the folder holds **schemas only** — scripts run from the plugin. Folders
set up before that still contain a `scripts/` directory which nothing reads any more;
`--prune-scripts` removes it, and says so rather than doing it quietly.

**Except in a split setup.** When the skills run in one environment and reach the folder
through a shell on another machine — a cloud session working on a folder on the user's
computer — the plugin is not on the machine the scripts must run on. `--device-copy`
installs the plugin's scripts and CONVENTIONS.md into the folder as a *device copy*,
with `scripts/DEVICE-COPY.json` recording the plugin version and a hash per file, which
find_scripts.py verifies on every run. Once a folder has a device copy, every later
`--apply` refreshes it (a device copy left behind its folder is the stale-guard accident
again), and `--prune-scripts` will not remove it without `--drop-device-copy`.

Never touched: crm-profile/, brand.json, backups/, cache/, locks/, and your registries,
notes and briefs, which live outside this folder entirely.

Usage:
  upgrade.py --check <project>
  upgrade.py --apply <project> [--prune-scripts] [--no-migrate] [--device-copy]
  upgrade.py --apply <project> --from <extracted plugin>/.sales-system --device-copy
  upgrade.py --check <project> --from <some>/.sales-system     # override the source

Exit codes: 0 nothing to do / applied cleanly, 1 changes pending or needing a human,
2 usage error.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MANIFEST = "MANIFEST.json"
# What a *project folder* holds and this script therefore reconciles. Scripts and
# CONVENTIONS.md are deliberately absent: they run from the plugin, so there is nothing
# in the folder to bring forward. Schemas stay because they are meant to be edited.
OWNED_DIRS = ("schemas",)
# find_scripts.py is the exception to "no scripts in the folder", and it earns it: it is how
# every skill locates the plugin's scripts, and it can only do that from a path the skill
# reliably knows, which is the project folder. A folder without it has every scripted step
# fail silently. Installing it into folders that predate it is the main thing this upgrade does.
OWNED_FILES = ("VERSION.json", "find_scripts.py")
PRESERVE = ("crm-profile", "brand.json", "backups", "cache", "locks")
# Left behind by folders set up before the split. Nothing reads any of it: the skills run
# the plugin's scripts and read the plugin's CONVENTIONS.md.
LEGACY_DIRS = ("scripts",)
LEGACY_FILES = ("CONVENTIONS.md",)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def owned(ss):
    out = []
    for sub in OWNED_DIRS:
        d = os.path.join(ss, sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.endswith((".py", ".json")) and not fn.startswith("patch_"):
                out.append(f"{sub}/{fn}")
    for fn in OWNED_FILES:
        if os.path.exists(os.path.join(ss, fn)):
            out.append(fn)
    return out


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def version_of(ss):
    return (read_json(os.path.join(ss, "VERSION.json"), {}) or {}).get(
        "template_version", "unknown")


def changes_between(src, old_v, new_v):
    """The changelog entries a folder is about to move through.

    A list of filenames tells someone what was touched, not what it means. The entry that
    matters most is the one saying a column now measures something different from what it
    measured last month — that has to reach them at the moment they upgrade, or the first
    they know of it is a number they don't recognise."""
    p = os.path.join(src, "CHANGELOG.md")
    if not os.path.exists(p) or old_v == "unknown":
        return []
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return []
    out, keep, head = [], False, None
    for line in text.splitlines():
        if line.startswith("## "):
            head = line[3:].strip()
            # Dated headings only, and only those after the folder's own version.
            keep = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", head)) and \
                old_v < head <= new_v
            if keep:
                out.append((head, []))
            continue
        if keep and out:
            out[-1][1].append(line)
    return [(v, "\n".join(body).strip()) for v, body in out if "".join(body).strip()]


# ------------------------------------------------------------------- schema merging
# A schema the user has edited still has to gain whatever the new version added, or the
# upgrade achieves nothing for exactly the person who engaged with the system most.


def merge_schema(local, new):
    """New definition wins on structure; the user's additions survive. Returns
    (merged, notes)."""
    notes = []
    merged = json.loads(json.dumps(new))

    lcols = {c["name"]: c for c in local.get("columns", [])}
    ncols = {c["name"]: c for c in new.get("columns", [])}

    for name, col in merged_columns(merged):
        lc = lcols.get(name)
        if not lc:
            continue
        # Enum values the user added — often their CRM's real picklist typed straight
        # into the schema rather than into crm-profile/picklists.json.
        if col.get("type") == "enum" and lc.get("type") == "enum":
            extra = [v for v in lc.get("values", []) if v not in col.get("values", [])]
            if extra:
                col["values"] = list(col.get("values", [])) + extra
                notes.append(f"kept your extra {name} values: {', '.join(extra)}")
        # An explicit ownership or verify choice the user made is a decision, not noise.
        # Unless the new schema declares it a correction: sometimes what a folder holds
        # isn't a choice anyone made, it's a mistake the template shipped, and preserving
        # it forever means the fix never reaches the folders that need it. `corrections`
        # names those keys explicitly, so it stays a deliberate act rather than the
        # merge quietly deciding it knows better.
        corrected = set(new.get("corrections", {}).get(name, []))
        for key in ("owner", "verify"):
            if key in lc and lc[key] != col.get(key) and key in col:
                if key in corrected:
                    notes.append(f"corrected {name}.{key}: {lc[key]!r} -> "
                                 f"{col[key]!r} (this one was a template defect, not a "
                                 f"setting)")
                    continue
                col[key] = lc[key]
                notes.append(f"kept your {name}.{key} = {lc[key]!r}")

    added = [n for n in ncols if n not in lcols]
    if added:
        notes.append(f"added new column(s): {', '.join(added)}")

    # Columns the user added themselves go at the end, same rule the guard uses for
    # user-added columns in a registry.
    extra_cols = [c for c in local.get("columns", []) if c["name"] not in ncols]
    if extra_cols:
        merged["columns"] = merged["columns"] + extra_cols
        notes.append(f"kept your column(s): {', '.join(c['name'] for c in extra_cols)}")

    # Top-level keys the user added (a custom archive policy, an extra note).
    for k, v in local.items():
        if k == "columns":
            continue
        if k not in new:
            merged[k] = v
            notes.append(f"kept your {k!r} setting")
        elif new[k] != v and k in ("archive", "path", "id_prefix", "id_width"):
            merged[k] = v
            notes.append(f"kept your {k!r} = {json.dumps(v)[:60]}")

    return merged, notes


def merged_columns(schema):
    for c in schema.get("columns", []):
        yield c["name"], c


# ------------------------------------------------------------------------ planning


def baseline_for(src, dst):
    """The hashes this folder had when it was installed.

    Its own MANIFEST.json if it has one. Otherwise the released manifest for whatever
    version VERSION.json says it is — the plugin ships every past release's hashes for
    exactly this reason. Only when neither exists is provenance genuinely unknown.

    Returns (shipped, on_disk, where): `shipped` is what the template published, and
    `on_disk` is what this folder actually had after the last upgrade, which differs for
    a merged schema or a file we left alone."""
    own = read_json(os.path.join(dst, MANIFEST), {}) or {}
    if own.get("files"):
        return own["files"], own.get("local") or {}, "this folder's own manifest"
    v = version_of(dst)
    past = read_json(os.path.join(src, "manifests", f"{v}.json"), {}) or {}
    if past.get("files"):
        return past["files"], {}, f"the published manifest for {v}"
    return None, {}, None


def plan(src, dst):
    """Classify every file the template owns."""
    baseline, on_disk, _source = baseline_for(src, dst)
    actions = []
    for rel in owned(src):
        s = os.path.join(src, rel)
        d = os.path.join(dst, rel)
        new_hash = sha(s)
        if not os.path.exists(d):
            actions.append((rel, "ADD", "not installed yet", None))
            continue
        cur = sha(d)
        if cur == new_hash:
            actions.append((rel, "SAME", "already current", None))
            continue
        # A merged schema, or a file deliberately left alone, will never match the
        # shipped copy again — that's the point of it. It's still settled as long as
        # neither side has moved since the last upgrade reconciled them.
        if cur == on_disk.get(rel) and (baseline or {}).get(rel) == new_hash:
            actions.append((rel, "SAME", "reconciled already, neither side has moved",
                            None))
            continue
        # Pure metadata about the layer itself. Nobody edits these, and keeping a stale
        # one would leave the folder lying about its own version.
        if rel in ("VERSION.json", MANIFEST):
            actions.append((rel, "UPDATE", "version metadata", None))
            continue
        # Machinery, not content. Leaving a folder on its own edited copy of the resolver
        # would leave every other skill unable to find the scripts — the exact failure this
        # file exists to prevent — so it is replaced rather than preserved as `.new`.
        if rel == "find_scripts.py":
            actions.append((rel, "UPDATE", "script resolver, replaced not merged", None))
            continue
        base = (baseline or {}).get(rel)
        if base and cur == base:
            actions.append((rel, "UPDATE", "unchanged since install", None))
        elif base:
            actions.append((rel, *_edited(rel, "you edited this")))
        else:
            # Provenance genuinely unknown: no manifest, and no published one for this
            # version either. Assume the file was edited — the cautious reading.
            actions.append((rel, *_edited(rel, "no baseline to compare against")))
    # Files the folder has that the new version dropped.
    for rel in owned(dst):
        if not os.path.exists(os.path.join(src, rel)):
            actions.append((rel, "GONE", "no longer part of the template", None))
    return actions, baseline is not None


def _edited(rel, why):
    if rel.startswith("schemas/"):
        return "MERGE", why, None
    return "KEEP", why, f"{rel}.new"


# --------------------------------------------------------------- the old scripts dir
# Until 2026-08-13 the support layer was copied whole into every project folder, scripts
# included. Nothing reads those any more — the skills run the plugin's copies. Left in
# place they're inert, but a stale csvguard.py sitting next to live registries is an
# invitation to run it, and running last month's guard against this month's data is
# exactly the accident the guard exists to prevent. So: report them, offer to remove
# them, never remove them silently.


DEVICE_MARKER = os.path.join("scripts", "DEVICE-COPY.json")


def has_device_copy(dst):
    return os.path.isfile(os.path.join(dst, DEVICE_MARKER))


def plugin_version(src):
    try:
        with open(os.path.join(src, os.pardir, ".claude-plugin", "plugin.json"),
                  encoding="utf-8") as f:
            return json.load(f).get("version", "")
    except (OSError, json.JSONDecodeError):
        return ""


def install_device_copy(src, dst):
    """Copy the plugin's scripts and CONVENTIONS.md into the folder and record what was
    copied. Writes in place (truncate-and-write), because the device bridge refuses
    unlink and rename-over-existing is not something to rely on there."""
    files = {}
    sd = os.path.join(dst, "scripts")
    os.makedirs(sd, exist_ok=True)
    rels = sorted(os.path.join("scripts", f) for f in os.listdir(os.path.join(src, "scripts"))
                  if f.endswith(".py"))
    rels.append("CONVENTIONS.md")
    changed = 0
    for rel in rels:
        s, d = os.path.join(src, rel), os.path.join(dst, rel)
        if not os.path.isfile(s):
            continue
        if not os.path.exists(d) or sha(d) != sha(s):
            with open(s, "rb") as fi, open(d, "wb") as fo:
                fo.write(fi.read())
            changed += 1
        files[rel] = sha(d)
    marker = {"template_version": version_of(src), "plugin_version": plugin_version(src),
              "installed_at": datetime.now().isoformat(timespec="seconds"),
              "note": "Written by update-system --device-copy. The skills run these scripts "
                      "on this machine because the plugin itself is installed elsewhere. "
                      "find_scripts.py checks every hash below on each run; do not edit "
                      "the scripts here — edits are reported as an unverified copy.",
              "files": files}
    with open(os.path.join(dst, DEVICE_MARKER), "w", encoding="utf-8") as f:
        json.dump(marker, f, indent=2)
        f.write("\n")
    print(f"\n  device copy: {changed} of {len(files)} file(s) refreshed, plugin "
          f"{marker['plugin_version'] or '?'}, template {marker['template_version']}. "
          "find_scripts.py will verify it on every run.")


def legacy_scripts(dst):
    if has_device_copy(dst):
        return []   # a device copy is live machinery, not leftovers
    out = []
    for sub in LEGACY_DIRS:
        d = os.path.join(dst, sub)
        if os.path.isdir(d):
            out += [os.path.join(sub, f) for f in sorted(os.listdir(d))
                    if f.endswith(".py")]
    out += [f for f in LEGACY_FILES if os.path.exists(os.path.join(dst, f))]
    return out


def explain_legacy(legacy, dst, project):
    n_scripts = sum(1 for f in legacy if f.endswith(".py"))
    what = []
    if n_scripts:
        what.append(f"{n_scripts} script(s) in scripts/")
    if any(f in LEGACY_FILES for f in legacy):
        what.append("CONVENTIONS.md")
    print(f"\n  Left over from before scripts moved into the plugin: {', '.join(what)}.")
    print(f"  Nothing reads any of it — the skills use the plugin's copies. A stale "
          f"csvguard.py\n  next to live registries is an invitation to run last month's "
          f"guard on this month's\n  data, and a stale CONVENTIONS.md is a rulebook that "
          f"no longer describes the rules.")
    print(f"  Retire them with:\n    --apply {project} --prune-scripts")
    print("  UNLESS the plugin is not installed on the machine this folder is on (a split "
          "setup:\n  Claude in a cloud session, the folder on your computer). Then these are "
          "the only\n  scripts the skills can run, and the fix is the opposite — make them a "
          "verified copy:\n    --apply <project> --device-copy")


def prune_scripts(dst, project):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bdir = os.path.join(dst, "backups", f"retired-{stamp}")
    os.makedirs(bdir, exist_ok=True)
    moved = 0
    for sub in LEGACY_DIRS:
        d = os.path.join(dst, sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            s = os.path.join(d, fn)
            if os.path.isfile(s):
                shutil.copy2(s, os.path.join(bdir, fn))
                os.remove(s)
                moved += 1
            elif fn == "__pycache__":
                shutil.rmtree(s, ignore_errors=True)
        try:
            os.rmdir(d)
        except OSError:
            pass
    for fn in LEGACY_FILES:
        s = os.path.join(dst, fn)
        if os.path.exists(s):
            shutil.copy2(s, os.path.join(bdir, fn))
            os.remove(s)
            moved += 1
    print(f"\n  retired {moved} leftover file(s) to "
          f"{os.path.relpath(bdir, project)}/ and removed them from the folder.")
    print(f"  Scripts and conventions now come from the plugin, so they update when it "
          f"does.")


# ------------------------------------------------------------------------- applying


def backup(dst, old_v, new_v):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bdir = os.path.join(dst, "backups", f"upgrade-{old_v}-to-{new_v}-{stamp}")
    os.makedirs(bdir, exist_ok=True)
    for rel in owned(dst) + [MANIFEST]:
        s = os.path.join(dst, rel)
        if not os.path.exists(s):
            continue
        t = os.path.join(bdir, rel)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        shutil.copy2(s, t)
    return bdir


def apply(src, dst, actions, migrate=True, project=None):
    old_v, new_v = version_of(dst), version_of(src)
    bdir = backup(dst, old_v, new_v)
    print(f"backed up the current layer to "
          f"{os.path.relpath(bdir, project or dst)}\n")

    merged_notes = []
    for rel, action, why, alt in actions:
        s, d = os.path.join(src, rel), os.path.join(dst, rel)
        if action in ("SAME", "GONE"):
            continue
        os.makedirs(os.path.dirname(d), exist_ok=True)
        if action in ("ADD", "UPDATE"):
            shutil.copy2(s, d)
        elif action == "MERGE":
            local, new = read_json(d), read_json(s)
            if local is None or new is None:
                shutil.copy2(s, d)
                merged_notes.append((rel, ["unreadable as JSON — replaced; "
                                           "your copy is in the backup"]))
                continue
            merged, notes = merge_schema(local, new)
            with open(d, "w", encoding="utf-8") as f:
                json.dump(merged, f, indent=2, ensure_ascii=False)
                f.write("\n")
            merged_notes.append((rel, notes))
        elif action == "KEEP":
            shutil.copy2(s, os.path.join(dst, alt))

    # Record both sides: what the template shipped, and what this folder actually ended
    # up with. They differ wherever a schema was merged or a file was left alone, and
    # keeping both is what lets the next run tell "already reconciled" from "changed
    # again since".
    with open(os.path.join(dst, MANIFEST), "w", encoding="utf-8") as f:
        json.dump({"template_version": new_v,
                   "upgraded_from": old_v,
                   "upgraded_at": datetime.now().isoformat(timespec="seconds"),
                   "note": "`files` is what the template published; `local` is what this "
                           "folder holds. Where they differ, the difference is yours and "
                           "upgrade.py will preserve it.",
                   "files": {rel: sha(os.path.join(src, rel)) for rel in owned(src)},
                   "local": {rel: sha(os.path.join(dst, rel)) for rel in owned(src)
                             if os.path.exists(os.path.join(dst, rel))}},
                  f, indent=2)
        f.write("\n")

    for rel, notes in merged_notes:
        print(f"merged {rel}")
        for n in notes:
            print(f"    {n}")
    if merged_notes:
        print()

    kept = [(rel, alt) for rel, a, _w, alt in actions if a == "KEEP"]
    if kept:
        print("Left alone because you'd changed them — the new version is alongside:")
        for rel, alt in kept:
            print(f"    {rel}   ->  {os.path.basename(alt)}")
        print("  Diff each and merge what you want. Until you do, this folder is "
              "running your version of that file.")
        print()

    if migrate and project:
        print("migrating the registries (new columns get added in place)...")
        # `src` is the plugin's own .sales-system, not the folder's. This used to point at
        # dst/scripts/csvguard.py — the in-project copy that stopped existing when scripts
        # moved into the plugin. subprocess on a missing file raises, or in the shell
        # equivalent exits 2, and either way the migration silently did nothing while the
        # upgrade reported success. Same defect, same cause, one layer down.
        guard = os.path.join(src, "scripts", "csvguard.py")
        if not os.path.isfile(guard):
            print(f"  SKIPPED: no csvguard.py at {guard}. New schema columns have NOT "
                  "reached your existing registries. Run --check-all yourself once the "
                  "plugin is properly installed, or the new columns stay absent.")
            return 1
        r = subprocess.run([sys.executable, guard, "--check-all", project],
                           capture_output=True, text=True)
        out = (r.stdout or "").strip()
        print("\n".join("  " + ln for ln in out.splitlines()[-25:]) or "  (nothing to do)")
        if r.returncode == 1:
            print("\n  Some rows need a human decision — see NEEDS YOU above. That's the "
                  "guard asking, not the upgrade failing.")
    return 0


# --------------------------------------------------------------------------- report


def report(src, dst, actions, has_baseline, project, legacy=()):
    old_v, new_v = version_of(dst), version_of(src)
    by = {}
    for rel, action, why, alt in actions:
        by.setdefault(action, []).append((rel, why))

    print(f"\nSupport layer in {os.path.basename(os.path.abspath(project))}: "
          f"{old_v}  ->  {new_v}")
    if old_v == new_v and not any(a in by for a in ("ADD", "UPDATE", "MERGE", "KEEP")):
        if legacy:
            print("Schemas are current.")
            explain_legacy(legacy, dst, project)
            print()
            return 1
        print("Already current — nothing to do.\n")
        return 0

    order = [("ADD", "new, will be installed"),
             ("UPDATE", "unchanged since install, safe to replace"),
             ("MERGE", "you edited these schemas — new columns in, your edits kept"),
             ("KEEP", "you edited these — left alone, new copy written alongside"),
             ("GONE", "no longer part of the template — left in place"),
             ("SAME", "already current")]
    for action, label in order:
        items = by.get(action, [])
        if not items:
            continue
        if action == "SAME":
            print(f"\n  {len(items)} file(s) already current")
            continue
        print(f"\n  {action}  — {label}")
        for rel, why in items[:25]:
            print(f"      {rel}")
        if len(items) > 25:
            print(f"      ... and {len(items) - 25} more")

    if not has_baseline:
        print("\n  This folder predates file hashes and no published manifest matches "
              "its version,\n  so nothing here can be proven untouched. Schemas are "
              "merged rather than replaced,\n  and everything is copied to backups/ "
              "first. After this upgrade a baseline exists\n  and the next one will be "
              "exact.")

    notes = changes_between(src, old_v, new_v)
    if notes:
        print(f"\n  What changes, in what it means to you:")
        for version, body in notes:
            print(f"\n    ── {version} ──")
            for line in body.splitlines():
                print(f"    {line}" if line.strip() else "")

    if legacy:
        explain_legacy(legacy, dst, project)

    print(f"\n  Never touched: {', '.join(PRESERVE)} — and your registries, notes and "
          f"briefs\n  live outside this folder entirely.")
    # No flag is appended for leftover scripts: whether they are leftovers to prune or the
    # only scripts this machine can run (a split setup) is a question explain_legacy puts to
    # the reader. Suggesting --prune-scripts here deleted the scripts a split folder runs on.
    print(f"\n  To apply:  python3 {os.path.abspath(__file__)} --apply {project}"
          + ("  [--prune-scripts | --device-copy — see above]" if legacy else "") + "\n")
    return 1


# Scripts that own config keys, what the keys are called, and what adding them means.
CONFIG_KEY_OWNERS = [
    ("market_sweep", "news_sweep_*", "2026-11-16",
     "the daily brief's news sweep is a required step; these keys say what it covers, how "
     "many searches a run it may plan, and how often each relationship is searched",
     "The daily brief's news sweep plans at most news_sweep_budget searches a run and "
     "searches each account on a cadence set by the relationship (news_sweep_cadence); "
     "due accounts beyond the budget are queued, not gaps. Run market_sweep.py --status "
     "and tell the user what the book needs a run at these cadences."),
    ("forecast_payload", "forecast page and segment_split", "2026-11-24",
     "the forecast page's layout, by-owner section and segment tables, and how the team "
     "splits its pipeline; the defaults reproduce the page you already have",
     "The defaults reproduce the forecast page you already had. segment_split is "
     "'unasked': ASK the user how the team splits its pipeline — by region, division or "
     "sector tagged in the CRM (crm), by the territory each owner covers (owner), or not "
     "at all (none) — and record it; never infer it. If your config describes a "
     "numbers-only page, no by-owner section or division tables in prose, set "
     "forecast_layout: numbers_only, forecast_by_rep: notes_only and "
     "forecast_segment_tables: true — prose does not switch them."),
]


def _load(src, name):
    import importlib.util
    path = os.path.join(src, "scripts", f"{name}.py")
    if not os.path.isfile(path):
        return None
    sys.path.insert(0, os.path.join(src, "scripts"))
    spec = importlib.util.spec_from_file_location(name, path)
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)
    return M


def config_keys(src, project, do_apply):
    """Config keys a release added with a default, brought into an existing config.md.

    A default that lives only in skill prose disappears whenever a scheduled prompt is
    rewritten — that is how one folder's news sweep vanished for three weeks. A key in
    config.md survives that, and the user can see and change it. So the upgrade adds any
    missing key, with its default, under its own heading; it never rewrites one present.
    The news_sweep_* keys arrived with template 2026-11-16, the forecast_* keys and
    segment_split with 2026-11-24."""
    rc = 0
    for name, pattern, since, why, after in CONFIG_KEY_OWNERS:
        M = _load(src, name)
        if M is None:
            continue
        miss = M.missing_config_keys(project)
        if miss is None:
            print(f"\n  config: no 00-Config/config.md — configure-project writes the "
                  f"{pattern} keys when it creates one.")
            return 0
        for q in ([] if (miss and do_apply) else  # printed after the keys are added
                  M.pending_questions(project) if hasattr(M, "pending_questions") else []):
            # Printed until answered: a key added on one upgrade and never asked about is
            # the same as no key.
            print(f"\n  ASK THE USER: {q} Record the answer in config.md.")
            rc = rc or 1
        if not miss:
            continue
        if not do_apply:
            print(f"\n  config: {len(miss)} {pattern} key(s) missing from config.md — "
                  f"--apply adds them with their defaults ({why}).")
            rc = 1
            continue
        M.add_config_keys(project)
        for q in (M.pending_questions(project) if hasattr(M, "pending_questions") else []):
            print(f"\n  ASK THE USER: {q} Record the answer in config.md.")
        print(f"\n  config: added {len(miss)} {pattern} key(s) to 00-Config/config.md with "
              f"their defaults ({', '.join(miss)}). {after}")
    return rc


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--check")
    ap.add_argument("--apply")
    ap.add_argument("--from", dest="src",
                    help="The .sales-system to upgrade from. Defaults to the one this "
                         "script lives in.")
    ap.add_argument("--no-migrate", action="store_true",
                    help="Skip the registry migration afterwards")
    ap.add_argument("--device-copy", dest="device_copy", action="store_true",
                    help="Install or refresh the folder's verified copy of the scripts, for a "
                         "split setup where the plugin is not on the machine the folder is on")
    ap.add_argument("--drop-device-copy", dest="drop_device_copy", action="store_true",
                    help="With --prune-scripts: also retire a device copy")
    ap.add_argument("--prune-scripts", dest="prune_scripts", action="store_true",
                    help="Retire the folder's leftover scripts/ directory, which nothing "
                         "reads since scripts moved into the plugin")
    a = ap.parse_args()

    project = os.path.abspath(a.check or a.apply or "")
    if not project:
        ap.print_help()
        return 2
    dst = os.path.join(project, ".sales-system")
    if not os.path.isdir(dst):
        print(f"error: {project} has no .sales-system — it's not set up yet. Run "
              f"configure-project instead.", file=sys.stderr)
        return 2

    # This file lives at <plugin>/skills/update-system/scripts/upgrade.py, so the
    # canonical layer is three levels up. Resolving it from the script's own location
    # rather than an environment variable means there is no way to run the wrong copy:
    # there is only one, and it ships with the skills it has to agree with.
    src = os.path.abspath(a.src) if a.src else os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))))), ".sales-system")
    if os.path.abspath(src) == os.path.abspath(dst):
        print(f"error: the source and the target are the same folder ({src}).",
              file=sys.stderr)
        return 2
    if not os.path.isdir(os.path.join(src, "schemas")):
        print(f"error: {src} doesn't look like a .sales-system — no schemas/ in it.\n"
              f"  Pass --from <plugin>/.sales-system if this script has been moved.",
              file=sys.stderr)
        return 2

    actions, has_baseline = plan(src, dst)
    legacy = legacy_scripts(dst)
    if a.check:
        rc = report(src, dst, actions, has_baseline, project, legacy)
        rc = config_keys(src, project, False) or rc
        if has_device_copy(dst):
            m = read_json(os.path.join(dst, DEVICE_MARKER), {}) or {}
            stale = [r for r in [os.path.join("scripts", f) for f in
                                 os.listdir(os.path.join(src, "scripts")) if f.endswith(".py")]
                     + ["CONVENTIONS.md"]
                     if not os.path.isfile(os.path.join(dst, r))
                     or sha(os.path.join(dst, r)) != sha(os.path.join(src, r))]
            print(f"\n  device copy: plugin {m.get('plugin_version', '?')}, template "
                  f"{m.get('template_version', '?')} — "
                  + (f"{len(stale)} file(s) behind this plugin; --apply refreshes them"
                     if stale else "current"))
            rc = rc or (1 if stale else 0)
        return rc

    report(src, dst, actions, has_baseline, project, [] if a.device_copy else legacy)
    rc = apply(src, dst, actions, migrate=not a.no_migrate, project=project)
    config_keys(src, project, True)
    if a.prune_scripts and a.drop_device_copy and has_device_copy(dst):
        os.rename(os.path.join(dst, DEVICE_MARKER),
                  os.path.join(dst, "scripts", "DEVICE-COPY.retired.json"))
        legacy = legacy_scripts(dst)
    elif a.device_copy or has_device_copy(dst):
        install_device_copy(src, dst)
        if a.prune_scripts:
            print("  --prune-scripts ignored: this folder runs on its device copy. Pass "
                  "--drop-device-copy as well if the plugin is now installed on this machine.")
        legacy = []
    if legacy:
        prune_scripts(dst, project) if a.prune_scripts else explain_legacy(legacy, dst,
                                                                          project)
    return rc


if __name__ == "__main__":
    sys.exit(main())
