"""需要テスト: 「日本企業の英語チェックレポート（1社$19・準備中）」。お金は受け取らない。

- 会社ページの「Get the English report」ボタン → /report/?c=証券コード（このページの閲覧数＝クリック数）
- /report/ の事前登録フォーム → Buttondown に tag=company-check-waitlist で記録（登録数）
- /check/ 無料ガイド（検索流入用）と /check/sample-watami.html サンプルレポート
判定基準は management/DECISIONS.md（公開から60日: 事前登録30人以上で続行、10人未満で撤退）。
"""
from __future__ import annotations
import html, os
import layout

CAMPAIGN = "company-check-waitlist"
PRICE = "$19"
SAMPLE_PATH = "check/sample-watami.html"


def offer_box(site: str, name: str, code: str) -> str:
    """会社ページに置く案内。クリック先の /report/ の閲覧数でクリック数を数える。"""
    n = html.escape(name)
    return ("<div class='offer'><h3>Checking this company before a deal?</h3>"
            f"<p>Get a one-page English company check on {n}: registration status, official name and address with change history, "
            "invoice (tax) registration and key filings, with links to every official source.</p>"
            f"<a class='btn' href='{site}/report/?c={html.escape(code)}&amp;from=company'>Get the English report ({PRICE})</a>"
            f"<a href='{site}/{SAMPLE_PATH}'>See a sample report →</a>"
            "<p class='fine'>Coming soon. No payment is taken now.</p></div>")


def _waitlist_form(medium: str) -> str:
    u = layout.BD_USER
    return (f"<form class='sub' id='wl' action='https://buttondown.com/api/emails/embed-subscribe/{u}' method='post'>"
            "<input type='email' name='email' placeholder='you@company.com' required aria-label='Email address'>"
            f"<input type='hidden' name='tag' value='{CAMPAIGN}'>"
            f"<input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='{html.escape(medium)}'>"
            f"<input type='hidden' name='utm_campaign' value='{CAMPAIGN}'>"
            "<input type='hidden' name='utm_content' id='wl-c' value=''>"
            "<input type='hidden' name='metadata__company' id='wl-m' value=''>"
            "<button type='submit'>Notify me at launch</button></form>")


def _fine(site: str) -> str:
    return ("<p class='fine'>No payment is taken now. You'll get one email when reports launch, plus the free Japan Ownership Ledger weekly digest "
            f"(unsubscribe any time). <a href='{site}/terms.html'>Terms</a> · <a href='{site}/privacy.html'>Privacy</a></p>")


# ?c=7522 を読み取り、フォームの隠し項目と見出しに入れる（表示はtextContentで行い、HTMLとして解釈しない）
_JS = ("<script>(function(){var q=new URLSearchParams(location.search);var c=(q.get('c')||'').replace(/[^0-9A-Za-z]/g,'').slice(0,8);"
       "if(c){document.getElementById('wl-c').value=c;document.getElementById('wl-m').value=c;"
       "var s=document.getElementById('for-co');if(s){s.textContent=' for TSE '+c;}}})();</script>")


SAMPLE = {  # 2026-12-20 に公式サイトで確認した事実（国税庁 法人番号公表サイト・インボイス公表サイト、EDINET）
    "checked": "2026-12-20",
    "name_en": "WATAMI CO.,LTD.",
    "name_ja": "ワタミ株式会社",
    "reading": "Watami",
    "corp_no": "4010801012908",
    "address_ja": "東京都大田区羽田１丁目１番３号",
    "address_en": "1-1-3 Haneda, Ota-ku, Tokyo, Japan",
    "assigned": "2015-10-05",
    "nta_updated": "2018-08-06",
    "history": [("2015-12-02", "Absorption-type merger",
                 "Absorbed Watami Food Systems Co., Ltd. (ワタミフードシステムズ株式会社, Corporate Number 1010801015401) "
                 "of the same address, effective 2015-12-01.")],
    "invoice_no": "T4010801012908",
    "invoice_since": "2023-10-01",
    "tse": "7522",
}


