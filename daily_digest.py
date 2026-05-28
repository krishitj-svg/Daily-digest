"""
Daily Insights Digest
Fetches top news across AI, Indian markets, and fintech via Exa API
and sends a formatted HTML email via Gmail SMTP.

Required environment variables:
  EXA_API_KEY       — your Exa API key (dashboard.exa.ai)
  GMAIL_USER        — your Gmail address (sender)
  GMAIL_APP_PASS    — Gmail App Password (not your regular password)
  DIGEST_TO         — recipient email address(es), comma-separated
"""

import os
import smtplib
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# ── Configuration ─────────────────────────────────────────────────────────────

EXA_API_KEY   = os.environ["EXA_API_KEY"]
GMAIL_USER    = os.environ["GMAIL_USER"]
GMAIL_APP_PASS = os.environ["GMAIL_APP_PASS"]
DIGEST_TO     = [e.strip() for e in os.environ["DIGEST_TO"].split(",")]

TOPICS = [
    {
        "id": "ai",
        "label": "Artificial Intelligence",
        "emoji": "🤖",
        "color": "#5350b4",
        "light": "#eeedfe",
        "queries": [
            "AI model announcements research breakthroughs 2025",
            "AI policy regulation government 2025",
            "large language model product launch 2025",
        ],
    },
    {
        "id": "markets",
        "label": "Indian Investing Markets",
        "emoji": "📈",
        "color": "#0f6e56",
        "light": "#e1f5ee",
        "queries": [
            "Sensex Nifty Indian stock market news today",
            "India equity FII DII mutual fund analysis",
            "NSE BSE India investing update macro",
        ],
    },
    {
        "id": "fintech",
        "label": "Fintech",
        "emoji": "🏦",
        "color": "#185fa5",
        "light": "#e6f1fb",
        "queries": [
            "India fintech startup funding news 2025",
            "UPI digital payments RBI policy update 2025",
            "neobank lending BNPL India fintech 2025",
        ],
    },
]

RESULTS_PER_QUERY = 4   # Exa results per individual query
MAX_PER_TOPIC     = 8   # deduplicated cap shown per topic

# ── Exa fetch ─────────────────────────────────────────────────────────────────

