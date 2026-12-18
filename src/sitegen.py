"""data/filings/*.json から検索流入用の英語サイト（静的HTML）を生成する。
会社ごとのページ（"Who owns 5%+ of <company>"）を自動で増やし、放置でも検索から読者が来る構造にする。"""
from __future__ import annotations
import glob, html, json, os, sys
from collections import defaultdict

SITE = os.environ.get("SITE_URL") or "https://tera8643.github.io/japan-stake-watch"
SIGNUP = os.environ.get("SIGNUP_URL") or "https://buttondown.com/japanstakewatch"
CSS = "body{font-family:system-ui,sans-serif;max-width:860px;margin:auto;padding:16px;line-height:1.6;color:#1d2433}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:6px;font-size:14px}a.btn{background:#1f5eff;color:#fff;padding:10px 16px;border-radius:6px;text-decoration:none}"
FOOT = ("<hr><p><small>Source: EDINET (Financial Services Agency of Japan), Public Data License 1.0. "
        "Translated and edited by Japan Stake Watch; not the original government data. Not investment advice. "
        f"<a href='{SITE}/check/'>Checking a Japanese company? Free guide →</a></small></p>")


def page(title: str, desc: str, body: str) -> str:
    t = html.escape(title)
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<meta name='google-site-verification' content='N9mMq-gy4V20LB2NUa3iu9hLFDw58RwpY83ELVfB4Us'>"
            f"<title>{t}</title><meta name='description' content='{html.escape(desc)}'><style>{CSS}</style></head><body>"
            f"<p><a href='{SITE}/'>Japan Stake Watch</a></p><h1>{t}</h1>{body}"
            f"<p><a class='btn' href='{SIGNUP}'>Get the free weekly digest</a></p>{FOOT}</body></html>")


def rows(items, with_company=False):
    def stake(i):
        return "" if i["ratio"] is None else "%.2f%%" % i["ratio"]

    def chg(i):
        return "new" if i["change"] is None else "%+.2fpt" % i["change"]
    def co(i):
        if not with_company:
            return ""
        return f"<td><a href='{SITE}/company/{i['code']}.html'>{html.escape(i['issuer'])} ({i['code']})</a></td>"
    r = "".join(f"<tr><td>{html.escape(i['submitted'][:10])}</td>{co(i)}<td>{html.escape(i['filer'])}</td>"
                f"<td>{stake(i)}</td><td>{chg(i)}</td>"
                f"<td>{html.escape(i['purpose'])}{' ⚑' if i['activist_flag'] else ''}</td>"
                f"<td><a href='{i['url']}' rel='nofollow'>filing</a></td></tr>" for i in items)
    head_co = "<th>Company</th>" if with_company else ""
    return f"<table><tr><th>Date</th>{head_co}<th>Filer</th><th>Stake</th><th>Change</th><th>Purpose</th><th>Source</th></tr>{r}</table>"


def slug(name: str) -> str | None:
    """英語（ASCII）名の提出者だけページを作る。日本語名は検索需要が低いので対象外。"""
    if not name or not name.isascii():
        return None
    out = "".join(c.lower() if c.isalnum() else "-" for c in name)
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")[:80] or None


def pct(x):
    return "n/a" if x is None else "%.2f%%" % x


def company_summary(name, code, items):
    """事実だけを並べた英語の解説文（推奨・評価はしない）。"""
    holders = {}
    for i in sorted(items, key=lambda i: i["submitted"]):
        holders[i["filer"]] = i  # 提出者ごとの最新
    top = sorted((h for h in holders.values() if h["ratio"] is not None), key=lambda h: h["ratio"], reverse=True)
    last = items[0]
    parts = [f"<p>This page lists large shareholding reports (the 5% rule filings) for <b>{html.escape(name)}</b> "
             f"(TSE code {code}) that were filed on EDINET and tracked by Japan Stake Watch. "
             f"It covers {len(items)} filing{'s' if len(items) != 1 else ''} from {len(holders)} filer{'s' if len(holders) != 1 else ''}.</p>"]
    if last["ratio"] is not None:
        move = ("a new 5%+ position" if last["change"] is None else
                "an increase of %.2f points" % last["change"] if last["change"] > 0 else
                "a decrease of %.2f points" % -last["change"] if last["change"] < 0 else "no change in the stake")
        parts.append(f"<p>The most recent filing was submitted on {html.escape(last['submitted'][:10])} by "
                     f"{html.escape(last['filer'])}, reporting a stake of {pct(last['ratio'])} ({move}). "
                     f"Stated purpose: {html.escape(last['purpose'].lower())}.</p>")
    if top:
        li = "".join(f"<li>{html.escape(h['filer'])}: {pct(h['ratio'])} (as of {html.escape(h['submitted'][:10])})</li>" for h in top[:5])
        parts.append(f"<h2>Latest reported stakes by filer</h2><ul>{li}</ul>")
    if any(i["activist_flag"] for i in items):
        parts.append("<p>At least one filer stated that it may make proposals to management (重要提案行為). "
                     "This is a disclosure category, not a judgement about the filer.</p>")
    return "".join(parts)


