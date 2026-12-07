"""Handle Usama's replies on GitHub issues (or his email replies to them).

On a reel preview issue:  /stop  /fix <note>  /approve
Anywhere:                 /status  /map  /lessons  /report  /idea <text>
                          /country <name>  /run  /bank
"""
import csv
import datetime as dt
import json
import os
import re
from pathlib import Path

import gh

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state"
LESSONS = STATE / "LESSONS.md"
REQUESTS = STATE / "requests.md"
IDEAS = STATE / "IDEA_BANK.md"
COUNTRIES = STATE / "COUNTRIES.csv"
PKT = dt.timezone(dt.timedelta(hours=5))


def now():
    return dt.datetime.now(dt.timezone.utc)


def stamp():
    return now().astimezone(PKT).strftime("%Y-%m-%d %H:%M")


def append(path, line):
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def read(path, limit=None):
    if not path.exists():
        return "(empty)"
    text = path.read_text(encoding="utf-8").strip()
    return text[-limit:] if limit else text


def queue_table():
    rows = []
    q = ROOT / "queue"
    for folder in sorted(p for p in q.iterdir() if p.is_dir()) if q.exists() else []:
        pj = folder / "post.json"
        if not pj.exists():
            continue
        cfg = json.loads(pj.read_text())
        state = "held" if not cfg.get("approved") else "ready"
        rows.append(f"| {cfg.get('post_after') or 'after /approve'} | {cfg.get('youtube', {}).get('title', folder.name)} "
                    f"| {cfg.get('meta', {}).get('country', '')} | {state} |")
    if not rows:
        return "Nothing in the queue."
    return "| Goes live | Title | Country | State |\n|---|---|---|---|\n" + "\n".join(rows)


def map_text():
    if not COUNTRIES.exists():
        return "No countries yet."
    with COUNTRIES.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return "No countries yet."
    groups = {}
    for r in rows:
        groups.setdefault(r.get("status", "?"), []).append(r)
    out = []
    for status in ("done", "planned", "skipped"):
        items = groups.pop(status, [])
        if items:
            out.append(f"**{status} ({len(items)})**")
            for r in items:
                extra = r.get("skip_reason") if status == "skipped" else r.get("subject")
                out.append(f"- {r.get('country')}: {extra or ''} {('(' + r['views'] + ' views)') if r.get('views') else ''}".rstrip())
    for status, items in groups.items():
        out.append(f"**{status} ({len(items)})**")
        out += [f"- {r.get('country')}" for r in items]
    return "\n".join(out)


def global_command(cmd, arg, number):
    if cmd == "status":
        gh.comment(number, f"**Queue**\n\n{queue_table()}\n\n**state.json**\n```json\n{read(STATE / 'state.json')[:3000]}\n```")
    elif cmd == "map":
        gh.comment(number, map_text()[:6000])
    elif cmd == "lessons":
        gh.comment(number, read(LESSONS)[:6000])
    elif cmd == "report":
        gh.comment(number, read(ROOT / "analytics" / "report.md")[:6000])
    elif cmd == "idea":
        if not arg:
            gh.comment(number, "Write the candidate after /idea, for example: /idea Ion Antonescu, Romania")
            return True
        append(IDEAS, f"- {dt.date.today()} [USAMA] {arg} (enters the next Arena as Pitch D)")
        gh.comment(number, "Saved. It goes into the next Arena as Pitch D.")
    elif cmd == "country":
        if not arg:
            gh.comment(number, "Write the country after /country, for example: /country Peru")
            return True
        append(REQUESTS, f"- [ ] {stamp()} /country {arg}")
        gh.comment(number, f"Logged. The next episode will be about {arg} (if a subject passes the selection gate).")
    elif cmd in ("run", "bank"):
        what = "/run (one extra cycle)" if cmd == "run" else "/bank (one extra reel for RESERVE)"
        append(REQUESTS, f"- [ ] {stamp()} {what}")
        gh.comment(number, f"Logged `{what}`. The next scheduled run will do it first.")
    else:
        return False
    return True


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    comment, issue = event["comment"], event["issue"]
    if comment["user"]["login"].lower() != os.environ["GITHUB_REPOSITORY_OWNER"].lower():
        return
    body = comment["body"].strip()
    first = body.splitlines()[0].strip() if body else ""
    m = re.match(r"^/(\w+)\b[:\s-]*(.*)$", first)
    if not m:
        return
    cmd, arg = m.group(1).lower(), m.group(2).strip()
    number = issue["number"]

    if global_command(cmd, arg, number):
        return
    if cmd not in ("stop", "fix", "approve"):
        gh.comment(number, "Unknown command. Use /stop, /fix, /approve, /status, /map, /lessons, /report, /idea, /country, /run or /bank.")
        return

    slug = re.search(r"<!-- slug:(.+?) -->", issue.get("body") or "")
    if not slug:
        gh.comment(number, "Could not find which reel this is.")
        return
    folder = ROOT / "queue" / slug.group(1)
    post_path = folder / "post.json"
    if not post_path.exists():
        gh.comment(number, "This reel is not in the queue any more (it may already be posted).")
        return

    cfg = json.loads(post_path.read_text())
    meta = cfg.setdefault("meta", {})
    if cmd == "approve":
        cfg["approved"] = True
        cfg["post_after"] = now().isoformat()
        cfg.pop("hold", None)
        if meta.get("sensitive"):
            meta["sensitive_approved_at"] = now().isoformat()
        post_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
        gh.comment(number, "Approved. It goes out within the next 30 minutes.")
        return

    cfg["approved"] = False
    cfg["hold"] = {"action": cmd, "note": arg, "at": now().isoformat()}
    post_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    append(LESSONS, f"- {dt.date.today()} USAMA /{cmd} on {meta.get('subject', slug.group(1))} "
                    f"({meta.get('country', '')}): {arg or '(no reason given)'}")
    if cmd == "stop":
        gh.comment(number, "Held. This reel will not be posted.")
        gh.close(number)
    else:
        gh.comment(number, f"Held for a fix: \"{arg}\". The next production run will remake it.")


if __name__ == "__main__":
    main()
