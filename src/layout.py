"""サイト共通のデザイン（ヘッダー・ナビ・フッター・CSS・登録フォーム）。
海外の機関投資家・アナリスト向けに、落ち着いた配色と読みやすい表を共通化する。外部CSS/フォント/JSは使わない（費用0円・高速）。"""
from __future__ import annotations
import html, json

VERIFY = "<meta name='google-site-verification' content='N9mMq-gy4V20LB2NUa3iu9hLFDw58RwpY83ELVfB4Us'>"
BD_USER = "japanstakewatch"

# ロゴ: 紺の角丸に、日の丸を思わせる控えめな赤い円と上昇ライン
LOGO_SVG = ("<svg width='30' height='30' viewBox='0 0 32 32' aria-hidden='true'><rect width='32' height='32' rx='7' fill='#fff'/>"
            "<circle cx='22' cy='10' r='4' fill='#c8102e'/><path d='M6 24l6-7 5 4 9-10' stroke='#0b2545' stroke-width='2.6' fill='none' "
            "stroke-linecap='round' stroke-linejoin='round'/></svg>")
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230b2545'/%3E"
           "%3Ccircle cx='22' cy='10' r='4' fill='%23c8102e'/%3E%3Cpath d='M6 24l6-7 5 4 9-10' stroke='%23fff' stroke-width='2.4' fill='none'/%3E%3C/svg%3E")

