#!/usr/bin/env python3
"""
funding_matcher.py
------------------
A personal funding opportunity finder for open-source developers.

Scrapes and fetches from multiple funding sources, matches opportunities
against your keywords, saves new matches, and optionally notifies via
Telegram or email.

Usage:
    python funding_matcher.py

Customise:
    - Edit KEYWORDS below to match your project focus.
    - Set TELEGRAM_TOKEN / TELEGRAM_CHAT_ID env vars for Telegram alerts.
    - Set EMAIL_* env vars for email alerts.
"""

import json
import os
import re
import smtplib
import sys
import time
from datetime import datetime
from email.mime.text import MIMEText
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# CONFIGURATION — edit these to match your project
# ---------------------------------------------------------------------------

# Keywords (case-insensitive) used to match funding opportunities.
# Add as many as you like. Partial matches work (e.g. "automat" matches
# "automation" and "automated").
KEYWORDS = [
    "python",
    "automation",
    "file",
    "developer tools",
    "developer utility",
    "utilities",
    "open source",
    "open-source",
    "small project",
    "tooling",
    "CLI",
    "command-line",
    "productivity",
]

# File where matched opportunities are persisted between runs.
MATCHES_FILE = "funding_matches.json"

# Seconds to wait between HTTP requests (be polite to servers).
REQUEST_DELAY = 1.5

# Optional: Telegram bot notification
# Set TELEGRAM_TOKEN and TELEGRAM_CHAT_ID in your environment variables.
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

# Optional: Email notification (uses Gmail SMTP by default; adjust as needed)
# Set EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECIPIENT in your environment vars.
EMAIL_SENDER = os.environ.get("EMAIL_SENDER", "")
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD", "")
EMAIL_RECIPIENT = os.environ.get("EMAIL_RECIPIENT", "")
EMAIL_SMTP_HOST = os.environ.get("EMAIL_SMTP_HOST", "smtp.gmail.com")
EMAIL_SMTP_PORT = int(os.environ.get("EMAIL_SMTP_PORT", "587"))

# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; FundingMatcher/1.0; "
        "+https://github.com/your-username/funding-matcher)"
    )
}


def fetch(url: str, timeout: int = 15) -> requests.Response | None:
    """Fetch a URL and return the response, or None on failure."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        return resp
    except requests.RequestException as exc:
        print(f"  [WARNING] Could not fetch {url}: {exc}")
        return None


def soup(response: requests.Response) -> BeautifulSoup:
    """Parse an HTTP response into a BeautifulSoup object."""
    return BeautifulSoup(response.text, "lxml")


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

def make_opportunity(
    name: str,
    amount: str,
    deadline: str,
    eligibility: str,
    apply_link: str,
    source: str,
    tags: list[str] | None = None,
    description: str = "",
) -> dict:
    """Return a normalised opportunity dictionary."""
    return {
        "id": _stable_id(name, apply_link),
        "name": name.strip(),
        "amount": amount.strip() if amount else "Not specified",
        "deadline": deadline.strip() if deadline else "Not specified",
        "eligibility": eligibility.strip() if eligibility else "Not specified",
        "apply_link": apply_link.strip(),
        "source": source,
        "tags": tags or [],
        "description": description.strip(),
        "found_at": datetime.utcnow().isoformat(),
    }


def _stable_id(name: str, url: str) -> str:
    """Create a short stable identifier from name + URL."""
    raw = f"{name.lower()}::{url.lower()}"
    return str(abs(hash(raw)))[:12]


# ---------------------------------------------------------------------------
# Keyword matching
# ---------------------------------------------------------------------------

def matches_keywords(opportunity: dict, keywords: list[str]) -> bool:
    """Return True if any keyword appears in the opportunity's searchable text."""
    searchable = " ".join([
        opportunity.get("name", ""),
        opportunity.get("description", ""),
        " ".join(opportunity.get("tags", [])),
        opportunity.get("eligibility", ""),
    ]).lower()

    for kw in keywords:
        if kw.lower() in searchable:
            return True
    return False


# ---------------------------------------------------------------------------
# Scrapers
# ---------------------------------------------------------------------------

