# Dark History Autopost

Instagram **@evilpers**, series "The Cruelest Person in Every Country": one stickman history reel a day, made by a Claude scheduled task that runs the council in `COUNCIL.md`, and posted by GitHub Actions. Instagram only for now; YouTube Shorts can be switched on later. No server, no card.

## How it works

| Step | Who | When |
|---|---|---|
| Research, Arena, fact sheet, script, critique, render, review, posting pack | Claude scheduled task (`SCHEDULED_TASK.md`) | Daily 16:23 Pakistan time |
| Preview email (a GitHub issue with the reel, sources and captions) | `notify.py` | As soon as the reel lands in `queue/` |
| `/stop`, `/fix`, `/approve` and the other commands | `command.py` | When you reply to the email or comment on the issue |
| Post to Instagram (and YouTube once switched on) | `post.py` | Every 30 minutes, once `post_after` has passed |
| Views, likes, saves, shares, watch time and comments | `stats.py` | Daily 07:45 Pakistan time |

Do nothing and the reel posts at its slot. Sensitive picks are the exception: they post only after you reply `/approve`.

## Commands (reply to the preview email or comment on any issue)

| Command | Effect |
|---|---|
| `/stop` | Do not post this reel |
| `/fix <note>` | Hold it; the next run remakes it with your note |
| `/approve` | Post now (also the yes for a sensitive pick) |
| `/status` | Queue + `state/state.json` |
| `/map` | Countries done, planned and skipped |
| `/lessons` | `state/LESSONS.md` |
| `/report` | `analytics/report.md` (7-day report) |
| `/idea <name, country>` | Your candidate enters the next Arena as Pitch D |
| `/country <name>` | Force the country for the next episode |
| `/run` | One extra cycle on the next run |
| `/bank` | One extra reel for `RESERVE/` |

## One-time setup

1. **Create the repo.** On GitHub (account `yomin1832008-dev`) create a **public** repo named `darkhistory-autopost` and upload every file and folder from this package, including the hidden `.github` folder. It must be public: Instagram downloads the video from its public GitHub link, and Actions minutes are free for public repos.
2. **Let Claude push.** Install the Claude GitHub App on this repo: https://github.com/apps/claude/installations/select_target
3. **Issues on.** Settings > General > Features > Issues ticked. Then Watch > All Activity on the repo, so the preview issues reach your email.
4. **Workflow permissions.** Settings > Actions > General > Workflow permissions > "Read and write permissions".
5. **Instagram token (@evilpers).** The page posts through the Instagram Graph API, the same way Fablestick does:
   - In the Instagram app, make @evilpers a Professional account (Settings > Account type and tools > Switch to professional account > Creator or Business).
   - In Meta Business Suite (business.facebook.com), add @evilpers under Settings > Accounts > Instagram accounts.
   - In Business settings > Users > System users, open your system user (or create one, Admin), click "Assign assets", pick @evilpers and give it full control.
   - On the same system user click "Generate new token", choose your Meta app, and tick `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`, `instagram_manage_comments`, `pages_show_list`, `business_management`. Set the expiry to "Never".
   - In the GitHub repo add it as the secret `IG_ACCESS_TOKEN` (Settings > Secrets and variables > Actions). `IG_USER_ID` is optional: the first post finds it and logs it.
   - Keep this token separate from the Fablestick one, so each page has its own.
6. **YouTube (later, optional).** Create the channel, enable "YouTube Data API v3" in Google Cloud and make a Desktop OAuth client (your existing project works). On your Mac run `python3 get_youtube_token.py`, sign in with the channel's account, then add `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN` as secrets and change `"platforms"` in `state/state.json` to `["instagram", "youtube"]`. Until Google approves the project's YouTube API audit, API uploads stay private.
7. **TikTok** stays manual: the daily report gives you the caption.
8. **Test.** Actions > "Post approved reels" > Run workflow. It should finish green with "No queue" style messages. Then tell Claude to switch on the daily run.

## Notes

- The daily run keeps every claim double-sourced in `state/FACTS/<country>.md`; the preview email links to it.
- Instagram first comments (the sources) and TikTok are posted by hand; the daily report gives you the text.
- GitHub pauses scheduled workflows after 60 days with no commits. Posting creates commits, so this only matters if posting stops.
- Video files stay in git history, so the repo grows. After roughly 150 reels, start a fresh repo.