CSS = """
:root{--ink:#16202f;--muted:#5d6878;--line:#e2e6ec;--soft:#f5f7fa;--brand:#0b2545;--brand2:#13315c;--accent:#c8102e;--up:#0e7a4d;--down:#b42318;--link:#1d4e89}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,"Noto Sans JP","Hiragino Sans",sans-serif;color:var(--ink);background:#fff}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
header.site{background:var(--brand);color:#fff}
header.site .wrap{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:60px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;color:#fff;font:600 19px/1.1 Georgia,"Times New Roman",serif;letter-spacing:.2px}
.brand:hover{text-decoration:none}.brand small{display:block;font:400 11.5px/1.3 -apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:#b9c6d8;letter-spacing:.3px;margin-top:2px}
nav.main{display:flex;gap:4px;flex-wrap:wrap;font-size:14px}
nav.main a{color:#dbe4f0;padding:6px 10px;border-radius:6px}nav.main a:hover{background:var(--brand2);text-decoration:none;color:#fff}
nav.main a.cta{background:#fff;color:var(--brand);font-weight:600}nav.main a.cta:hover{background:#e8eef7;color:var(--brand)}
.crumbs{font-size:13px;color:var(--muted);margin:18px 0 0}.crumbs a{color:var(--muted)}
main{padding:8px 0 40px}
h1{font:600 clamp(26px,4vw,36px)/1.2 Georgia,"Times New Roman",serif;margin:14px 0 10px;color:var(--brand);letter-spacing:-.2px}
h2{font:600 22px/1.3 Georgia,"Times New Roman",serif;color:var(--brand);margin:36px 0 12px;padding-top:4px}
h3{font-size:16px;margin:22px 0 6px}
.lead{font-size:18px;color:#323d4e;max-width:760px}
.muted{color:var(--muted)}.small{font-size:13px}
.hero{background:linear-gradient(180deg,#f3f6fa,#fff);border-bottom:1px solid var(--line)}
.hero .wrap{padding-top:22px;padding-bottom:26px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:18px 0 6px}
.stat{border:1px solid var(--line);border-radius:10px;padding:12px 14px;background:#fff}
.stat b{display:block;font:600 26px/1.1 Georgia,serif;color:var(--brand);font-variant-numeric:tabular-nums}
.stat span{font-size:13px;color:var(--muted)}
.tbl{overflow-x:auto;border:1px solid var(--line);border-radius:10px;margin:8px 0 6px}
table.data{border-collapse:collapse;width:100%;font-size:14px}
table.data th{background:var(--soft);text-align:left;font-size:12px;letter-spacing:.4px;text-transform:uppercase;color:var(--muted);font-weight:600;padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
table.data td{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}
table.data tr:last-child td{border-bottom:0}table.data tbody tr:hover{background:#fafbfd}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td.src{white-space:nowrap}td.date{white-space:nowrap;color:var(--muted);font-variant-numeric:tabular-nums}
.up{color:var(--up)}.down{color:var(--down)}.flat{color:var(--muted)}
.ja{display:block;font-size:12px;color:var(--muted)}
.badge{display:inline-block;font-size:11.5px;font-weight:600;padding:1px 7px;border-radius:999px;line-height:1.6;white-space:nowrap;vertical-align:1px}
.b-new{background:#e7f0fb;color:#1d4e89}.b-flag{background:#fdecee;color:#a50e26}.b-amd{background:#f1f1f1;color:#555}
.legend{font-size:13px;color:var(--muted);margin:6px 2px 0}
.box{border:1px solid var(--line);border-radius:12px;padding:18px 20px;background:var(--soft);margin:22px 0}
.subscribe{background:var(--brand);color:#fff;border:0}.subscribe h3{margin:0 0 4px;color:#fff;font:600 20px/1.3 Georgia,serif}
.subscribe p{margin:0 0 12px;color:#cfd9e6}.subscribe .fine{font-size:12.5px;color:#a9b8cc;margin:8px 0 0}.subscribe .fine a{color:#dbe4f0;text-decoration:underline}
form.sub{display:flex;gap:8px;flex-wrap:wrap;max-width:520px}
form.sub input[type=email]{flex:1 1 220px;padding:11px 12px;border-radius:8px;border:1px solid #c6cfdb;font-size:15px}
form.sub button{padding:11px 18px;border-radius:8px;border:0;background:var(--accent);color:#fff;font-weight:600;font-size:15px;cursor:pointer}
form.sub button:hover{background:#a50e26}
.cols{columns:3 240px;column-gap:28px;padding:0;list-style:none;margin:8px 0}.cols li{break-inside:avoid;padding:3px 0;font-size:14.5px}
.filter{width:100%;max-width:360px;padding:9px 12px;border:1px solid var(--line);border-radius:8px;font-size:14px;margin:4px 0 8px}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px 32px}
.prose{max-width:760px}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin:14px 0}
.facts div{border:1px solid var(--line);border-radius:10px;padding:10px 14px}.facts dt{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.3px}
.facts dd{margin:2px 0 0;font-weight:600}
ul.hl{padding-left:20px;margin:8px 0}ul.hl li{margin:6px 0}
.b-note{background:#fff4e5;color:#8a4b00}.b-exit{background:#f3f4f6;color:#374151}
details.faq{border-bottom:1px solid var(--line);padding:10px 0}details.faq summary{cursor:pointer;font-weight:600}details.faq p{margin:8px 0 0}
.why{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin:12px 0}
.why div{border:1px solid var(--line);border-radius:12px;padding:14px 16px}.why b{display:block;color:var(--brand);margin-bottom:4px}.prose li{margin:4px 0}
footer.site{border-top:1px solid var(--line);background:var(--soft);font-size:13px;color:var(--muted);padding:26px 0 34px}
footer.site .cols3{display:grid;grid-template-columns:2fr 1fr 1fr;gap:24px}
footer.site h4{margin:0 0 6px;font-size:13px;color:var(--ink)}footer.site a{color:var(--muted)}footer.site ul{list-style:none;margin:0;padding:0}
@media(max-width:700px){
 body{font-size:15.5px}.wrap{padding:0 16px}nav.main{font-size:13.5px}nav.main a{padding:5px 8px}
 header.site .wrap{padding-top:10px;padding-bottom:8px}
 nav.main{flex-wrap:nowrap;overflow-x:auto;width:100%;-webkit-overflow-scrolling:touch;scrollbar-width:none}nav.main a{white-space:nowrap}
 .stats{grid-template-columns:repeat(3,1fr);gap:8px}.stat{padding:10px}.stat b{font-size:22px}.stat span{font-size:12px}
 .lead{font-size:16.5px}
 footer.site .cols3{grid-template-columns:1fr}
 .tbl{border:0;overflow:visible}
 table.data thead{display:none}
 table.data,table.data tbody,table.data tr,table.data td{display:block;width:100%}
 table.data tr{border:1px solid var(--line);border-radius:10px;margin:0 0 10px;padding:8px 12px;background:#fff}
 table.data td{border:0;padding:3px 0;display:flex;justify-content:space-between;gap:12px;text-align:right}
 table.data td::before{content:attr(data-label);color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.3px;text-align:left;flex:0 0 auto;padding-top:2px}
 table.data td.lead-cell{display:block;text-align:left;font-weight:600;font-size:15px;padding-bottom:4px}
 table.data td.lead-cell::before{content:none}
 td.num{white-space:normal}
}
"""

NAV = [("", "Latest"), ("weeks.html", "Weekly archive"), ("proposals.html", "Proposals ⚑"),
       ("companies.html", "Companies"), ("filers.html", "Filers"), ("about.html", "About &amp; method")]


def subscribe_box(site: str, medium: str, tag: str | None = None, title: str | None = None, text: str | None = None) -> str:
    """Buttondownの埋め込みフォーム（無料プランで利用可）。ページ内で直接登録できるようにして離脱を減らす。"""
    t = title or "Get the free weekly digest"
    x = text or ("Every Saturday morning (Tokyo time): new 5%+ positions, the biggest increases and decreases, "
                 "and every filer that says it may make proposals to management. Plain English, one email.")
    hidden = f"<input type='hidden' name='tag' value='{html.escape(tag)}'>" if tag else ""
    return (f"<div class='box subscribe'><h3>{t}</h3><p>{x}</p>"
            f"<form class='sub' action='https://buttondown.com/api/emails/embed-subscribe/{BD_USER}' method='post'>"
            "<input type='email' name='email' placeholder='you@firm.com' required aria-label='Email address'>"
            f"{hidden}<input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='{html.escape(medium)}'>"
            "<button type='submit'>Subscribe free</button></form>"
            "<p class='fine'>Free. No spam, unsubscribe in one click. Facts from public filings only, not investment advice. "
            f"By subscribing you agree to our <a href='{site}/terms.html'>Terms</a> and <a href='{site}/privacy.html'>Privacy Policy</a>.</p></div>")


