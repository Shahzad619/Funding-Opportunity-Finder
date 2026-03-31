# Funding Matcher

A Python script that automatically searches multiple funding sources for grants, funds, and sponsorship opportunities relevant to your open-source project. Run it regularly to stay on top of new funding calls without manually checking every site.

---

## What It Does

- Scrapes and fetches from five sources on every run:
  - **NLnet Foundation** — European grants for internet & open-source projects (up to €50 000)
  - **FLOSS/fund** — Grants for free/libre open-source software (up to $50 000)
  - **Open Collective** — Active fiscal-hosting funds looking for projects
  - **GitHub Sponsors** — Recurring sponsorships for open-source developers
  - **Awesome OSS Funding list** — Curated list of 50+ additional funders
- Filters all results against your **keyword list** (edit once, benefit forever)
- Prints every matched opportunity with Name, Amount, Deadline, Eligibility, and Apply Link
- Shows **"New Matches Since Last Run"** so you don't re-read things you've already seen
- Saves all matches to `funding_matches.json` between runs
- Optionally sends new matches via **Telegram bot** or **email**

---

## Quick Start

### 1. Install Dependencies

```bash
pip install requests beautifulsoup4 lxml
```

Or, if you're on Replit, these are already installed for you.

### 2. Customise Your Keywords

Open `funding_matcher.py` and edit the `KEYWORDS` list near the top:

```python
KEYWORDS = [
    "python",
    "automation",
    "file",
    "developer tools",
    # Add your own:
    "machine learning",
    "data pipeline",
    "game engine",
]
```

Keywords are case-insensitive and match anywhere in the opportunity's title, description, or tags. Partial matches work — `"automat"` matches `"automation"` and `"automated"`.

### 3. Run It

```bash
python funding_matcher.py
```

On the first run, every match is "new". On subsequent runs, only opportunities not seen before are shown in the **New Matches** section.

---

## Output Example

```
=================================================================
  Funding Matcher — Open Source Developer Funding Finder
  Run time : 2025-06-01 09:00 UTC
  Keywords : python, automation, file, developer tools, utilities...
=================================================================

Previous run: 4 saved match(es) found.

Fetching opportunities from all sources …

[Scraping] NLnet Foundation …
[Scraping] FLOSS/fund …
[Scraping] Open Collective …
[Scraping] GitHub Sponsors / opportunities …
[Scraping] Awesome OSS Funding list …

Fetched 87 total, 72 after deduplication.
Keyword-matched : 12 opportunities.

=================================================================
  ALL MATCHED OPPORTUNITIES (12)
=================================================================

  [NEW] ────────────────────────────────────────────────────────
  Name        : FLOSS/fund – General Grant
  Source      : FLOSS/fund
  Amount      : Up to $50,000 USD
  Deadline    : Rolling / see website
  Eligibility : FLOSS projects, individuals or organisations
  Apply       : https://floss.fund/
  Tags        : floss, free software, open source, grant

  ────────────────────────────────────────────────────────────
  Name        : Prototype Fund (Germany)
  ...

=================================================================
  NEW MATCHES SINCE LAST RUN (1)
=================================================================

  [NEW] ────────────────────────────────────────────────────────
  Name        : FLOSS/fund – General Grant
  ...

  Saved 12 match(es) to 'funding_matches.json'.
  Done.
```

---

## Optional: Telegram Notifications

Get a message in Telegram whenever new funding opportunities appear.

1. Create a bot via [@BotFather](https://t.me/botfather) and copy the token.
2. Start a chat with your bot, then find your Chat ID via `https://api.telegram.org/bot<TOKEN>/getUpdates`.
3. Set environment variables:

```bash
export TELEGRAM_TOKEN="123456:ABC-your-token-here"
export TELEGRAM_CHAT_ID="987654321"
```

On Replit, add these as **Secrets** (the padlock icon in the sidebar) instead of exporting them in the shell — secrets are more secure.

---

## Optional: Email Notifications

Get an email whenever new opportunities are found.

Set these environment variables (or Replit Secrets):

| Variable          | Example value              |
|-------------------|---------------------------|
| `EMAIL_SENDER`    | `me@gmail.com`            |
| `EMAIL_PASSWORD`  | `app-specific-password`   |
| `EMAIL_RECIPIENT` | `me@gmail.com`            |
| `EMAIL_SMTP_HOST` | `smtp.gmail.com` (default)|
| `EMAIL_SMTP_PORT` | `587` (default)           |

> **Gmail tip:** Use an [App Password](https://support.google.com/accounts/answer/185833) — not your main account password — and make sure 2FA is enabled.

---

## Running Automatically on Replit (Scheduled)

Replit lets you run a script on a schedule without any external cron service.

### Option A: Replit Scheduled Deployments

1. Click **Deploy** in the top-right of your Replit workspace.
2. Choose **Scheduled** as the deployment type.
3. Set the command to `python funding_matcher.py`.
4. Pick your schedule (e.g. every day at 9 am).
5. Deploy — Replit will run the script automatically on that schedule.

### Option B: Keep-Alive + Sleep Loop (Free tier)

Add this wrapper at the bottom of your script (or in a separate `run_loop.py`):

```python
import time, subprocess
while True:
    subprocess.run(["python", "funding_matcher.py"])
    time.sleep(86400)  # sleep 24 hours
```

Run `run_loop.py` as the main Replit workflow command.

### Option C: GitHub Actions (free, reliable)

```yaml
# .github/workflows/funding_matcher.yml
name: Funding Matcher
on:
  schedule:
    - cron: '0 9 * * 1'   # every Monday at 09:00 UTC
  workflow_dispatch:        # also allows manual trigger
jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - run: pip install requests beautifulsoup4 lxml
      - run: python funding_matcher.py
        env:
          TELEGRAM_TOKEN: ${{ secrets.TELEGRAM_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
```

Commit the file and add your secrets in the GitHub repository settings.

---

## Saved Data — `funding_matches.json`

Every run saves all keyword-matched opportunities to `funding_matches.json`:

```json
{
  "last_run": "2025-06-01T09:00:00",
  "total": 12,
  "matches": [
    {
      "id": "948271930481",
      "name": "FLOSS/fund – General Grant",
      "amount": "Up to $50,000 USD",
      "deadline": "Rolling / see website",
      "eligibility": "FLOSS projects, individuals or organisations",
      "apply_link": "https://floss.fund/",
      "source": "FLOSS/fund",
      "tags": ["floss", "free software", "open source", "grant"],
      "description": "...",
      "found_at": "2025-06-01T09:00:00"
    }
  ]
}
```

This file is how the script knows what is "new" versus previously seen. Do not delete it between runs if you want the diff to work correctly.

---

## Customising Further

| What you want to change | Where to change it |
|---|---|
| Your search keywords | `KEYWORDS` list at the top of `funding_matcher.py` |
| Delay between requests | `REQUEST_DELAY` constant |
| Output file name | `MATCHES_FILE` constant |
| Add a new funding source | Write a new `scrape_*()` function and add it to `run_all_scrapers()` |
| Change notification format | Edit `build_summary_text()` |

---

## Requirements

- Python 3.10+
- `requests`
- `beautifulsoup4`
- `lxml`

Install with:

```bash
pip install requests beautifulsoup4 lxml
```

---

## Disclaimer

Web scrapers can break when sites change their HTML structure. If a scraper stops returning results, check the site manually and update the CSS selectors in the relevant `scrape_*()` function. The Open Collective scraper uses their official GraphQL API and is the most stable.
