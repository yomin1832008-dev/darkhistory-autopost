"""Open one GitHub issue per new reel in queue/ so the owner gets a preview email.

The owner replies to that email (or comments on the issue) with:
  /stop               -> the reel is held and will not go out
  /fix what to change -> held, and the next production run remakes it
  /approve            -> post it now (also the yes for a sensitive pick)
Doing nothing means the reel goes out at its slot.
"""
import datetime as dt
import json
import os
from pathlib import Path

import gh

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue"
REPO = os.environ.get("GITHUB_REPOSITORY", "")
SHA = os.environ.get("GITHUB_SHA", "main")
OWNER = REPO.split("/")[0] if REPO else ""
PKT = dt.timezone(dt.timedelta(hours=5))


def raw(path):
    return f"https://raw.githubusercontent.com/{REPO}/{SHA}/{path.relative_to(ROOT).as_posix()}"


def blob(path):
    return f"https://github.com/{REPO}/blob/main/{path.relative_to(ROOT).as_posix()}"


def when_text(value):
    if not value:
        return "only after you reply /approve"
    t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=PKT)
    pk = t.astimezone(PKT).strftime("%a %d %b, %I:%M %p")
    ny = t.astimezone(dt.timezone(dt.timedelta(hours=-5))).strftime("%I:%M %p")
    return f"{pk} Pakistan time (about {ny} New York)"


def main():
    if not QUEUE.exists():
        return
    for folder in sorted(p for p in QUEUE.iterdir() if p.is_dir()):
        post_path, state_path = folder / "post.json", folder / "status.json"
        if not post_path.exists() or not (folder / "video.mp4").exists():
            continue
        state = json.loads(state_path.read_text()) if state_path.exists() else {}
        if state.get("issue"):
            continue
        cfg = json.loads(post_path.read_text())
        yt, ig, meta = cfg.get("youtube", {}), cfg.get("instagram", {}), cfg.get("meta", {})
        sensitive = bool(meta.get("sensitive"))
        body = [
            f"@{OWNER} new @evilpers reel is ready.",
            "",
        ]
        if sensitive:
            body += ["**SENSITIVE PICK:** this subject is linked to a dispute that is still active today. "
                     "It will NOT post until you reply `/approve`.",
                     f"Why it is flagged: {meta.get('sensitive_reason', '')}", ""]
        body += [
            f"**Goes live:** {when_text(None if sensitive else cfg.get('post_after'))}",
            f"**Platforms:** {', '.join(cfg.get('platforms', []))}",
            "",
            f"**Watch the reel:** {raw(folder / 'video.mp4')}",
        ]
        cover = folder / "cover.jpg"
        if cover.exists():
            body += ["", f"![cover]({raw(cover)})"]
        body += [
            "",
            f"**Country:** {meta.get('country', '')}",
            f"**Subject:** {meta.get('subject', '')} ({meta.get('years', '')})",
            f"**Status check:** {meta.get('status', '')}",
            f"**Arena:** {meta.get('arena_score', '')} | **Reviewer:** {meta.get('review_score', '')}",
            f"**Why this country:** {meta.get('why', '')}",
        ]
        facts = meta.get("fact_sheet")
        if facts and (ROOT / facts).exists():
            body += [f"**Fact sheet (every claim with 2 sources):** {blob(ROOT / facts)}"]
        sources = meta.get("sources") or []
        if sources:
            body += ["", "**Sources:**"] + [f"- {s}" for s in sources[:12]]
        body += [
            "", "**YouTube title:** " + yt.get("title", ""),
            "", "**Instagram caption:**", "```", ig.get("caption", ""), "```",
            "", "**First comment (sources):**", "```", meta.get("first_comment", ""), "```",
            "", "---",
            ("**Reply `/approve`** to post it. Without it this reel never goes out." if sensitive else
             "**Do nothing** and it posts automatically at the time above."),
            "Reply to this email (or comment here) with:",
            "- `/stop` to hold it",
            "- `/fix what to change` to hold it and get a remade version",
            "- `/approve` to post it now",
            "- also anywhere: `/status`, `/map`, `/lessons`, `/report`, `/idea <name, country>`, `/country <name>`, `/run`, `/bank`",
            f"<!-- slug:{folder.name} -->",
        ]
        title = yt.get("title") or folder.name
        number = gh.create_issue(f"[{'Sensitive' if sensitive else 'Reel'}] {title}", "\n".join(body),
                                 ["reel", "sensitive"] if sensitive else ["reel"])
        state["issue"] = number
        state_path.write_text(json.dumps(state, indent=2) + "\n")
        print(f"[{folder.name}] preview issue #{number}")


if __name__ == "__main__":
    main()
