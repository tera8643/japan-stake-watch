"""アクティビストの1年のまとめ（activists/YYYY.html）と、その元の表（CSV）。

書き手や記者が年末年始に引用できる数字を1ページにまとめる。文も数字もすべて記録済みの報告から規則で作り、評価や予想は書かない。
その年の12月に入ったら作り始め、翌年以降も残す。
"""
from __future__ import annotations
import csv, datetime as dt, html, io, os
from collections import defaultdict

import edge
import layout
import timeline
import tob as tob_mod

TOP = 15  # 表に載せる件数（全件はCSVにある）
META = {k: n for k, n, _, _ in edge.FAMILIES}


def years(items) -> list[str]:
    """まとめを作る年（新しい順）。記録が年の途中から始まる年と、まだ12月になっていない年は作らない。"""
    by = defaultdict(list)
    for i in items:
        by[i["submitted"][:4]].append(i["submitted"][:10])
    return sorted((y for y, ds in by.items() if min(ds)[5:7] == "01" and max(ds)[5:7] == "12"), reverse=True)


def facts(items, y: str, until: str = "12-31") -> dict:
    """y年の1月1日から until（MM-DD）までの、投資家グループ×会社ごとの動き。訂正報告は数えない。"""
    end = f"{y}-{until}"
    groups = defaultdict(list)
    for i in map(timeline.current, sorted(items, key=timeline.seq)):  # 後から訂正された報告は、直した割合で数える
        if i.get("is_amendment") or i.get("ratio") is None or i["submitted"][:10] > end:
            continue
        k = edge.family_of(i)
        if k:
            groups[(k, i["code"])].append(i)
    pos = []
    for (k, code), v in groups.items():
        cur = [i for i in v if i["submitted"][:4] == y]
        if not cur:
            continue
        before = [i for i in v if i["submitted"][:4] < y]
        held = before[-1]["ratio"] if before else None
        new = None  # グループとして5%以上を新しく報告した最初の報告（グループ内の別名義が後から出した「新規」は数えない）
        for i in cur:
            if i["change"] is None and i["ratio"] >= 5 and (held is None or held < 5):
                new = i
                break
            held = i["ratio"]
        start = before[-1]["ratio"] if before else cur[0].get("ratio_prev")
        pos.append({"k": k, "code": code, "start": start, "first": cur[0], "last": cur[-1], "new": new, "n": len(cur),
                    "peak": max([i["ratio"] for i in cur] + ([start] if start is not None else [])),
                    "change": None if start is None and not new else cur[-1]["ratio"] - (start or 0)})  # 年初の割合が分からないものは比べない
    fam = defaultdict(lambda: {"n": 0, "cos": 0, "new": 0})
    for p in pos:
        f = fam[p["k"]]
        f["n"] += p["n"]
        f["cos"] += 1
        f["new"] += bool(p["new"])
    return {"pos": pos, "fam": dict(fam), "n": sum(p["n"] for p in pos), "cos": len({p["code"] for p in pos}),
            "new": sum(bool(p["new"]) for p in pos),
            "left": [p for p in pos if p["last"]["ratio"] < 5 <= p["peak"]]}


def offers(tob_items, y: str) -> dict:
    """会社ごとの、その年に届出のあった公開買付（自社株買いと撤回されたものを除く。新しいものを1件）。"""
    out: dict = {}
    for d in tob_mod.deals(tob_items or []):
        if d.get("code") and not d.get("self_tender") and d["kind"] != "withdrawn" and any(x["submitted"][:4] == y for x in d["docs"]):
            out.setdefault(d["code"], d)
    return out


def shared(items, end: str) -> list[tuple[str, list]]:
    """end 時点で、2つ以上のグループが5%以上を報告している会社。"""
    last = {}
    for i in map(timeline.current, sorted(items, key=timeline.seq)):
        if not i.get("is_amendment") and i.get("ratio") is not None and i["submitted"][:10] <= end:
            k = edge.family_of(i)
            if k:
                last[(i["code"], k)] = i
    by = defaultdict(list)
    for (code, k), i in last.items():
        if i["ratio"] >= 5:
            by[code].append((k, i))
    return sorted(((c, sorted(v, key=lambda t: -t[1]["ratio"])) for c, v in by.items() if len(v) > 1),
                  key=lambda t: -sum(i["ratio"] for _, i in t[1]))


