# Muse Deal Radar

<p align="center">
  <a href="README.md"><b>English</b></a> · <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <strong>Self-hosted AI subscription and free-credit monitor built for Meta Muse. It tracks first-hand offers, filters out what you can't claim, and queues safe deals for Muse to claim with your logged-in browser.</strong>
</p>

<p align="center">
  <a href="https://github.com/feiyu-labs/muse-deal-radar/actions/workflows/ci.yml"><img src="https://github.com/feiyu-labs/muse-deal-radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License"></a>
  <img src="https://img.shields.io/badge/backend-Python%203%20stdlib-success" alt="Python stdlib">
  <img src="https://img.shields.io/badge/frontend-React%2019%20%2B%20Tailwind%204-38bdf8" alt="React 19">
</p>

<p align="center">
  <a href="#features">Features</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#deploy-on-meta-muse">Deploy on Meta Muse</a> ·
  <a href="#muse-auto-claim-workflow">Auto-claim queue</a> ·
  <a href="#security">Security</a>
</p>

<p align="center">
  <img src="docs/screenshot-light.png" alt="Muse Deal Radar dashboard" width="840" />
</p>

## What it does

Muse Deal Radar watches official AI release feeds, developer communities, and live web search so you see new AI subscriptions, free API credits, cloud credits, and card promos before they run out.

It runs as a single Python 3 server with zero third-party Python dependencies. Drop it into your Meta Muse VM, pin `http://127.0.0.1:8787` as a Space, and let Muse work through the claim queue using the accounts you already signed into.

| | |
|:---|:---|
| **Backend** | Python 3.10+ standard library + SQLite (WAL), zero `pip` packages |
| **Frontend** | React 19, TypeScript, Tailwind CSS v4, Framer Motion (prebuilt in `web/dist`) |
| **Search & sleep-proofing** | First-hand RSS/APIs + Keenable 1.0 live search & free cloud Monitors v2 |
| **License** | MIT |

## Features

- **Checks first-hand sources before deals hit forums.** Pulls `e-acc.ai`, `releases.fru.dev`, GitHub Releases Atom, Hacker News, Keenable 1.0 real-time search, optional Exa semantic search, and an optional community baseline feed.
- **Survives Meta Muse VM sleep at zero extra cost.** Activates Keenable's free Cloud Monitors v2 so scheduled scans keep running in the cloud while your VM sleeps, then syncs missed results on wakeup.
- **Ranks offers by what you can actually claim.** Scores each deal on both offer value and your personal profile (region, foreign card, `.edu` email, KYC preference, and active tracks), pushing region-locked noise to the bottom.
- **Cleans links and keeps original proof.** Strips `utm_*`, `ref`, and `aff` tracking parameters, flags prize pools and auto-renew trials, and stores a live quote from the official page instead of guessing terms.
- **Queues safe deals for Muse to claim by priority.** Assigns `P0`/`P1`/`P2` priority and separates safe free claims from sensitive offers. Deals requiring a card, KYC, login, or a CAPTCHA stop at an approval gate so you stay in control.
- **Reminds you before free trials charge your card.** Log any claimed trial with its renewal date and card hint; the dashboard flags anything renewing within 3 days.
- **Polishes English listings into short Chinese cards.** Strips raw Markdown tables and summarizes raw English entries into concise Chinese titles and one-line descriptions (uses optional `DEEPSEEK_API_KEY` when set, with a built-in zero-dependency fallback).

## Quick start

```bash
git clone https://github.com/feiyu-labs/muse-deal-radar.git
cd muse-deal-radar

# Optional: enables live web search, live page verification, and free cloud monitors
export KEENABLE_API_KEY="your_keenable_key"

python3 backend/server.py --port 8787
```

Open `http://127.0.0.1:8787`. The server starts with a 30-minute AI fast lane, a 2-hour full sweep, and a 6-hour liveness re-check.

## Deploy on Meta Muse

In a real Meta Muse Secure VM (`systemd-nspawn` without `crontab` or `systemd --user`), the cleanest split is:

1. **Keep secrets in Meta Muse Secure Vault** (as a Keenable custom connector) — never paste keys into chat or `.env`.
2. **Run this repo as your local sensor & queue engine** on `127.0.0.1:8787` via system-level `systemd` (supported by `bash muse/deploy_to_muse.sh` when run as root) plus a Muse scheduled health check.
3. **Feed connector results into the engine** via `POST http://127.0.0.1:8787/api/deals/batch` or `python3 backend/cli.py ingest-stdin` for dedup, tracking-param stripping, Chinese polishing, and dual scoring.
4. **Build a native Meta Muse Space** backed by `http://127.0.0.1:8787/api/*` (while keeping the bundled React dashboard for local/ops preview).

Copy the ready-to-use prompt from [muse/MUSE_BOOTSTRAP_PROMPT.md](muse/MUSE_BOOTSTRAP_PROMPT.md) and load [muse/SKILL.md](muse/SKILL.md). By default, the profile starts conservatively (AI deals only, no foreign card or KYC assumed) until you confirm your own eligibility.

## Muse auto-claim workflow

Once you've signed into your usual accounts inside Muse's browser, click **派给 Muse** on any card (or **一键派给 Muse** for all high-fit, card-free deals). Muse uses the built-in CLI to process tasks in priority order:

```bash
python3 backend/cli.py queue-next
python3 backend/cli.py queue-update <deal_id> --status running --log "Checking login state"
python3 backend/cli.py queue-update <deal_id> --status done --log "Claimed $25 credit" --renew-at 2027-01-16 --monthly-cost "$20/mo"
```

If Muse hits an expired session, CAPTCHA, payment page, or KYC prompt, it sets the status to `needs_approval` and notifies you to take over in the browser.

## Security

- Binds to `127.0.0.1` by default and restricts CORS to localhost origins.
- Validates all submitted URLs against SSRF before fetching (blocks `localhost`, private networks, and cloud metadata IPs such as `169.254.169.254`).
- Keeps all API keys in environment variables or a `600`-permission `.env` file, never inside the database or frontend bundle.

## Development & tests

```bash
# Run backend & API integration tests
python3 -m unittest discover -s tests -v

# Rebuild frontend after editing web/src
cd web && npm install && npm run build
```
