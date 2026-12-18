"""data/filings/*.json から検索流入用の英語サイト（静的HTML）を生成する。
会社ごとのページ（"Who owns 5%+ of <company>"）を自動で増やし、放置でも検索から読者が来る構造にする。
デザインは layout.py に共通化（ヘッダー・表・スマホ表示・フッターの免責）。"""
from __future__ import annotations
import glob, html, json, os, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout
from stakewatch import load_en_names, nfkc, check_item

SITE = os.environ.get("SITE_URL") or "https://tera8643.github.io/japan-stake-watch"
SIGNUP = os.environ.get("SIGNUP_URL") or "https://buttondown.com/japanstakewatch"
CSS = layout.CSS
ACTIVIST_LONG = "Purpose includes making important proposals to management (activist intent)"


def _purpose(i) -> str:
    return "Proposals to management" if i["purpose"] == ACTIVIST_LONG else i["purpose"]


def _stake(i) -> str:
    return "n/a" if i["ratio"] is None else "%.2f%%" % i["ratio"]


def _chg(i) -> str:
    c = i["change"]
    if c is None:
        return "<span class='badge b-new'>New 5%+</span>"
    if abs(c) < 0.005:
        return "<span class='flat'>0.00pt</span>"
    return f"<span class='{'up' if c > 0 else 'down'}'>{'▲' if c > 0 else '▼'} {abs(c):.2f}pt</span>"


def _name(n: str, ja: str | None = None) -> str:
    s = html.escape(n)
    if ja and ja != n:
        s += f"<span class='ja' lang='ja'>{html.escape(ja)}</span>"
    return s


def rows(items, with_company=False, with_filer=True):
    out = []
    for i in items:
        flag = " <span class='badge b-flag' title='Filer states it may make important proposals to management'>⚑ Proposals</span>" if i["activist_flag"] else ""
        amd = " <span class='badge b-amd'>Amended</span>" if i.get("is_amendment") else ""
        co = (f"<td class='lead-cell' data-label='Company'><a href='{SITE}/company/{i['code']}.html'>{_name(i['issuer'])}</a> "
              f"<span class='muted'>{html.escape(i['code'])}</span></td>") if with_company else ""
        fl = f"<td{'' if with_company else ' class=lead-cell'} data-label='Filer'>{_name(i['filer'])}{amd}</td>" if with_filer else ""
        out.append(f"<tr><td class='date' data-label='Filed'>{html.escape(i['submitted'][:10])}</td>{co}{fl}"
                   f"<td class='num' data-label='Stake'>{_stake(i)}</td><td class='num' data-label='Change'>{_chg(i)}</td>"
                   f"<td data-label='Purpose'>{html.escape(_purpose(i))}{flag}</td>"
                   f"<td class='src' data-label='Source'><a href='{html.escape(i['url'])}' rel='nofollow noopener'>EDINET ↗</a></td></tr>")
    head = ("<th>Filed</th>" + ("<th>Company</th>" if with_company else "") + ("<th>Filer</th>" if with_filer else "")
            + "<th class='num'>Stake</th><th class='num'>Change</th><th>Purpose</th><th>Source</th>")
    return (f"<div class='tbl'><table class='data'><thead><tr>{head}</tr></thead><tbody>{''.join(out)}</tbody></table></div>"
            "<p class='legend'>Stake = holding ratio reported in the filing. Change = points vs. the filer's previous report. "
            "“New 5%+” = first report (the filer crossed 5%). ⚑ = filer states it may make important proposals to management.</p>")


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


def stats(items) -> str:
    n_up = sum(1 for i in items if (i["change"] or 0) > 0)
    n_down = sum(1 for i in items if (i["change"] or 0) < 0)
    n_new = sum(1 for i in items if i["change"] is None)
    n_flag = sum(1 for i in items if i["activist_flag"])
    cells = [(len(items), "filings"), (n_new, "new 5%+ positions"), (n_up, "increases"), (n_down, "decreases"), (n_flag, "⚑ may make proposals")]
    return "<div class='stats'>" + "".join(f"<div class='stat'><b>{v}</b><span>{l}</span></div>" for v, l in cells) + "</div>"