def _n(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def _day(d: str) -> str:
    x = dt.date.fromisoformat(d)
    return f"{x.day} {x.strftime('%B %Y')}"


def chart(cur: dict, prev: dict | None, y: str, until: str = "") -> str:
    """投資家ごとの新規5%の数。今年を朱、前年を薄い色の横棒で並べる（数字も書くので色だけに頼らない）。"""
    py = str(int(y) - 1)
    ks = sorted((k for k in META if cur["fam"].get(k, {}).get("new") or (prev and prev["fam"].get(k, {}).get("new"))),
                key=lambda k: (-cur["fam"].get(k, {}).get("new", 0), META[k]))
    if len(ks) < 2:
        return ""
    val = lambda f, k: f["fam"].get(k, {}).get("new", 0) if f else 0
    top = max([val(cur, k) for k in ks] + [val(prev, k) for k in ks])

    def bar(k, v, yr, cls):
        return f"<span class='{cls}' title='{html.escape(META[k])}, {yr}: {v}'><i style='width:{v / top * 88:.1f}%'></i>{v}</span>"  # 残りの幅に数字を置く

    rows = "".join(f"<div><span class='bl'>{html.escape(META[k])}</span><span class='bt'>{bar(k, val(cur, k), y, 'now')}"
                   + (bar(k, val(prev, k), py, "was") if prev else "") + "</span></div>" for k in ks)
    key = f"<ul class='key'><li><span class='now'></span>{y}</li><li><span class='was'></span>{py}</li></ul>" if prev else ""
    return (f"<figure class='chart bars'>{key}{rows}<figcaption>Companies in which each investor first reported 5% or more"
            f" during the year{' (both years to the same date)' if prev and until else ''}.</figcaption></figure>")


def page_body(site: str, y: str, cur: dict, prev: dict | None, both: list, tobs: dict, newest: str) -> str:
    py = str(int(y) - 1)
    e = html.escape
    partial = newest[:4] == y
    asof = newest if partial else f"{y}-12-31"
    co = lambda i: f"<a href='{site}/company/{i['code']}.html'>{e(i['issuer'])}</a> <span class='muted'>{i['code']}</span>"
    inv = lambda k: f"<a href='{site}/activists/{k}.html'>{e(META[k])}</a>"
    src = lambda i: f"<a href='{e(i['url'])}' rel='nofollow noopener'>EDINET ↗</a>"
    pct = lambda r: "%.2f%%" % r

    def offer(q):
        d = tobs.get(q["code"])
        if not d:
            return "·"
        own = edge.family_of({"filer": d["bidder"], "filer_ja": d.get("bidder_ja")}) == q["k"]  # 投資家自身（または同じグループ）による買付
        return e(edge.bidder_en(d)) + (" (its own bid)" if own else "") + (f" <span class='muted small'>{d['launched']}</span>" if d.get("launched") else "")

    fams = sorted(cur["fam"].items(), key=lambda kv: (-kv[1]["n"], META[kv[0]]))
    had = "had " if partial else ""
    lead = (f"{f'By {_day(asof)}' if partial else f'In {y}'}, {_n(len(fams), 'activist investor')} {had}filed {_n(cur['n'], 'report')} on {_n(cur['cos'], 'Japanese company', 'Japanese companies')} "
            f"under the 5% rule, and disclosed {_n(cur['new'], 'new position')} of 5% or more.")
    if prev:
        lead += (f" {'By the same date in' if partial else 'In'} {py} they {had}filed {_n(prev['n'], 'report')} on {_n(prev['cos'], 'company', 'companies')}, "
                 f"with {_n(prev['new'], 'new position')}.")
    p = [f"<p class='lead'>{lead}</p>",
         f"<p class='small muted'>Counted from the filings themselves, by fixed rules. {'Updated every business day until the year closes.' if partial else ''} "
         f"<a href='#method'>How we count</a> · <a href='#cite'>Quote or download the figures</a></p>"]
    k0, f0 = fams[0]
    line = f"<b>{e(META[k0])}</b> filed the most: {_n(f0['n'], 'report')} on {_n(f0['cos'], 'company', 'companies')}"
    if prev and k0 in prev["fam"]:
        line += f", against {prev['fam'][k0]['n']} on {prev['fam'][k0]['cos']} a year earlier"
    p.append(f"<p>{line}.</p>")
    p.append(f"<h2>New positions, by investor</h2>{chart(cur, prev, y, newest if partial else '')}")
    news = defaultdict(list)
    for q in sorted((q for q in cur["pos"] if q["new"]), key=lambda q: q["new"]["submitted"]):
        news[q["k"]].append(q)
    p.append("<div class='tbl'><table class='data'><thead><tr><th>Investor</th><th class='num'>Reports</th><th class='num'>Companies</th><th class='num'>New</th>"
             f"{f'<th class=num>New in {py}</th>' if prev else ''}<th>New positions in {y}, in order of filing</th></tr></thead><tbody>"
             + "".join(f"<tr><td class='lead-cell' data-label='Investor'>{inv(k)}</td><td class='num' data-label='Reports'>{f['n']}</td>"
                       f"<td class='num' data-label='Companies'>{f['cos']}</td><td class='num' data-label='New'>{f['new']}</td>"
                       + (f"<td class='num' data-label='New in {py}'>{prev['fam'].get(k, {}).get('new', 0)}</td>" if prev else "")
                       + "<td class='list' data-label='New positions'>" + (", ".join(f"<a href='{site}/company/{q['code']}.html'>{e(q['last']['issuer'])}</a>" for q in news[k]) or "·") + "</td></tr>"
                       for k, f in fams) + "</tbody></table></div>")
    p.append(layout.subscribe_box(site, "review", title="Follow the new year's filings by email",
                                  text="Every Saturday: the week's largest new stakes, increases and exits, every filer that may make proposals to management, "
                                       "and a link to the full list. Free."))
    built = sorted((q for q in cur["pos"] if (q["change"] or 0) >= 1 and q["last"]["ratio"] >= 5), key=lambda q: -q["change"])[:TOP]
    if built:
        p.append(f"<h2>The largest positions built in {y}</h2><p>The top {len(built)}, ranked by percentage points added between the start of the year and the latest report. New positions are counted from zero.</p>"
                 "<div class='tbl'><table class='data'><thead><tr><th>Company</th><th>Investor</th><th class='num'>Start of year</th><th class='num'>Latest</th>"
                 "<th class='num'>Points added</th><th>Tender offer on record</th><th>Last filing</th><th>Source</th></tr></thead><tbody>"
                 + "".join(f"<tr><td class='lead-cell' data-label='Company'>{co(q['last'])}</td><td data-label='Investor'>{inv(q['k'])}</td>"
                           f"<td class='num' data-label='Start of year'>{pct(q['start']) if q['start'] is not None else 'under 5%'}</td><td class='num' data-label='Latest'>{pct(q['last']['ratio'])}</td>"
                           f"<td class='num' data-label='Points added'>{'%.2f' % q['change'] if q['start'] is not None else 'new'}</td>"
                           f"<td data-label='Tender offer'>{offer(q)}</td><td class='date' data-label='Last filing'>{q['last']['submitted'][:10]}</td>"
                           f"<td class='src' data-label='Source'>{src(q['last'])}</td></tr>" for q in built) + "</tbody></table></div>")
    left = sorted(cur["left"], key=lambda q: -q["peak"])[:TOP]
    if left:
        p.append(f"<h2>Where they left, or fell below 5%</h2><p>{_n(len(cur['left']), 'position')} dropped under the reporting line in {y}. "
                 "A holder below 5% no longer has to report, so a small remaining stake may have been sold since."
                 + (f" The {len(left)} that had been largest:" if len(cur["left"]) > len(left) else "") + "</p>"
                 "<div class='tbl'><table class='data'><thead><tr><th>Company</th><th>Investor</th><th class='num'>Highest in the year</th><th class='num'>Last report</th>"
                 "<th>Tender offer on record</th><th>Last filing</th><th>Source</th></tr></thead><tbody>"
                 + "".join(f"<tr><td class='lead-cell' data-label='Company'>{co(q['last'])}</td><td data-label='Investor'>{inv(q['k'])}</td>"
                           f"<td class='num' data-label='Highest in the year'>{pct(q['peak'])}</td><td class='num' data-label='Last report'>{pct(q['last']['ratio'])}</td>"
                           f"<td data-label='Tender offer'>{offer(q)}</td><td class='date' data-label='Last filing'>{q['last']['submitted'][:10]}</td>"
                           f"<td class='src' data-label='Source'>{src(q['last'])}</td></tr>" for q in left) + "</tbody></table></div>")
    if both:
        p.append(f"<h2>Companies with more than one of them on the register</h2><p>{'As of the latest filings' if partial else f'At the end of {y}'}, "
                 f"{_n(len(both), 'company has', 'companies have')} two or more of these investors reporting 5% or more.</p><ul class='plain'>"
                 + "".join(f"<li>{co(v[0][1])}: " + "; ".join(f"{inv(k)} {pct(i['ratio'])} <span class='muted small'>{i['submitted'][:10]}</span>" for k, i in v) + "</li>" for _, v in both) + "</ul>")
    p.append("<h2 id='method'>How we count</h2><div class='prose'><p>The investors are the "
             f"<a href='{site}/activists/'>{len(META)} groups we track</a>: funds commonly described as activists in the press, with related filers put together. "
             "Inclusion is not a judgement about any of them. A <b>report</b> is a large shareholding report or change report on EDINET; corrections are left out. "
             "A <b>new position</b> is a first report at 5% or more by a group that was not already at 5% in that company. Stakes are as reported and include the joint holders named in each filing. "
             "<b>Tender offer on record</b> shows the latest offer for the company with a filing in the same year, other than a buyback of its own shares. The bidder can be the investor "
             "itself or a company connected to it, and an offer on record does not mean the investor sold into it.</p></div>")
    p.append("<h2 id='cite'>Quote or download the figures</h2><div class='prose'><p>You are welcome to quote these figures, with a link to this page. Please credit "
             "<b>Japan Ownership Ledger, based on EDINET filings</b>"
             + (f", and give the date ({_day(asof)}), as the numbers still move." if partial else ".")
             + f"</p><p><a class='btn' href='{site}/downloads/japan-activist-positions-{y}.csv' download>Download the table (CSV)</a></p></div>")
    return "".join(p)


def write_csv(out: str, y: str, cur: dict, tobs: dict) -> None:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["investor", "code", "company", "stake_start_of_year", "stake_latest", "stake_peak", "new_position_filed", "reports_in_year", "last_filing",
                "tender_offer_bidder", "tender_offer_launched", "source"])
    for q in sorted(cur["pos"], key=lambda q: (META[q["k"]], -q["last"]["ratio"])):
        d = tobs.get(q["code"]) or {}
        w.writerow([META[q["k"]], q["code"], q["last"]["issuer"], "" if q["start"] is None else q["start"], q["last"]["ratio"], q["peak"],
                    q["new"]["submitted"][:10] if q["new"] else "", q["n"], q["last"]["submitted"][:10], edge.bidder_en(d) if d else "", d.get("launched") or "", q["last"]["url"]])
    os.makedirs(f"{out}/downloads", exist_ok=True)
    open(f"{out}/downloads/japan-activist-positions-{y}.csv", "w", encoding="utf-8").write(buf.getvalue())