def page(site: str, path: str, title: str, desc: str, body: str, crumbs: list[tuple[str, str]] | None = None,
         hero: str = "", updated: str = "", h1: str | None = None, jsonld: list[dict] | None = None,
         og_type: str = "website") -> str:
    """path はサイトルートからの相対パス（例 'company/1234.html'、トップは ''）。"""
    t = html.escape(title)
    url = f"{site}/{path}"
    nav = "".join(f"<a href='{site}/{p}'>{label}</a>" for p, label in NAV)
    nav += f"<a class='cta' href='{site}/#subscribe'>Subscribe</a>"
    cr = ""
    if crumbs:
        cr = "<p class='crumbs'><a href='" + site + "/'>Home</a> / " + " / ".join(
            (f"<a href='{site}/{p}'>{html.escape(n)}</a>" if p is not None else html.escape(n)) for p, n in crumbs) + "</p>"
    head_h1 = "" if h1 == "" else f"<h1>{html.escape(h1 or title)}</h1>"
    upd = f" Data updated through {html.escape(updated)}." if updated else ""
    ld = list(jsonld or [])
    if crumbs:  # パンくずの構造化データ（検索結果にサイト内の位置が表示される）
        items = [{"@type": "ListItem", "position": 1, "name": "Home", "item": f"{site}/"}]
        for n, (p, name) in enumerate(crumbs, start=2):
            e = {"@type": "ListItem", "position": n, "name": name}
            if p is not None:
                e["item"] = f"{site}/{p}"
            elif n == len(crumbs) + 1:
                e["item"] = url
            items.append(e)
        ld.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items})
    ld_html = "".join("<script type='application/ld+json'>" + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + "</script>" for x in ld)
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"{VERIFY}<title>{t} | Japan Stake Watch</title><meta name='description' content='{html.escape(desc)}'>"
        f"<link rel='canonical' href='{html.escape(url)}'><link rel='icon' href=\"{FAVICON}\">"
        f"<meta property='og:type' content='{og_type}'><meta property='og:site_name' content='Japan Stake Watch'>"
        f"<meta property='og:title' content='{t}'><meta property='og:description' content='{html.escape(desc)}'><meta property='og:url' content='{html.escape(url)}'>"
        "<meta name='twitter:card' content='summary'><meta name='theme-color' content='#0b2545'>"
        f"<style>{CSS}</style>{ld_html}</head><body>"
        f"<header class='site'><div class='wrap'><a class='brand' href='{site}/'>{LOGO_SVG}<span>Japan Stake Watch"
        "<small>Japan's 5% shareholding filings, in English</small></span></a>"
        f"<nav class='main' aria-label='Main'>{nav}</nav></div></header>"
        f"{hero}<main><div class='wrap'>{cr}{head_h1}{body}</div></main>"
        "<footer class='site'><div class='wrap cols3'>"
        "<div><h4>Japan Stake Watch</h4><p>An independent English digest of large shareholding reports (the “5% rule”) filed with "
        "Japan's Financial Services Agency. Facts from public filings only. Not investment advice, and not a solicitation to buy or sell any security."
        f"{upd}</p><p>Source: EDINET (Financial Services Agency of Japan), used under the Public Data License 1.0. "
        "Translated, summarised and edited by Japan Stake Watch; this is not the original government data.</p></div>"
        f"<div><h4>Browse</h4><ul><li><a href='{site}/'>Latest filings</a></li><li><a href='{site}/weeks.html'>Weekly archive</a></li>"
        f"<li><a href='{site}/proposals.html'>Proposals to management</a></li><li><a href='{site}/companies.html'>All companies</a></li>"
        f"<li><a href='{site}/filers.html'>All filers</a></li></ul></div>"
        f"<div><h4>About</h4><ul><li><a href='{site}/about.html'>About &amp; methodology</a></li><li><a href='{site}/about.html#disclaimer'>Disclaimer</a></li>"
        f"<li><a href='{site}/terms.html'>Terms of Use</a></li><li><a href='{site}/privacy.html'>Privacy Policy</a></li>"
        f"<li><a href='{site}/check/'>Checking a Japanese company?</a></li><li><a href='{site}/#subscribe'>Free weekly digest</a></li></ul></div>"
        "</div></footer></body></html>")