def _sample_body(site: str) -> str:
    s = SAMPLE
    nta = f"https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo={s['corp_no']}"
    inv = f"https://www.invoice-kohyo.nta.go.jp/regno-search/detail?selRegNo={s['corp_no']}"
    facts = [("Status", "Active (no closure record)"), ("Corporate Number", s["corp_no"]),
             ("Invoice registration", "Registered"), ("Listed", f"TSE {s['tse']}"), ("Checked", s["checked"])]
    rows = [("Registered name (Japanese)", f"<span lang='ja'>{s['name_ja']}</span> (reading: {s['reading']})"),
            ("English name used in filings", s["name_en"] + " <span class='muted'>(EDINET)</span>"),
            ("Head office (registered)", f"<span lang='ja'>{s['address_ja']}</span><br>{s['address_en']} <span class='muted'>(our romanisation)</span>"),
            ("Corporate Number assigned", s["assigned"]),
            ("Register last updated", s["nta_updated"]),
            ("Closure / dissolution", "None recorded"),
            ("Qualified Invoice Issuer", f"Registered as {s['invoice_no']} since {s['invoice_since']} (the first day of the invoice system)")]
    tbl = "".join(f"<tr><th scope='row' style='text-align:left;width:34%'>{k}</th><td>{v}</td></tr>" for k, v in rows)
    hist = "".join(f"<tr><td class='date'>{d}</td><td>{html.escape(e)}</td><td>{html.escape(t)}</td></tr>" for d, e, t in s["history"])
    return (
        "<p class='box note'><b>Sample report.</b> This is what a paid report will look like. It is built only from official public "
        f"registers, checked on {s['checked']}. We chose a well-known listed company so you can verify every line yourself.</p>"
        "<dl class='facts'>" + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts) + "</dl>"
        "<h2>1. Who they are</h2>"
        f"<div class='tbl'><table class='data'><tbody>{tbl}</tbody></table></div>"
        "<h2>2. Name and address history</h2>"
        "<div class='tbl'><table class='data'><thead><tr><th>Registered</th><th>Event</th><th>Details</th></tr></thead>"
        f"<tbody>{hist}</tbody></table></div>"
        "<p class='legend'>Changes since Corporate Numbers were introduced in October 2015. No change of name or head-office address is recorded.</p>"
        "<h2>3. Tax invoice status</h2>"
        f"<p>Registered as a Qualified Invoice Issuer ({s['invoice_no']}). A Japanese business must be registered to issue invoices that let "
        "its customers deduct consumption tax, so registration is a useful sign that the company is operating and filing taxes. "
        "The registered name and address match the Corporate Number record.</p>"
        "<h2>4. Listing and major shareholders</h2>"
        f"<p>Listed on the Tokyo Stock Exchange (code {s['tse']}) and files reports on EDINET. "
        "In the week to 2026-12-19, six amended large shareholding reports were filed by its largest reported holder, an individual "
        "with a 26.91% stake and a stated purpose of management participation. "
        f"<a href='{site}/company/{s['tse']}.html'>All 5% filings for this company →</a></p>"
        "<h2>5. Can you find it in English yourself?</h2>"
        "<p>Not easily. The company has not registered an English name with the National Tax Agency, so a search for “WATAMI” on the official "
        f"English site returns no match (checked {s['checked']}). You need the Japanese name or the 13-digit number. "
        "Our report finds the company from its English name, securities code or Corporate Number.</p>"
        "<h2>What this report does not cover</h2>"
        "<p>Directors, share capital, credit rating, litigation and bank details are not in these free registers. When a bank, regulator or "
        "court needs an official document, order a certified commercial registry extract (in Japanese) from the Legal Affairs Bureau. "
        "This report is a pre-contract check, not a certified document or a credit opinion.</p>"
        "<h2>Sources</h2><ul class='small'>"
        f"<li>National Tax Agency, Corporate Number Publication Site: <a href='{nta}' rel='nofollow'>record {s['corp_no']}</a></li>"
        f"<li>National Tax Agency, Qualified Invoice Issuer Publication Site: <a href='{inv}' rel='nofollow'>{s['invoice_no']}</a></li>"
        "<li>Financial Services Agency, EDINET (large shareholding reports, filer code list)</li>"
        "<li>Data used under the Public Data License 1.0. Translated and arranged by Japan Ownership Ledger.</li></ul>"
        f"<div class='offer'><h3>Want this for another Japanese company?</h3><p>Reports will cost {PRICE} per company and arrive in minutes.</p>"
        f"<a class='btn' href='{site}/report/?from=sample'>Join the waitlist</a><p class='fine'>No payment is taken now.</p></div>")