def title(y: str) -> str:
    return f"Activist investors in Japan in {y}: the year in 5% filings"


def build(site: str, out: str, items: list, tob_items: list, write, newest: str) -> list:
    """年ごとのページを作り、sitemap用のURLを返す。"""
    import guides
    os.makedirs(f"{out}/activists", exist_ok=True)
    ys = years(items)
    urls = []
    for y in ys:
        until = newest[5:] if newest[:4] == y else "12-31"
        cur = facts(items, y, until)
        if not cur["n"]:
            continue
        py = str(int(y) - 1)
        prev = facts(items, py, until) if py in ys else None
        tobs = offers(tob_items, y)
        mod = max(q["last"]["submitted"][:10] for q in cur["pos"])
        desc = (f"{cur['n']:,} activist filings on {cur['cos']} Japanese companies in {y}, with {cur['new']} new positions of 5% or more: "
                "who bought, the largest stakes built, exits and tender offers. From EDINET, in English, with a CSV.")
        body = page_body(site, y, cur, prev, shared(items, f"{y}-{until}"), tobs, newest)
        others = " · ".join(f"<a href='{site}/activists/{o}.html'>{o}</a>" for o in ys if o != y)
        write(f"activists/{y}.html", title(y), desc, body + (f"<p>Other years: {others}</p>" if others else "") + layout.subscribe_box(site, "review-bottom"),
              crumbs=[("activists/", "Activist tracker"), (None, y)], og_type="article",
              jsonld=[guides._article_ld(site, f"activists/{y}.html", title(y), desc, mod)])
        write_csv(out, y, cur, tobs)
        urls.append((f"{site}/activists/{y}.html", mod))
    return urls