def company_summary(name, code, items):
    """事実だけを並べた英語の解説文（推奨・評価はしない）。"""
    holders = {}
    for i in sorted(items, key=lambda i: i["submitted"]):
        holders[i["filer"]] = i  # 提出者ごとの最新
    top = sorted((h for h in holders.values() if h["ratio"] is not None), key=lambda h: h["ratio"], reverse=True)
    last = items[0]
    parts = [f"<p class='lead'>This page lists large shareholding reports (the 5% rule filings) for <b>{html.escape(name)}</b> "
             f"(TSE code {code}) that were filed on EDINET and tracked by Japan Stake Watch. "
             f"It covers {len(items)} filing{'s' if len(items) != 1 else ''} from {len(holders)} filer{'s' if len(holders) != 1 else ''}.</p>"]
    if last["ratio"] is not None:
        move = ("a new 5%+ position" if last["change"] is None else
                "an increase of %.2f points" % last["change"] if last["change"] > 0 else
                "a decrease of %.2f points" % -last["change"] if last["change"] < 0 else "no change in the stake")
        parts.append(f"<p>The most recent filing was submitted on {html.escape(last['submitted'][:10])} by "
                     f"{html.escape(last['filer'])}, reporting a stake of {pct(last['ratio'])} ({move}). "
                     f"Stated purpose: {html.escape(_purpose(last).lower())}.</p>")
    if top:
        r = "".join(f"<tr><td class='lead-cell' data-label='Filer'>{html.escape(h['filer'])}</td><td class='num' data-label='Stake'>{pct(h['ratio'])}</td>"
                    f"<td class='date' data-label='As of'>{html.escape(h['submitted'][:10])}</td></tr>" for h in top[:5])
        parts.append("<h2>Latest reported stakes by filer</h2><div class='tbl'><table class='data'><thead><tr><th>Filer</th>"
                     f"<th class='num'>Stake</th><th>As of</th></tr></thead><tbody>{r}</tbody></table></div>")
    if any(i["activist_flag"] for i in items):
        parts.append("<p class='box'>⚑ At least one filer stated that it may make proposals to management (重要提案行為). "
                     "This is a disclosure category, not a judgement about the filer.</p>")
    return "".join(parts)


def _localise(i, en_by_code):
    """古いデータにも英語社名を当て、全角・空白の乱れを正規化する。"""
    i = dict(i)
    ja = nfkc(i.get("issuer_ja") or i["issuer"])
    en = en_by_code.get(i.get("code", ""))
    i["issuer"] = en if en else nfkc(i["issuer"])
    i["issuer_ja"] = ja if ja != i["issuer"] else None
    i["filer"] = nfkc(i["filer"])
    return i