def build(out: str, site: str, css: str = "", verify_meta: str = "", site_user: str = "japanstakewatch") -> list[tuple[str, None]]:
    os.makedirs(f"{out}/check", exist_ok=True)
    os.makedirs(f"{out}/report", exist_ok=True)

    # 1) 事前登録ページ（ボタンのクリック先。閲覧数＝クリック数）
    body = ("<p class='lead'>A one-page English check on any Japanese company, built from official registers, delivered in minutes. "
            f"{PRICE} per company.</p>"
            "<ul><li><b>Is it real and active?</b> Registered name, Corporate Number, closure status.</li>"
            "<li><b>Is the address right?</b> Registered head office, in Japanese and English, with every name and address change since 2015.</li>"
            "<li><b>Does it file taxes?</b> Qualified Invoice Issuer (T-number) status.</li>"
            "<li><b>If listed:</b> securities code, major shareholders and key filings.</li>"
            "<li><b>Every line linked</b> to the official source, so you can show your compliance team where it came from.</li></ul>"
            f"<p><a href='{site}/{SAMPLE_PATH}'>See a full sample report →</a></p>"
            "<div class='subscribe' id='join'><h3>Get notified at launch<span id='for-co'></span></h3>"
            "<p>We're building this now. Leave your work email and we'll write once when reports are available.</p>"
            + _waitlist_form("report-waitlist") + _fine(site) + "</div>"
            "<p class='small muted'>Not a certified registry extract or a credit report. "
            f"<a href='{site}/check/'>Free guide: how to check a Japanese company in English</a>.</p>" + _JS)
    open(f"{out}/report/index.html", "w").write(layout.page(
        site, "report/", f"English company check report for Japanese companies ({PRICE})",
        "Instant one-page English check on a Japanese company: registration, address history, invoice status and filings, from official sources.",
        body, crumbs=[(None, "Company check report")]))

    # 2) サンプルレポート
    open(f"{out}/{SAMPLE_PATH}", "w").write(layout.page(
        site, SAMPLE_PATH, f"Sample English company check: {SAMPLE['name_en']} ({SAMPLE['name_ja']})",
        "A sample one-page English check on a Japanese company from official registers: status, Corporate Number, address history and invoice registration.",
        _sample_body(site), crumbs=[("check/", "Company check guide"), (None, "Sample report")]))

    # 3) 無料ガイド（検索流入用）
    title = "How to check a Japanese company in English (free sources + instant report)"
    desc = ("Verify a Japanese company before you sign: free official sources in English and Japanese, "
            "what each one tells you, and an instant one-page English report.")
    body = (
        "<p class='lead'>Before paying a Japanese supplier, signing a distributor, or accepting a client in Japan, you usually want to know: "
        "does this company exist, is it still active, and is the address real? Here is where the official data lives.</p>"
        "<h2>1. Corporate Number Publication Site (free, has an English version)</h2>"
        "<p>Run by the National Tax Agency. Every Japanese company has a 13-digit Corporate Number. "
        "The site shows the registered name, head-office address and a history of name/address changes and closure. "
        "<a href='https://www.houjin-bangou.nta.go.jp/en/' rel='nofollow'>houjin-bangou.nta.go.jp/en</a></p>"
        "<p><b>The catch:</b> the English site only finds companies that have registered an English name, which most have not. "
        "A search for a well-known listed company such as “WATAMI” returns no match; you need the Japanese name or the number.</p>"
        "<h2>2. Qualified Invoice Issuer registry (free)</h2>"
        "<p>Since October 2023, businesses that issue tax invoices register a number starting with “T” followed by the "
        "13-digit Corporate Number. A registered number is a useful sign that the business is filing consumption tax. "
        "<a href='https://www.invoice-kohyo.nta.go.jp/' rel='nofollow'>invoice-kohyo.nta.go.jp</a> (Japanese)</p>"
        "<h2>3. EDINET (free, listed and some large companies only)</h2>"
        "<p>Annual securities reports, major shareholders and more, mostly in Japanese. "
        "<a href='https://disclosure2.edinet-fsa.go.jp/' rel='nofollow'>EDINET</a></p>"
        "<h2>4. Commercial registry extract (paid, Japanese only)</h2>"
        "<p>The certified extract from the Legal Affairs Bureau lists directors, capital and purpose. It is in Japanese; "
        "overseas resellers typically charge around €100 or more, plus translation. Use it when a bank or regulator requires an official document.</p>"
        "<h2>Want it in one page, in English?</h2>"
        f"<p>We're building an instant report that pulls sources 1–3 together and translates them, for {PRICE} per company. "
        f"<a href='{site}/{SAMPLE_PATH}'>See a sample report</a>. If that would save you time, leave your email and we'll tell you when it launches.</p>"
        "<div class='subscribe'><h3>Get notified at launch</h3>" + _waitlist_form("guide") + _fine(site) + "</div>"
        "<p class='small muted'>Sources: National Tax Agency (Corporate Number Publication Site, Qualified Invoice Issuer Publication Site) "
        "and EDINET (Financial Services Agency), Public Data License 1.0. This page is a guide, not legal advice. "
        "Operated by Japan Ownership Ledger.</p>")
    open(f"{out}/check/index.html", "w").write(layout.page(site, "check/", title, desc, body, crumbs=[(None, "Company check guide")]))
    return [(f"{site}/check/", None), (f"{site}/{SAMPLE_PATH}", None), (f"{site}/report/", None)]