def scrape_nlnet() -> list[dict]:
    """
    Fetch open calls from NLnet Foundation (https://nlnet.nl/themes/).
    NLnet funds internet/open-source projects; each theme has a call.
    """
    print("[Scraping] NLnet Foundation …")
    opportunities: list[dict] = []

    resp = fetch("https://nlnet.nl/themes/")
    if not resp:
        return opportunities

    bs = soup(resp)
    cards = bs.select("article.project, div.grant-item, .theme-item, article")

    if not cards:
        cards = bs.find_all("a", href=re.compile(r"/[A-Z]"))

    for card in cards[:30]:
        link_tag = card.find("a", href=True) if card.name != "a" else card
        if not link_tag:
            continue

        href = link_tag.get("href", "")
        if not href.startswith("http"):
            href = "https://nlnet.nl" + href

        title_text = link_tag.get_text(strip=True) or card.get_text(strip=True)[:80]
        if not title_text or len(title_text) < 5:
            continue

        opp = make_opportunity(
            name=title_text,
            amount="Up to €50,000",
            deadline="See page",
            eligibility="Open source projects, global",
            apply_link=href,
            source="NLnet Foundation",
            tags=["open source", "internet", "nlnet"],
            description=card.get_text(separator=" ", strip=True)[:200],
        )
        opportunities.append(opp)

    time.sleep(REQUEST_DELAY)
    return opportunities


def scrape_floss_fund() -> list[dict]:
    """
    Fetch grants from FLOSS/fund (https://floss.fund/).
    Funds free/libre open-source software projects.
    """
    print("[Scraping] FLOSS/fund …")
    opportunities: list[dict] = []

    resp = fetch("https://floss.fund/")
    if not resp:
        return opportunities

    bs = soup(resp)

    name = "FLOSS/fund – General Grant"
    amount = "Up to $50,000 USD"
    deadline = "Rolling / see website"
    eligibility = "FLOSS projects, individuals or organisations"
    description = " ".join(bs.get_text(separator=" ").split())[:300]

    opp = make_opportunity(
        name=name,
        amount=amount,
        deadline=deadline,
        eligibility=eligibility,
        apply_link="https://floss.fund/",
        source="FLOSS/fund",
        tags=["floss", "free software", "open source", "grant"],
        description=description,
    )
    opportunities.append(opp)

    extra_links = bs.select("a[href*='apply'], a[href*='grant'], a[href*='fund']")
    for link in extra_links[:5]:
        href = link.get("href", "")
        if not href.startswith("http"):
            href = "https://floss.fund" + href
        text = link.get_text(strip=True)
        if text and len(text) > 5 and href != "https://floss.fund/":
            opportunities.append(make_opportunity(
                name=f"FLOSS/fund – {text}",
                amount="See page",
                deadline="See page",
                eligibility="FLOSS projects",
                apply_link=href,
                source="FLOSS/fund",
                tags=["floss", "open source"],
            ))

    time.sleep(REQUEST_DELAY)
    return opportunities


