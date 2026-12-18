"""data/filings/*.json から検索流入用の英語サイト（静的HTML）を生成する。
会社ごとのページ（"Who owns 5%+ of <company>"）を自動で増やし、放置でも検索から読者が来る構造にする。"""
from __future__ import annotations
import glob, html, json, os, sys
from collections import defaultdict

SITE = os.environ.get("SITE_URL") or "https://tera8643.github.io/japan-stake-watch"
SIGNUP = os.environ.get("SIGNUP_URL") or "https://buttondown.com/japanstakewatch"
CSS = "body{font-family:system-ui,sans-serif;max-width:860px;margin:auto;padding:16px;line-height:1.6;color:#1d2433}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:6px;font-size:14px}a.btn{background:#1f5eff;color:#fff;padding:10px 16px;border-radius:6px;text-decoration:none}"
FOOT = ("<hr><p><small>Source: EDINET (Financial Services Agency of Japan), Public Data License 1.0. "
        "Translated and edited by Japan Stake Watch; not the original government data. Not investment advice.</small></p>")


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


def build(data_dir="data/filings", out="docs") -> int:
    by_co, seen = defaultdict(list), set()
    for f in sorted(glob.glob(f"{data_dir}/*.json"), reverse=True):  # 新しいデータ（英語名など修正後）を優先
        for i in json.load(open(f)):
            if i["doc_id"] in seen or not i.get("code"):
                continue
            seen.add(i["doc_id"]); by_co[i["code"]].append(i)
    os.makedirs(f"{out}/company", exist_ok=True)
    urls = [f"{SITE}/"]
    for code, items in by_co.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        name = items[0]["issuer"]
        title = f"{name} ({code}) — major shareholders and 5% filings"
        open(f"{out}/company/{code}.html", "w").write(page(title, f"Who owns 5% or more of {name} ({code})? Large shareholding filings in English.", rows(items)))
        urls.append(f"{SITE}/company/{code}.html")
    latest = sorted((i for v in by_co.values() for i in v), key=lambda i: i["submitted"], reverse=True)[:50]
    links = "".join(f"<li><a href='company/{c}.html'>{html.escape(v[0]['issuer'])} ({c})</a></li>" for c, v in sorted(by_co.items()))
    open(f"{out}/index.html", "w").write(page("Japan 5% shareholding filings in English",
         "Weekly English digest of Japan's large shareholding reports (5% rule), including activist stakes.",
         "<h2>Latest filings</h2>" + rows(latest, with_company=True) + f"<h2>Companies</h2><ul>{links}</ul>"))
    open(f"{out}/sitemap.xml", "w").write("<?xml version='1.0' encoding='UTF-8'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
                                          + "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>")
    open(f"{out}/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    return len(by_co)


if __name__ == "__main__":
    print(build(*sys.argv[1:]), "company pages")
