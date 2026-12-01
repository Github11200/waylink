# Waylink

Map your Instagram network. Paste a link to your profile. Waylink fetches your followers and following, then theirs, and so on. It draws everyone as a live, interactive 2D graph, like the Notion or Obsidian graph view.

Everything runs on your machine. The crawled graph is saved in `data/graph.db` (SQLite), and your login session is saved in `data/session.json`.

## Quick start

On macOS or Linux, open a terminal and run:

```bash
curl -fsSL https://raw.githubusercontent.com/Github11200/waylink/main/install.sh | bash
```

This downloads the project into `~/waylink` and installs the `waylink` command in `~/.local/bin`. Type `waylink` to start the app locally. Make sure `~/.local/bin` is on your PATH; if it isn't, add `export PATH="$HOME/.local/bin:$PATH"` to your shell configuration and open a new terminal. Git and uv do not need to be installed; if uv is missing, the installer places it inside the project directory using the official uv installer. The command needs curl, tar, an internet connection, and a compatible desktop browser. It will not overwrite an existing directory or command. To choose a different location, run `curl -fsSL https://raw.githubusercontent.com/Github11200/waylink/main/install.sh | WAYLINK_INSTALL_DIR="$HOME/my-waylink" bash`. Review the installer at the URL above before running it.

On Windows, run this in PowerShell:

```powershell
irm https://raw.githubusercontent.com/Github11200/waylink/main/install.ps1 | iex
```

It downloads Waylink to `~/waylink` and installs uv there if needed. Review `install.ps1` before running it. To run Waylink again, use `powershell -NoProfile -ExecutionPolicy Bypass -File "$HOME/waylink/start.ps1"`. The Windows setup has not yet been verified on a Windows machine.

