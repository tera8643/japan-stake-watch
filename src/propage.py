"""需要テスト: 有料版「Japan Ownership Ledger Pro」（月$15予定・準備中）の事前登録ページ。お金は受け取らない。
登録はButtondownの埋め込みフォームに tag=pro-waitlist を付けて記録する（2026-12-20 オーナー決定: PR #4反映後に開始）。
約束するのは実装済み・実装予定が確かなものだけ（平日毎朝の速報メール、全件CSV、履歴）。"""
from __future__ import annotations
import html, os
import layout

CAMPAIGN = "pro-waitlist"
PRICE = "US$15 a month"


def teaser(site: str) -> str:
    """トップページなどに置く短い案内。"""
    return (f"<p class='pro-teaser'><span class='kicker' style='margin:0'>Coming: Pro</span> Every filing the morning after it is made, "
            f"each weekday at 7am Tokyo time. <a href='{site}/pro/'>Join the waiting list</a></p>")


def build(out: str, site: str) -> str:
    u = layout.BD_USER
    form = (f"<form class='sub' action='https://buttondown.com/api/emails/embed-subscribe/{u}' method='post'>"
            "<input type='email' name='email' placeholder='Your work email' required aria-label='Email address'>"
            f"<input type='hidden' name='tag' value='{CAMPAIGN}'>"
            f"<input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='pro'>"
            f"<input type='hidden' name='utm_campaign' value='{CAMPAIGN}'>"
            "<button type='submit'>Join the waiting list</button></form>")
    rows = [("When you hear about a filing", "The Saturday after", "The next weekday morning, 7am Tokyo"),
            ("Coverage by email", "Highlights and largest moves; full list on the website", "Every 5% filing, one email per business day"),
            ("Website: company and filer pages, history", "Included", "Included"),
            ("Each filing shown with the filer's earlier reports on that company", "On the company page", "In the email itself"),
            ("Full data as CSV download", "Included", "Included"),
            ("Price", "Free", f"{PRICE} (planned)")]
    table = ("<div class='tbl'><table class='data'><thead><tr><th></th><th>Free</th><th>Pro</th></tr></thead><tbody>"
             + "".join(f"<tr><td class='lead-cell' data-label=''>{html.escape(a)}</td><td data-label='Free'>{html.escape(b)}</td>"
                       f"<td data-label='Pro'><b>{html.escape(c)}</b></td></tr>" for a, b, c in rows)
             + "</tbody></table></div>")
    body = (
        "<p class='kicker'>In preparation</p>"
        "<p class='lead'>A 5% filing is often the first public sign that an investor is building a position, preparing a proposal or heading for the exit. "
        "Waiting until Saturday means reading about it up to six days late. Pro sends every filing the morning after it is made.</p>"
        + table
        + "<h2>Who it is for</h2>"
        "<p>Analysts and portfolio managers who follow Japanese small and mid caps, event-driven and activist-focused funds, and journalists covering Japanese governance. "
        "The content is the same factual summary of public filings that the free edition carries, sooner and in full.</p>"
        "<h2>Join the waiting list</h2>"
        "<p>We will open Pro once enough readers ask for it. Leave your email and you will get one message when it launches. "
        "No payment is taken now, and joining does not commit you to anything.</p>"
        + form
        + f"<p class='small muted' style='margin-top:10px'>You will also receive the free Saturday edition; unsubscribe at any time. "
        f"<a href='{site}/terms.html'>Terms</a> · <a href='{site}/privacy.html'>Privacy</a>. "
        "Factual summaries of public filings only. Pro will not provide investment advice, recommendations or answers to individual questions, "
        "and every subscriber will receive the same content.</p>"
    )
    doc = layout.page(site, "pro/", "Japan Ownership Ledger Pro: Japanese 5% filings the morning after",
                      "Every Japanese large shareholding report, in English, each weekday morning. Join the waiting list; no payment now.",
                      body, crumbs=[(None, "Pro")], h1="Pro: every 5% filing, the morning after")
    os.makedirs(f"{out}/pro", exist_ok=True)
    open(f"{out}/pro/index.html", "w").write(doc)
    return f"{site}/pro/"