def build(data_dir="data/filings", out="docs", codelist="codelist/EdinetcodeDlInfo.csv") -> int:
    en_by_code, _ = load_en_names(codelist)
    by_co, seen, weeks = defaultdict(list), set(), {}
    for f in sorted(glob.glob(f"{data_dir}/*.json"), reverse=True):  # 新しいデータ（英語名など修正後）を優先
        stem = os.path.basename(f)[:-5]
        for i in json.load(open(f)):
            if i["doc_id"] in seen or not i.get("code"):
                continue
            if check_item(i):  # 配信と同じ基準: 検証を通らない報告は載せない
                seen.add(i["doc_id"]); continue
            seen.add(i["doc_id"]); i = _localise(i, en_by_code); by_co[i["code"]].append(i)
            if stem.endswith("-weekly"):
                weeks.setdefault(stem[:10], []).append(i)
    for d in ("company", "filer", "week"):
        os.makedirs(f"{out}/{d}", exist_ok=True)
    urls = []  # (url, lastmod)
    all_items = [i for v in by_co.values() for i in v]
    newest = max((i["submitted"][:10] for i in all_items), default="")

    def write(path, title, desc, body, **kw):
        open(f"{out}/{path or 'index.html'}", "w").write(layout.page(SITE, path, title, desc, body, updated=newest, **kw))

    for code, items in by_co.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        name = items[0]["issuer"]
        ja = items[0].get("issuer_ja")
        title = f"{name} ({code}) — major shareholders and 5% filings"
        sub = f"<p class='muted' lang='ja'>{html.escape(ja)} · TSE {code}</p>" if ja else ""
        body = sub + company_summary(name, code, items) + "<h2>All filings</h2>" + rows(items) + layout.subscribe_box(SITE, "company")
        write(f"company/{code}.html", title, f"Who owns 5% or more of {name} ({code})? Large shareholding filings in English.", body,
              crumbs=[("companies.html", "Companies"), (None, f"{name} ({code})")])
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
        intro = (f"<p class='lead'>Japanese listed companies in which <b>{html.escape(name)}</b> reported holding 5% or more, "
                 f"based on large shareholding reports filed on EDINET. {len(items)} filing{'s' if len(items) != 1 else ''} "
                 f"across {len(cos)} compan{'ies' if len(cos) != 1 else 'y'}.</p>")
        write(f"filer/{sl}.html", f"{name} — Japanese stocks with 5%+ stakes",
              f"Japanese companies where {name} holds 5% or more, from EDINET large shareholding reports, in English.",
              intro + rows(items, with_company=True, with_filer=False) + layout.subscribe_box(SITE, "filer"),
              crumbs=[(None, "Filers"), (None, name)])
        urls.append((f"{SITE}/filer/{sl}.html", items[0]["submitted"][:10]))

    for wk, items in weeks.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        n_up = sum(1 for i in items if (i["change"] or 0) > 0)
        n_down = sum(1 for i in items if (i["change"] or 0) < 0)
        n_new = sum(1 for i in items if i["change"] is None)
        n_flag = sum(1 for i in items if i["activist_flag"])
        intro = (f"<p class='lead'>{len(items)} large shareholding reports were tracked for the week ending {wk}: "
                 f"{n_new} new 5%+ positions, {n_up} increases and {n_down} decreases. "
                 f"{n_flag} filer{'s' if n_flag != 1 else ''} stated that they may make proposals to management.</p>")
        write(f"week/{wk}.html", f"Japan 5% shareholding filings — week ending {wk}",
              f"All Japanese large shareholding (5% rule) reports filed in the week ending {wk}, in English.",
              intro + stats(items) + layout.subscribe_box(SITE, "week") + "<h2>All filings this week</h2>" + rows(items, with_company=True),
              crumbs=[("weeks.html", "Weekly archive"), (None, f"Week ending {wk}")])
        urls.append((f"{SITE}/week/{wk}.html", wk))

    wk_list = "".join(f"<li><a href='{SITE}/week/{w}.html'>Week ending {w}</a> <span class='muted'>· {len(v)} filings</span></li>"
                      for w, v in sorted(weeks.items(), reverse=True))
    write("weeks.html", "Weekly archive of Japan 5% filings", "Every weekly digest of Japanese large shareholding reports, in English.",
          f"<p class='lead'>Each week's large shareholding reports, as summarised in the Saturday digest.</p><ul class='cols'>{wk_list}</ul>"
          + layout.subscribe_box(SITE, "weeks"), crumbs=[(None, "Weekly archive")])
    urls.append((f"{SITE}/weeks.html", newest))

    flagged = sorted((i for i in all_items if i["activist_flag"]), key=lambda i: i["submitted"], reverse=True)
    write("proposals.html", "Japan 5% filers that may make proposals to management",
          "Large shareholding reports in Japan where the filer states it may make important proposals to management (activist-style disclosures), in English.",
          "<p class='lead'>Filings where the stated purpose or the important-proposal field indicates the filer may make proposals to management. "
          "This includes activist investors but also parent companies and tender offer bidders, so check each filing.</p>"
          + rows(flagged, with_company=True) + layout.subscribe_box(SITE, "proposals"), crumbs=[(None, "Proposals to management")])
    urls.append((f"{SITE}/proposals.html", newest))

    co_sorted = sorted(by_co.items(), key=lambda kv: kv[1][0]["issuer"].lower())
    co_list = "".join(f"<li><a href='{SITE}/company/{c}.html'>{html.escape(v[0]['issuer'])}</a> <span class='muted'>{c}</span></li>" for c, v in co_sorted)
    write("companies.html", "Japanese companies with 5% shareholding filings", "All Japanese listed companies tracked by Japan Stake Watch, with their large shareholding reports in English.",
          f"<p class='lead'>{len(by_co)} listed companies with at least one large shareholding report tracked so far.</p>"
          "<input class='filter' id='q' type='search' placeholder='Filter by name or code…' aria-label='Filter companies'>"
          f"<ul class='cols' id='cl'>{co_list}</ul>"
          "<script>document.getElementById('q').addEventListener('input',function(e){var q=e.target.value.toLowerCase();"
          "document.querySelectorAll('#cl li').forEach(function(li){li.style.display=li.textContent.toLowerCase().indexOf(q)<0?'none':''})})</script>",
          crumbs=[(None, "Companies")])
    urls.append((f"{SITE}/companies.html", newest))

    write("about.html", "About Japan Stake Watch and our methodology",
          "What Japan Stake Watch covers, how the data is collected from EDINET, how it is translated, and its limitations.",
          ABOUT + layout.subscribe_box(SITE, "about"), crumbs=[(None, "About & methodology")], h1="About & methodology")
    urls.append((f"{SITE}/about.html", None))

    import legal
    write("privacy.html", "Privacy Policy", "How Japan Stake Watch collects and uses email addresses and other personal data.",
          legal.PRIVACY, crumbs=[(None, "Privacy Policy")])
    write("terms.html", "Terms of Use", "Terms of use for the Japan Stake Watch website and email digest. Factual information only, not investment advice.",
          legal.TERMS, crumbs=[(None, "Terms of Use")])
    urls += [(f"{SITE}/privacy.html", None), (f"{SITE}/terms.html", None)]

    latest_wk = max(weeks) if weeks else None
    latest = sorted(all_items, key=lambda i: i["submitted"], reverse=True)[:50]
    fl_links = "".join(f"<li><a href='{SITE}/filer/{sl}.html'>{html.escape(v[0]['filer'])}</a> <span class='muted'>· {len(v)}</span></li>"
                       for sl, v in sorted(by_filer.items(), key=lambda kv: -len(kv[1]))[:30])
    hero = ("<section class='hero'><div class='wrap'><h1>Japan's 5% shareholding filings, in English</h1>"
            "<p class='lead'>Every week we read all large shareholding reports filed with Japan's Financial Services Agency and summarise them in English: "
            "who crossed 5%, who added or cut, and who says they may make proposals to management.</p>"
            + (f"<p class='muted small' style='margin:14px 0 0'>Week ending {latest_wk}</p>" + stats(weeks[latest_wk]) if latest_wk else "")
            + "<div id='subscribe'>" + layout.subscribe_box(SITE, "home") + "</div></div></section>")
    body = ("<h2>Latest filings</h2>" + rows(latest, with_company=True)
            + f"<p><a href='{SITE}/proposals.html'>All filers that may make proposals →</a> &nbsp; "
            + (f"<a href='{SITE}/week/{latest_wk}.html'>Full list for the week ending {latest_wk} →</a>" if latest_wk else "") + "</p>"
            + "<div class='box'><h3 style='margin-top:0'>What is a large shareholding report?</h3>"
            "<p style='margin:0'>Under Japan's Financial Instruments and Exchange Act, anyone who comes to hold more than 5% of a listed company's shares "
            "must file a large shareholding report within five business days, and file a change report when the stake moves by one percentage point "
            f"or more. Filings are published on EDINET, mostly in Japanese. <a href='{SITE}/about.html'>How we process them →</a></p></div>"
            + (f"<h2>Most active filers</h2><ul class='cols'>{fl_links}</ul>" if fl_links else "")
            + f"<p><a href='{SITE}/companies.html'>Browse all {len(by_co)} companies →</a> &nbsp; <a href='{SITE}/weeks.html'>Weekly archive →</a></p>")
    write("", "Japan 5% shareholding filings in English",
          "Weekly English digest of Japan's large shareholding reports (5% rule), including activist stakes.", body, hero=hero, h1="")
    urls.insert(0, (f"{SITE}/", newest))
    import checkpage  # 需要テスト: 英語チェックレポートの事前登録ページ
    urls.append((checkpage.build(out, SITE, CSS, layout.VERIFY), None))
    open(f"{out}/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(f"<url><loc>{html.escape(u)}</loc>" + (f"<lastmod>{m}</lastmod>" if m else "") + "</url>" for u, m in urls) + "</urlset>")
    open(f"{out}/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    return len(by_co)


ABOUT = """<div class='prose'>
<p class='lead'>Japan Stake Watch is an independent English digest of Japan's large shareholding reports, the filings required under the “5% rule”.
It is written for investors, analysts and journalists outside Japan who follow ownership changes in Japanese listed companies but do not read the original Japanese filings every day.</p>

<h2 id='what'>What we cover</h2>
<ul>
<li><b>Large shareholding reports</b> (大量保有報告書): filed when a holder's stake in a listed company exceeds 5%.</li>
<li><b>Change reports</b> (変更報告書): filed when that stake moves by one percentage point or more, or when key details change.</li>
<li><b>Amendments</b> (訂正報告書): corrections to earlier filings, marked “Amended”.</li>
</ul>
<p>The weekly email covers every report filed in the previous seven days. This website keeps a page for each company and for each filer with an English name.</p>

<h2 id='method'>Methodology</h2>
<ol>
<li><b>Collection.</b> Every weekday we query the official EDINET API of the Financial Services Agency for all large shareholding filings submitted that day.</li>
<li><b>Extraction.</b> We read the structured XBRL data attached to each filing: issuer, securities code, filer, holding ratio, the ratio in the previous report, stated purpose of holding and the “important proposals” field. Where holders file jointly, we use the joint total.</li>
<li><b>Change.</b> “Change” is the difference, in percentage points, between the current holding ratio and the ratio stated in the filer's previous report. “New 5%+” means there was no previous report.</li>
<li><b>English names.</b> Company and filer names use the official English names registered on EDINET where available. Otherwise the name is shown as filed, in Japanese.</li>
<li><b>Purpose.</b> The stated purpose of holding is mapped to a short English category (for example “Pure investment” or “Strategic / business-relationship holding”) by fixed rules, not by a language model. Anything that does not match a rule is labelled “Other (see original filing)”.</li>
<li><b>⚑ Proposals.</b> A filing is flagged when the stated purpose mentions important proposals (重要提案行為) or the dedicated field is filled in. This category includes activist investors, but also parent companies and tender offer bidders. It describes what the filer disclosed and is not a judgement about the filer.</li>
<li><b>Quality checks.</b> Each filing is checked automatically before publishing. Filings whose values look inconsistent (for example, a stake outside 0–100%, or both the current and previous stake below 5%) are held back until verified. If the API returns no filings, fewer than 70% of filings pass the checks, or more than 25% are held back, the weekly email is not sent.</li>
</ol>

<h2 id='limits'>Limitations</h2>
<ul>
<li>Figures are taken from the filings as submitted. Filers sometimes correct them later, so always check the original filing (every row links to it on EDINET).</li>
<li>Holding ratios are those reported by the filer and may differ from figures based on the latest share count.</li>
<li>Translation of names and purposes is automated and may be imperfect.</li>
</ul>

<h2 id='disclaimer'>Disclaimer</h2>
<p>Japan Stake Watch publishes factual summaries of public regulatory filings. It does not provide investment advice, does not recommend or rate any security,
and does not answer individual investment questions. Every reader receives the same content. Nothing on this site or in the email is an offer or solicitation
to buy or sell any security. Use the information at your own risk and verify it against the original filing before making any decision.</p>

<h2 id='license'>Data source and licence</h2>
<p>Source: EDINET, operated by the Financial Services Agency of Japan, used under the
<a href='https://www.digital.go.jp/resources/open_data/public_data_license_v1.0' rel='nofollow noopener'>Public Data License 1.0</a>.
The content has been translated, summarised and edited by Japan Stake Watch; it is not the original government data, and the Financial Services Agency is not responsible for it.</p>

<h2 id='contact'>Corrections</h2>
<p>Spotted an error? Reply to any digest email and we will review it.</p>
</div>"""


if __name__ == "__main__":
    print(build(*sys.argv[1:]), "company pages")