def build(data_dir="data/filings", out="docs") -> int:
    by_co, seen, weeks = defaultdict(list), set(), {}
    for f in sorted(glob.glob(f"{data_dir}/*.json"), reverse=True):  # 新しいデータ（英語名など修正後）を優先
        stem = os.path.basename(f)[:-5]
        for i in json.load(open(f)):
            if i["doc_id"] in seen or not i.get("code"):
                continue
            seen.add(i["doc_id"]); by_co[i["code"]].append(i)
            if stem.endswith("-weekly"):
                weeks.setdefault(stem[:10], []).append(i)
    for d in ("company", "filer", "week"):
        os.makedirs(f"{out}/{d}", exist_ok=True)
    urls = []  # (url, lastmod)
    all_items = [i for v in by_co.values() for i in v]
    newest = max((i["submitted"][:10] for i in all_items), default="")

    for code, items in by_co.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        name = items[0]["issuer"]
        title = f"{name} ({code}) — major shareholders and 5% filings"
        body = company_summary(name, code, items) + "<h2>All filings</h2>" + rows(items)
        open(f"{out}/company/{code}.html", "w").write(page(title, f"Who owns 5% or more of {name} ({code})? Large shareholding filings in English.", body))
        urls.append((f"{SITE}/company/{code}.html", items[0]["submitted"][:10]))

    by_filer = defaultdict(list)
    for i in all_items:
        sl = slug(i["filer"])
        if sl:
            by_filer[sl].append(i)
    for sl, items in by_filer.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        name = items[0]["filer"]
        cos = {i["code"] for i in items}
        intro = (f"<p>Japanese listed companies in which <b>{html.escape(name)}</b> reported holding 5% or more, "
                 f"based on large shareholding reports filed on EDINET. {len(items)} filing{'s' if len(items) != 1 else ''} "
                 f"across {len(cos)} compan{'ies' if len(cos) != 1 else 'y'}.</p>")
        open(f"{out}/filer/{sl}.html", "w").write(page(f"{name} — Japanese stocks with 5%+ stakes",
             f"Japanese companies where {name} holds 5% or more, from EDINET large shareholding reports, in English.",
             intro + rows(items, with_company=True)))
        urls.append((f"{SITE}/filer/{sl}.html", items[0]["submitted"][:10]))

    for wk, items in weeks.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        n_up = sum(1 for i in items if (i["change"] or 0) > 0)
        n_down = sum(1 for i in items if (i["change"] or 0) < 0)
        n_new = sum(1 for i in items if i["change"] is None)
        n_flag = sum(1 for i in items if i["activist_flag"])
        intro = (f"<p>{len(items)} large shareholding reports were tracked for the week ending {wk}: "
                 f"{n_new} new 5%+ positions, {n_up} increases and {n_down} decreases. "
                 f"{n_flag} filer{'s' if n_flag != 1 else ''} stated that they may make proposals to management.</p>")
        open(f"{out}/week/{wk}.html", "w").write(page(f"Japan 5% shareholding filings — week ending {wk}",
             f"All Japanese large shareholding (5% rule) reports filed in the week ending {wk}, in English.",
             intro + rows(items, with_company=True)))
        urls.append((f"{SITE}/week/{wk}.html", wk))

    flagged = sorted((i for i in all_items if i["activist_flag"]), key=lambda i: i["submitted"], reverse=True)
    open(f"{out}/proposals.html", "w").write(page("Japan 5% filers that may make proposals to management",
         "Large shareholding reports in Japan where the filer states it may make important proposals to management (activist-style disclosures), in English.",
         "<p>Filings where the stated purpose or the important-proposal field indicates the filer may make proposals to management. "
         "This includes activist investors but also parent companies and tender offer bidders, so check each filing.</p>"
         + rows(flagged, with_company=True)))
    urls.append((f"{SITE}/proposals.html", newest))

    latest = sorted(all_items, key=lambda i: i["submitted"], reverse=True)[:50]
    links = "".join(f"<li><a href='company/{c}.html'>{html.escape(v[0]['issuer'])} ({c})</a></li>" for c, v in sorted(by_co.items()))
    wk_links = "".join(f"<li><a href='week/{w}.html'>Week ending {w}</a></li>" for w in sorted(weeks, reverse=True))
    fl_links = "".join(f"<li><a href='filer/{sl}.html'>{html.escape(v[0]['filer'])}</a> ({len(v)})</li>"
                       for sl, v in sorted(by_filer.items(), key=lambda kv: -len(kv[1]))[:40])
    open(f"{out}/index.html", "w").write(page("Japan 5% shareholding filings in English",
         "Weekly English digest of Japan's large shareholding reports (5% rule), including activist stakes.",
         "<p>Every week, Japan Stake Watch reads all large shareholding reports filed on EDINET and summarises them in English: "
         "who crossed 5%, who added or cut, and who says they may make proposals to management. "
         "<a href='proposals.html'>See filers that may make proposals →</a></p>"
         "<h2>Latest filings</h2>" + rows(latest, with_company=True)
         + f"<h2>Weekly archive</h2><ul>{wk_links}</ul><h2>Most active filers</h2><ul>{fl_links}</ul><h2>Companies</h2><ul>{links}</ul>"))
    urls.insert(0, (f"{SITE}/", newest))
    import checkpage  # 需要テスト: 英語チェックレポートの事前登録ページ
    urls.append((checkpage.build(out, SITE, CSS, "<meta name='google-site-verification' content='N9mMq-gy4V20LB2NUa3iu9hLFDw58RwpY83ELVfB4Us'>"), None))
    open(f"{out}/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(f"<url><loc>{html.escape(u)}</loc>" + (f"<lastmod>{m}</lastmod>" if m else "") + "</url>" for u, m in urls) + "</urlset>")
    open(f"{out}/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    return len(by_co)


if __name__ == "__main__":
    print(build(*sys.argv[1:]), "company pages")