def scrape_open_collective() -> list[dict]:
    """
    Fetch funding opportunities from Open Collective fiscal hosting funds.
    Uses the public Open Collective API to find active collectives that are
    looking for open-source projects to fund.
    """
    print("[Scraping] Open Collective …")
    opportunities: list[dict] = []

    api_url = (
        "https://api.opencollective.com/graphql/v2"
    )
    query = """
    {
      accounts(
        type: [FUND, ORGANIZATION],
        limit: 30,
        isActive: true
      ) {
        nodes {
          name
          slug
          description
          website
          tags
          stats {
            balance { value currency }
          }
        }
      }
    }
    """

    try:
        resp = requests.post(
            api_url,
            json={"query": query},
            headers={**HEADERS, "Content-Type": "application/json"},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        nodes = data.get("data", {}).get("accounts", {}).get("nodes", [])

        for node in nodes:
            name = node.get("name", "Unknown")
            slug = node.get("slug", "")
            desc = node.get("description") or ""
            tags = node.get("tags") or []
            site = node.get("website") or f"https://opencollective.com/{slug}"
            balance_obj = (node.get("stats") or {}).get("balance") or {}
            balance_val = balance_obj.get("value", 0)
            currency = balance_obj.get("currency", "USD")
            amount = (
                f"{currency} {balance_val:,.0f} available"
                if balance_val else "Amount not listed"
            )

            opp = make_opportunity(
                name=f"Open Collective: {name}",
                amount=amount,
                deadline="Rolling",
                eligibility="Open source projects / fiscal sponsorship",
                apply_link=site,
                source="Open Collective",
                tags=tags,
                description=desc[:200],
            )
            opportunities.append(opp)

    except Exception as exc:
        print(f"  [WARNING] Open Collective API error: {exc}")

    time.sleep(REQUEST_DELAY)
    return opportunities


def scrape_github_sponsors_opportunities() -> list[dict]:
    """
    GitHub Sponsors does not expose a public API for discovering who to sponsor.
    Instead, this fetches the GitHub Sponsors "Explore" page and the
    GitHub README: awesome-oss-funding list for guidance.
    """
    print("[Scraping] GitHub Sponsors / opportunities …")
    opportunities: list[dict] = []

    resp = fetch("https://github.com/sponsors/explore")
    if resp:
        bs = soup(resp)
        cards = bs.select("[data-hovercard-type='user'], .sponsorable-item, .d-flex.flex-items-center")
        for card in cards[:20]:
            link = card.find("a", href=True)
            if not link:
                continue
            href = link.get("href", "")
            if not href.startswith("http"):
                href = "https://github.com" + href
            title = link.get_text(strip=True) or href
            if len(title) < 3:
                continue
            opp = make_opportunity(
                name=f"GitHub Sponsors: {title}",
                amount="Variable (monthly sponsor income)",
                deadline="Ongoing",
                eligibility="Open source developers",
                apply_link=href,
                source="GitHub Sponsors",
                tags=["github", "sponsors", "recurring"],
                description=card.get_text(separator=" ", strip=True)[:200],
            )
            opportunities.append(opp)

    opportunities.append(make_opportunity(
        name="GitHub Sponsors – Set up sponsorship for your project",
        amount="Variable (monthly sponsor income)",
        deadline="Ongoing / no deadline",
        eligibility="Open source developers with a GitHub account",
        apply_link="https://github.com/sponsors",
        source="GitHub Sponsors",
        tags=["github", "sponsors", "recurring", "open source"],
        description=(
            "GitHub Sponsors lets the community support open-source developers "
            "and projects financially. Set up a sponsor profile, add tiers and goals."
        ),
    ))

    time.sleep(REQUEST_DELAY)
    return opportunities


def scrape_awesome_oss_funding() -> list[dict]:
    """
    Parse the 'awesome-oss-funding' GitHub list for additional funding sources.
    Repository: https://github.com/sbilly/awesome-oss-funding
    (falls back to the well-known alternative if unavailable)
    """
    print("[Scraping] Awesome OSS Funding list …")
    opportunities: list[dict] = []

    candidate_urls = [
        "https://raw.githubusercontent.com/niccokunzmann/open-source-recycling/master/README.md",
        "https://raw.githubusercontent.com/sbilly/awesome-oss-funding/master/README.md",
        "https://raw.githubusercontent.com/niccokunzmann/open-source-recycling/main/README.md",
        "https://raw.githubusercontent.com/niccokunzmann/niccokunzmann.github.io/main/README.md",
    ]

    content = None
    for url in candidate_urls:
        resp = fetch(url)
        if resp and len(resp.text) > 500:
            content = resp.text
            break

    if not content:
        fallback_entries = [
            ("Mozilla MOSS", "Up to $150,000", "https://www.mozilla.org/en-US/moss/", ["mozilla", "open source", "security"]),
            ("Sovereign Tech Fund", "Variable", "https://sovereigntechfund.de/en/", ["infrastructure", "open source", "security"]),
            ("Alfred P. Sloan Foundation", "Variable", "https://sloan.org/programs/digital-technology", ["research", "open source"]),
            ("Chan Zuckerberg Initiative", "Variable", "https://chanzuckerberg.com/science/programs-resources/open-science/", ["science", "open source"]),
            ("Ford Foundation", "Variable", "https://www.fordfoundation.org/", ["social impact", "open source"]),
            ("Open Technology Fund", "Up to $960,000", "https://www.opentech.fund/", ["internet freedom", "open source"]),
            ("Prototype Fund (Germany)", "Up to €95,000", "https://prototypefund.de/en/", ["civic tech", "open source", "germany"]),
            ("Shuttleworth Foundation", "Variable", "https://www.shuttleworthfoundation.org/fellows/", ["open source", "fellowship"]),
        ]
        for entry_name, entry_amount, entry_url, entry_tags in fallback_entries:
            opportunities.append(make_opportunity(
                name=entry_name,
                amount=entry_amount,
                deadline="See website",
                eligibility="Open source / varies by funder",
                apply_link=entry_url,
                source="Awesome OSS Funding (curated list)",
                tags=entry_tags,
                description=f"Funding opportunity from the curated awesome-oss-funding list.",
            ))
        time.sleep(REQUEST_DELAY)
        return opportunities

    # Parse markdown links: [Name](url) – Description
    link_pattern = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")
    for match in link_pattern.finditer(content):
        name, url = match.group(1), match.group(2)
        if len(name) < 4 or "github.com" in url and "/issues/" in url:
            continue

        context_start = max(0, match.start() - 5)
        context_end = min(len(content), match.end() + 200)
        context = content[context_start:context_end]
        desc = re.sub(r"\s+", " ", context.replace("\n", " ")).strip()[:200]

        opp = make_opportunity(
            name=name,
            amount="See website",
            deadline="See website",
            eligibility="Open source / varies",
            apply_link=url,
            source="Awesome OSS Funding (curated list)",
            tags=["open source", "funding", "list"],
            description=desc,
        )
        opportunities.append(opp)

    time.sleep(REQUEST_DELAY)
    return opportunities


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------

def load_previous_matches(path: str) -> dict[str, dict]:
    """Load previously saved matches from JSON; return dict keyed by opp ID."""
    fp = Path(path)
    if not fp.exists():
        return {}
    try:
        with fp.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return {item["id"]: item for item in data.get("matches", [])}
    except (json.JSONDecodeError, KeyError):
        return {}


def save_matches(matches: list[dict], path: str) -> None:
    """Persist matched opportunities to JSON."""
    payload = {
        "last_run": datetime.utcnow().isoformat(),
        "total": len(matches),
        "matches": matches,
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def print_opportunity(opp: dict, label: str = "") -> None:
    """Pretty-print a single opportunity to stdout."""
    prefix = f"[{label}] " if label else ""
    print(f"\n  {prefix}{'─' * 60}")
    print(f"  Name        : {opp['name']}")
    print(f"  Source      : {opp['source']}")
    print(f"  Amount      : {opp['amount']}")
    print(f"  Deadline    : {opp['deadline']}")
    print(f"  Eligibility : {opp['eligibility']}")
    print(f"  Apply       : {opp['apply_link']}")
    if opp.get("tags"):
        print(f"  Tags        : {', '.join(opp['tags'])}")


def build_summary_text(new_matches: list[dict], all_matches: list[dict]) -> str:
    """Build a plain-text summary for notifications."""
    lines = [
        f"Funding Matcher — {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        f"{len(new_matches)} new match(es) | {len(all_matches)} total",
        "",
    ]
    for opp in new_matches:
        lines += [
            f"• {opp['name']}",
            f"  Amount   : {opp['amount']}",
            f"  Deadline : {opp['deadline']}",
            f"  Link     : {opp['apply_link']}",
            "",
        ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Notification helpers
# ---------------------------------------------------------------------------

def notify_telegram(text: str, token: str, chat_id: str) -> None:
    """Send a message via a Telegram bot."""
    if not token or not chat_id:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text[:4096], "parse_mode": ""}
    try:
        resp = requests.post(url, json=payload, timeout=15)
        resp.raise_for_status()
        print("  [Telegram] Notification sent.")
    except requests.RequestException as exc:
        print(f"  [Telegram] Failed to send notification: {exc}")


def notify_email(subject: str, body: str) -> None:
    """Send a plain-text email notification."""
    if not EMAIL_SENDER or not EMAIL_RECIPIENT or not EMAIL_PASSWORD:
        return
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECIPIENT
    try:
        with smtplib.SMTP(EMAIL_SMTP_HOST, EMAIL_SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.sendmail(EMAIL_SENDER, [EMAIL_RECIPIENT], msg.as_string())
        print("  [Email] Notification sent.")
    except smtplib.SMTPException as exc:
        print(f"  [Email] Failed to send email: {exc}")


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run_all_scrapers() -> list[dict]:
    """Run every scraper and return a combined list of opportunities."""
    all_opps: list[dict] = []

    scrapers = [
        scrape_nlnet,
        scrape_floss_fund,
        scrape_open_collective,
        scrape_github_sponsors_opportunities,
        scrape_awesome_oss_funding,
    ]

    for scraper in scrapers:
        try:
            results = scraper()
            all_opps.extend(results)
        except Exception as exc:
            print(f"  [ERROR] Scraper {scraper.__name__} failed: {exc}")

    return all_opps


def deduplicate(opportunities: list[dict]) -> list[dict]:
    """Remove duplicate opportunities by ID."""
    seen: set[str] = set()
    unique: list[dict] = []
    for opp in opportunities:
        if opp["id"] not in seen:
            seen.add(opp["id"])
            unique.append(opp)
    return unique


def main() -> None:
    print("=" * 65)
    print("  Funding Matcher — Open Source Developer Funding Finder")
    print(f"  Run time : {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"  Keywords : {', '.join(KEYWORDS[:6])}{'...' if len(KEYWORDS) > 6 else ''}")
    print("=" * 65)

    # 1. Load existing matches for "new since last run" comparison
    previous = load_previous_matches(MATCHES_FILE)
    print(f"\nPrevious run: {len(previous)} saved match(es) found.\n")

    # 2. Scrape all sources
    print("Fetching opportunities from all sources …\n")
    raw_opportunities = run_all_scrapers()
    deduped = deduplicate(raw_opportunities)
    print(f"\nFetched {len(raw_opportunities)} total, {len(deduped)} after deduplication.")

    # 3. Keyword matching
    matched = [opp for opp in deduped if matches_keywords(opp, KEYWORDS)]
    print(f"Keyword-matched : {len(matched)} opportunit{'y' if len(matched) == 1 else 'ies'}.")

    # 4. Identify new matches
    new_matches = [opp for opp in matched if opp["id"] not in previous]

    # 5. Display results
    print("\n" + "=" * 65)
    print(f"  ALL MATCHED OPPORTUNITIES ({len(matched)})")
    print("=" * 65)
    if matched:
        for opp in matched:
            is_new = opp["id"] not in previous
            print_opportunity(opp, label="NEW" if is_new else "")
    else:
        print("\n  No opportunities matched your keywords this run.")

    print("\n" + "=" * 65)
    print(f"  NEW MATCHES SINCE LAST RUN ({len(new_matches)})")
    print("=" * 65)
    if new_matches:
        for opp in new_matches:
            print_opportunity(opp, label="NEW")
    else:
        print("\n  No new matches since the last run.")

    # 6. Save updated matches
    save_matches(matched, MATCHES_FILE)
    print(f"\n  Saved {len(matched)} match(es) to '{MATCHES_FILE}'.")

    # 7. Optional notifications
    if new_matches:
        summary = build_summary_text(new_matches, matched)

        if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID:
            print("\n  Sending Telegram notification …")
            notify_telegram(summary, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID)

        if EMAIL_SENDER and EMAIL_RECIPIENT and EMAIL_PASSWORD:
            print("  Sending email notification …")
            notify_email(
                subject=f"[Funding Matcher] {len(new_matches)} new funding opportunity/ies found",
                body=summary,
            )

    print("\n  Done.\n")


if __name__ == "__main__":
    main()