def fetch_topic(topic: dict) -> list[dict]:
    """Run all queries for a topic, deduplicate by URL, return top results."""
    seen, results = set(), []

    for query in topic["queries"]:
        payload = json.dumps({
            "query": query,
            "type": "auto",
            "numResults": RESULTS_PER_QUERY,
            "category": "news",
            "contents": {"highlights": True},
        }).encode()

        req = urllib.request.Request(
            "https://api.exa.ai/search",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "x-api-key": EXA_API_KEY,
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
                for r in data.get("results", []):
                    if r["url"] not in seen:
                        seen.add(r["url"])
                        results.append(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            print(f"[WARN] Exa HTTP {e.code} for '{query}': {body[:200]}")
        except Exception as e:
            print(f"[WARN] Exa error for '{query}': {e}")

    return results[:MAX_PER_TOPIC]


# ── HTML email builder ─────────────────────────────────────────────────────────

def format_date(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return dt.strftime("%-d %b %Y")
    except Exception:
        return iso[:10]


def build_html(all_results: dict[str, list]) -> str:
    today = datetime.now(timezone.utc).strftime("%A, %-d %B %Y")

    topic_sections = ""
    for topic in TOPICS:
        items = all_results.get(topic["id"], [])
        color  = topic["color"]
        light  = topic["light"]
        label  = topic["label"]
        emoji  = topic["emoji"]

        if not items:
            cards = f'<p style="color:#888;font-size:14px;padding:12px 0;">No results found for this topic today.</p>'
        else:
            cards = ""
            for r in items:
                title     = r.get("title") or "Untitled"
                url       = r.get("url", "#")
                highlight = (r.get("highlights") or [""])[0]
                pub_date  = format_date(r.get("published_date"))
                domain    = url.split("/")[2].replace("www.", "") if "/" in url else ""

                cards += f"""
                <div style="background:#ffffff;border:1px solid #e8e8e8;border-radius:8px;
                            padding:16px 18px;margin-bottom:12px;">
                  <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
                    <span style="font-size:11px;background:{light};color:{color};
                                 border-radius:20px;padding:2px 10px;font-weight:500;">
                      {domain}
                    </span>
                    {'<span style="font-size:11px;color:#999;">' + pub_date + '</span>' if pub_date else ''}
                  </div>
                  <a href="{url}" style="font-size:15px;font-weight:600;color:#1a1a1a;
                                         text-decoration:none;line-height:1.4;display:block;
                                         margin-bottom:8px;">
                    {title}
                  </a>
                  {f'<p style="font-size:13px;color:#555;line-height:1.6;margin:0 0 10px;border-left:3px solid {color};padding-left:10px;">{highlight}</p>' if highlight else ''}
                  <a href="{url}" style="font-size:12px;color:{color};text-decoration:none;">
                    Read full article →
                  </a>
                </div>"""

        topic_sections += f"""
        <div style="margin-bottom:36px;">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px;
                      border-bottom:2px solid {color};padding-bottom:10px;">
            <span style="font-size:22px;">{emoji}</span>
            <h2 style="margin:0;font-size:18px;font-weight:600;color:{color};">{label}</h2>
            <span style="margin-left:auto;font-size:12px;color:#999;">{len(items)} articles</span>
          </div>
          {cards}
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Daily Insights — {today}</title>
</head>
<body style="margin:0;padding:0;background:#f5f5f5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f5f5f5;padding:32px 16px;">
    <tr><td align="center">
      <table width="620" cellpadding="0" cellspacing="0" style="max-width:620px;width:100%;">

        <!-- Header -->
        <tr><td style="background:#1a1a1a;border-radius:12px 12px 0 0;padding:28px 32px;">
          <p style="margin:0;font-size:12px;color:#888;letter-spacing:1px;text-transform:uppercase;">
            Daily digest
          </p>
          <h1 style="margin:6px 0 0;font-size:24px;font-weight:700;color:#ffffff;">
            Your insights for {today}
          </h1>
          <p style="margin:8px 0 0;font-size:13px;color:#aaa;">
            AI · Indian markets · Fintech — powered by Exa
          </p>
        </td></tr>

        <!-- Body -->
        <tr><td style="background:#fafafa;padding:32px;border-radius:0 0 12px 12px;">
          {topic_sections}

          <!-- Footer -->
          <div style="border-top:1px solid #e8e8e8;padding-top:20px;margin-top:8px;">
            <p style="font-size:12px;color:#aaa;margin:0;line-height:1.6;">
              Generated automatically · {today}<br>
              Powered by <a href="https://exa.ai" style="color:#888;">Exa API</a>.
              To unsubscribe, remove your email from <code>DIGEST_TO</code>.
            </p>
          </div>
        </td></tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""


# ── Send email ─────────────────────────────────────────────────────────────────

def send_email(html: str, total_articles: int) -> None:
    today = datetime.now(timezone.utc).strftime("%-d %b %Y")
    subject = f"📰 Daily Insights — {today} ({total_articles} articles)"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = GMAIL_USER
    msg["To"]      = ", ".join(DIGEST_TO)
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_USER, GMAIL_APP_PASS)
        server.sendmail(GMAIL_USER, DIGEST_TO, msg.as_string())

    print(f"✅ Digest sent to {', '.join(DIGEST_TO)} ({total_articles} articles)")


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    print(f"🔍 Fetching daily digest — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")

    all_results = {}
    for topic in TOPICS:
        print(f"  › {topic['label']}…")
        all_results[topic["id"]] = fetch_topic(topic)
        count = len(all_results[topic["id"]])
        print(f"    {count} articles")

    total = sum(len(v) for v in all_results.values())
    print(f"\n📧 Building email ({total} total articles)…")

    html = build_html(all_results)
    send_email(html, total)


if __name__ == "__main__":
    main()
