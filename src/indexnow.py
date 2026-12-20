"""サイト更新後、直近2日に更新したページ（同じURLを何度も送らない）を IndexNow（Bing・Yandex・Naver等が共同で使う無料の更新通知）に知らせる。
登録・費用は不要。所有確認は sitegen が出力する docs/<鍵>.txt で行う。Googleは IndexNow 非対応のため sitemap.xml で巡回される。
失敗しても配信やサイト更新には影響させない（常に終了コード0）。
"""
from __future__ import annotations
import datetime as dt, json, os, re, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sitegen import SITE, indexnow_key


def recent_urls(sitemap: str, days: int = 2, today: dt.date | None = None) -> list[str]:
    cut = ((today or dt.date.today()) - dt.timedelta(days=days)).isoformat()
    out = []
    for loc, mod in re.findall(r"<url><loc>([^<]+)</loc>(?:<lastmod>([^<]+)</lastmod>)?</url>", sitemap):
        if mod and mod >= cut:
            out.append(loc.replace("&amp;", "&"))
    return out


def new_urls(sitemap: str, old_sitemap: str) -> list[str]:
    """公開中（更新前）のsitemapに無かったURL＝新しく増えたページ。解説ページや過去分の会社ページは lastmod が古くても新規なので送る。"""
    pat = r"<loc>([^<]+)</loc>"
    old = set(re.findall(pat, old_sitemap))
    return [u.replace("&amp;", "&") for u in re.findall(pat, sitemap) if u not in old] if old else []


def main(docs: str = "docs", old: str = "") -> int:
    try:
        sm = open(f"{docs}/sitemap.xml").read()
        prev = open(old).read() if old and os.path.exists(old) else ""
        urls = list(dict.fromkeys(new_urls(sm, prev) + recent_urls(sm)))[:10000]
        if not urls:
            print("indexnow: nothing recent"); return 0
        key = indexnow_key()
        body = {"host": urllib.parse.urlparse(SITE).hostname, "key": key, "keyLocation": f"{SITE}/{key}.txt", "urlList": urls}
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"indexnow: {len(urls)} urls, HTTP {r.status}")
    except Exception as e:  # noqa: BLE001
        print(f"indexnow skipped: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