Run `./start.sh` to install dependencies as needed and start the app. This requires [uv](https://docs.astral.sh/uv/getting-started/installation/).

Or run the commands manually:

```bash
uv sync
cp .env.example .env      # optional: add IG_USERNAME / IG_PASSWORD or IG_SESSIONID
uv run waylink            # opens http://127.0.0.1:8765
```

1. Click **Log in**, or just start a crawl and Waylink logs in when it needs to.
   - With `IG_USERNAME`/`IG_PASSWORD` in `.env`, a browser window opens and fills in your details. If Instagram asks for 2FA or a "was this you?" check, finish it in that window.
   - With `IG_SESSIONID` in `.env`, no browser is needed. To get the value: in a browser where you're logged in, open DevTools → Application → Cookies → `instagram.com` and copy the `sessionid` value.
   - With neither set, the window opens and you log in by hand.
   - After you log in once, the session is reused until Instagram expires it.
2. Paste your profile link (`https://www.instagram.com/yourname/`) and click **Start crawl**.
3. The graph fills in as accounts are crawled. You can stop at any time. Starting again picks up where you left off.

The login window uses your installed Chromium, Chrome or Brave. If none is found, set `BROWSER_PATH` in `.env` or run `uv run playwright install chromium`.

## How it's fast

Waylink doesn't click the Followers button and scroll the popup. It calls the same JSON endpoints that the popup uses. Each request returns about 100 accounts, and requests run in parallel over HTTP/2 using your logged-in session. Crawl order is breadth-first: accounts closest to you go first. Among those, accounts already linked to the most people in the graph go first, so the interesting overlaps show up early.

### Fetch settings (Account & crawling)

| Setting | Default | What it does |
|---|---|---|
| Max per list | 1000 | Cap on each followers or following list. Keeps big accounts from adding thousands of strangers. |
| Parallel requests | 4 | Number of requests in flight at once |
| Delay | 300 ms | Minimum gap between request starts, with random jitter |
| Skip verified | on | Don't expand celebrity or brand accounts |

Private accounts you don't follow are skipped, because Instagram doesn't let you see their lists.

### ⚠️ Rate limits

Instagram limits how many follower-list requests one account can make. If you push the settings too hard, you'll see **"Rate limited… pausing N min"**. Waylink then waits, doubling the wait each time up to 30 minutes, and resumes on its own. Hammering past that can get your account temporarily restricted or sent to a security checkpoint.

Automated scraping is against Instagram's Terms of Use, so use this on your own account at your own risk. For a few hundred accounts, the defaults are a reasonable balance. If you hit limits often, lower **Parallel requests** or raise the delay.

## Using it — "Maps for your Instagram"

- **From / To.** From defaults to you.
  - **To left empty:** the map shows From's followers & following, listed in the sidebar with filters for Mutual, Following and Followers.
  - **To filled in:** press **Go** to get directions. Bidirectional Dijkstra searches from both people and finds the best known route at any degree, plus up to two alternatives that avoid the best route's middle people.
  - **Route lines:** mutual follows count as shorter steps than one-way follows. On the map, solid lines are mutual and dashed lines are one-way.
- **No route yet?** **Search Deeper** fetches the lists of about 8 people closest to both ends, then tries again. Repeat it to search further out, with no fixed degree limit. Routes still depend on connections the service exposes.
- **Click anyone** to open their card:
  - **Directions:** route to them.
  - **Expand:** fetch their followers and following. Right-clicking a node does the same.
  - **Start here:** make them the From.
  - **Profile:** open their Instagram page.
- **Degree colors:** you, then 1st, 2nd, 3rd, 4th and 5th+, computed live from whoever is in From. Click a row in the legend to hide that degree.
- **Map options** (layers button):
  - **Color by:** degree or auto-detected friend groups.
  - **Also show people linked to N+ expanded accounts:** set it to 0 to show only direct connections.
  - **Show names:** toggle names on the map; your choice is saved in your browser.
  - **Max people drawn**, **mutual lines only**, **light/dark mode**, and **export to JSON**.
- **Account & crawling** (the chip at the top of the sidebar): sign in and out, fetch settings, auto-explore, and erase the graph.
- **Shortcuts:** `/` jumps to the To field and `Esc` goes back. The URL keeps `#from=…&to=…`, so routes can be bookmarked.

## Project layout

```
instagraph/
  server.py      FastAPI app + endpoints
  crawler.py     concurrent BFS crawl
  ig_client.py   Instagram web-API client (pacing, retries, rate-limit backoff)
  auth.py        session loading / Playwright login
  db.py          SQLite graph storage
  static/        the web UI (force-graph, vendored, so it works offline)
```

## LinkedIn

Choose **LinkedIn**, then **Sign In**. The same browser login used for Instagram
opens LinkedIn; finish signing in and any security check there. The app saves
that session locally, selects your account, and loads your connections into the
same map and sidebar. Later launches reuse the saved session. Sign Out removes it.
Optional `LINKEDIN_USERNAME` and `LINKEDIN_PASSWORD` in `.env` enable autofill.

LinkedIn uses the shared session manager, paced HTTP transport, crawler, SQLite
graph, and UI. Its adapter reads the Dash connections endpoint and resolves
normalized profile references. Your full direct connection list loads page by page;
records with no readable profile details remain labeled as unavailable members.
Click **Expand** to load another member's connections that LinkedIn exposes to your
account. Paste a profile URL into **To** and press **Go** to resolve the profile,
load missing endpoint connections, and search for a path. **Search Deeper** expands
nearby profiles when no path has been found yet. Member searches load up to 1,000
visible results per profile and mark capped lists as partial. Hidden connections
and reporting relationships are not inferred.
Rate limits pause and retry; expired sessions ask you to sign in again.

The replacement uses `linkedin-graph.db` and `linkedin-session-v2.json`. Old import
and cookie-paste code is removed; old local data files are left untouched and unused.
Instagram's database and session remain separate.

Run tests with `uv run python -m unittest discover -s tests -v`.
