"""需要テスト用ページ: 「日本企業の英語チェックレポート」の事前登録（お金は受け取らない）。
登録はButtondownの埋め込みフォームに utm_campaign=company-check-waitlist と tag を付けて記録する。"""
from __future__ import annotations
import html

CAMPAIGN = "company-check-waitlist"


def _form(site_user: str, where: str) -> str:
    return (f"<form action='https://buttondown.com/api/emails/embed-subscribe/{site_user}' method='post' "
            "style='margin:16px 0;padding:16px;border:1px solid #ddd;border-radius:8px'>"
            "<p><b>Instant English company check — $19 per company (coming soon)</b><br>"
            "One page in English: is the company registered and active, official name and address, "
            "name/address change history, invoice-registration status, and key facts from annual reports if listed. "
            "Delivered in minutes. Built for pre-contract checks, not a substitute for a certified registry extract.</p>"
            "<label>Email <input type='email' name='email' required style='padding:6px;width:60%'></label> "
            f"<input type='hidden' name='tag' value='{CAMPAIGN}'>"
            f"<input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='{where}'>"
            f"<input type='hidden' name='utm_campaign' value='{CAMPAIGN}'>"
            "<button type='submit' style='padding:8px 14px'>Notify me at launch</button>"
            "<br><small>No payment is taken now. You'll get one email when reports launch, plus the free Japan Stake Watch weekly digest "
            "(unsubscribe any time).</small></form>")


def build(out: str, site: str, css: str, verify_meta: str, site_user: str = "japanstakewatch") -> str:
    title = "How to check a Japanese company in English (free sources + instant report)"
    desc = ("Verify a Japanese company before you sign: free official sources in English and Japanese, "
            "what each one tells you, and an instant one-page English report.")
    body = (
        "<p>Before paying a Japanese supplier, signing a distributor, or accepting a client in Japan, you usually want to know: "
        "does this company exist, is it still active, and is the address real? Here is where the official data lives.</p>"
        "<h2>1. Corporate Number Publication Site (free, has an English version)</h2>"
        "<p>Run by the National Tax Agency. Every Japanese company has a 13-digit Corporate Number. "
        "The site shows the registered name, head-office address and a history of name/address changes and closure. "
        "<a href='https://www.houjin-bangou.nta.go.jp/en/' rel='nofollow'>houjin-bangou.nta.go.jp/en</a></p>"
        "<h2>2. Qualified Invoice Issuer registry (free)</h2>"
        "<p>Since October 2023, businesses that issue tax invoices register a number starting with “T” followed by the "
        "13-digit Corporate Number. A registered number is a useful sign that the business is filing consumption tax. "
        "<a href='https://www.invoice-kohyo.nta.go.jp/' rel='nofollow'>invoice-kohyo.nta.go.jp</a></p>"
        "<h2>3. EDINET (free, listed and some large companies only)</h2>"
        "<p>Annual securities reports, major shareholders and more, mostly in Japanese. "
        "<a href='https://disclosure2.edinet-fsa.go.jp/' rel='nofollow'>EDINET</a></p>"
        "<h2>4. Commercial registry extract (paid, Japanese only)</h2>"
        "<p>The certified extract from the Legal Affairs Bureau lists directors, capital and purpose. It is in Japanese; "
        "overseas resellers typically charge around €100 or more, plus translation. Use it when a bank or regulator requires an official document.</p>"
        "<h2>Want it in one page, in English?</h2>"
        "<p>We're building an instant report that pulls sources 1–3 together and translates them. "
        "If that would save you time, leave your email and we'll tell you when it launches.</p>"
        + _form(site_user, "guide")
        + "<hr><p><small>Sources: National Tax Agency (Corporate Number Publication Site, Qualified Invoice Issuer Publication Site) "
        "and EDINET (Financial Services Agency), Public Data License 1.0. This page is a guide, not legal advice. "
        "Operated by Japan Stake Watch.</small></p>")
    t = html.escape(title)
    doc = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
           f"{verify_meta}<title>{t}</title><meta name='description' content='{html.escape(desc)}'><style>{css}</style></head><body>"
           f"<p><a href='{site}/'>Japan Stake Watch</a></p><h1>{t}</h1>{body}</body></html>")
    import os
    os.makedirs(f"{out}/check", exist_ok=True)
    open(f"{out}/check/index.html", "w").write(doc)
    return f"{site}/check/"
