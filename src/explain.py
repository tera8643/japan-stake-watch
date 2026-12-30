"""初めての読者のための「読み解き」と、また来たくなる仕組み。

- meaning(): 1件の報告が何を意味するかを、会社法・金商法の節目（5/10/33.4/50/66.7/90%）から決まった言葉で説明する（AIは使わない）
- ladder_svg(): サイト共通の「所有のはしご」図。どの節目に誰がいるかを1本の目盛りで見せる
- developing(): 何度も買い増している・節目を越えた「続きのある話」を規則で選ぶ（次の節目までの距離つき）
- start_page(): 3分で読み方がわかる入門ページ
- ledger_json(): フォロー機能（ブラウザ内保存のみ）が使う小さな索引
"""
from __future__ import annotations
import datetime as dt, html, json
from collections import defaultdict

import timeline

# 節目。基準は議決権だが、報告書の割合は株券等（潜在株を含む）なので「目安」として説明する
LADDER = [
    (5.0, "5%", "Disclosure",
     "From here on, every move of 1 point or more must be reported.",
     "Below 5% a holder no longer has to report, so any further selling will not appear in the record."),
    (10.0, "10%", "Major shareholder",
     "That makes the holder a “major shareholder” under Japanese securities law, a change the company itself must announce.",
     "The holder is no longer a “major shareholder” under Japanese securities law."),
    (100 / 3, "one third", "Veto",
     "With more than a third of the votes, a holder can block special resolutions such as a merger or a change to the articles.",
     "The holder can no longer block special resolutions, such as a merger, on its own."),
    (50.0, "half", "Control",
     "A majority decides ordinary resolutions, including who sits on the board.",
     "The holder no longer has a majority on its own."),
    (200 / 3, "two thirds", "Special resolutions",
     "Two thirds is enough to pass special resolutions, such as a merger, without anyone else.",
     "The holder can no longer pass special resolutions alone."),
    (90.0, "90%", "Squeeze-out",
     "At 90% a holder can compel the remaining shareholders to sell (a squeeze-out under the Companies Act).",
     "The holder is now below the 90% squeeze-out line."),
]
AIM = {5.0: "the reporting line", 10.0: "major-shareholder status", 100 / 3: "a veto over mergers and changes to the articles",
       50.0: "a majority, and with it the board", 200 / 3: "the power to pass special resolutions alone", 90.0: "the power to buy out the remaining holders"}
MARK_LABEL = {5.0: "5", 10.0: "10", 100 / 3: "⅓", 50.0: "½", 200 / 3: "⅔", 90.0: "90"}
CLIENT_MONEY = ("Pure investment for clients (asset manager)", "Securities business (trading inventory / stock lending)")


def _crossed(prev: float, now: float):
    """prev→now で越えた節目（上向きは一番上、下向きは一番下）。"""
    up = [m for m in LADDER if prev < m[0] <= now]
    down = [m for m in LADDER if now < m[0] <= prev]
    return (up[-1] if up else None), (down[0] if down else None)


def meaning(i) -> str | None:
    """「この報告が意味すること」を1〜2文で。事実と法律上の節目だけを書き、評価や予想はしない。"""
    r = i.get("ratio")
    if r is None or i.get("is_amendment"):
        return None
    prev = i.get("ratio_prev")
    first = i.get("change") is None
    up, down = _crossed(0.0 if first else (prev or 0.0), r)
    out = []
    if up and (up[0] > 5.0 or not first):
        out.append(f"Now above {up[1]}. {up[3]}")
    elif first:
        out.append("A first filing: this holder has just crossed 5%, and from now on must report every move of 1 point or more.")
    elif down:
        out.append(f"Now below {down[1]}. {down[4]}")
    elif i.get("change") is not None and abs(i["change"]) >= 5:
        out.append(f"A large single move: {abs(i['change']):.1f} points in one filing.")
    if i.get("activist_flag") and r >= 50:  # 親会社や買収者。アクティビストの話として説明しない
        out.append("The filer also states it may make proposals to management, as parent companies and tender offer bidders usually do.")
    elif i.get("activist_flag"):
        out.append("The filer reserves the right to make proposals to management, the disclosure most activist campaigns begin with "
                   "(parent companies and bidders tick it too).")
    return " ".join(out) or None


def next_mark(r: float):
    for m in LADDER:
        if r < m[0] - 1e-9:
            return m
    return None


# ---- 所有のはしご（サイト共通の図） ----
def ladder_svg(markers, big: bool = False, caption: str = "", shorts: dict | None = None) -> str:
    """markers: [(ラベル, 割合)] 最大3つ。0〜100%の目盛りに節目と保有者を置く。"""
    W = 760 if big else 640
    L, R = 14, 14
    k = len([m for m in markers[:3] if m[1] is not None])
    base = 22 + 21 * k if k else 18
    H = base + (54 if big else 30)

    def x(v):
        return L + (W - L - R) * v / 100

    g = [f"<line x1='{L}' x2='{W - R}' y1='{base}' y2='{base}' stroke='#151515' stroke-width='1.5'/>"]
    for v, label, short, _, _ in LADDER:
        g.append(f"<line x1='{x(v):.1f}' x2='{x(v):.1f}' y1='{base - 7}' y2='{base + 7}' stroke='#a8261b' stroke-width='1.5'/>")
        if big or v != 10.0 or not any(m[1] and abs(m[1] - 7.5) < 4 for m in markers):
            g.append(f"<text x='{x(v):.1f}' y='{base + 22}' text-anchor='middle' class='lm{' x' if v == 10.0 else ''}'>{MARK_LABEL[v]}{'%' if v in (5.0, 10.0, 90.0) else ''}</text>")
        if big:
            g.append(f"<text x='{x(v):.1f}' y='{base + (50 if v == 10.0 else 37)}' text-anchor='{'start' if v == 10.0 else 'middle'}' class='ls'>{(shorts or {}).get(v, short)}</text>")
    g.append(f"<text x='{L}' y='{base + 22}' class='lm x'>0</text><text x='{W - R}' y='{base + 22}' text-anchor='end' class='lm x'>100%</text>")
    for n, (name, v) in enumerate(markers[:3]):
        if v is None:
            continue
        c = "#151515" if n else "#a8261b"
        ty = base - 17 - n * 21
        anchor = "end" if v > 70 else "start"
        dx = -6 if anchor == "end" else 6
        g.append(f"<path d='M{x(v):.1f},{base - 3} l-5,-8 h10 z' fill='{c}'/>"
                 f"<line x1='{x(v):.1f}' x2='{x(v):.1f}' y1='{base - 11}' y2='{ty + 3}' stroke='{c}' stroke-width='1'/>"
                 f"<text x='{x(v) + dx:.1f}' y='{ty + 4}' text-anchor='{anchor}' class='ln' fill='{c}'>{html.escape(name[:38])} {v:.2f}%</text>")
    cap = f"<figcaption>{caption}</figcaption>" if caption else ""
    return (f"<figure class='ladder{' big' if big else ''}'><svg viewBox='0 0 {W} {H}' role='img' "
            f"aria-label='Ownership ladder: legal thresholds in Japanese company law'>" + "".join(g) + f"</svg>{cap}</figure>")


# ---- 続きのある話 ----
def _series(items):
    by = defaultdict(list)
    for i in sorted(items, key=timeline.seq):
        if i.get("ratio") is None or i.get("is_amendment") or i.get("note") or i.get("_late"):
            continue
        by[(i["filer"], i["code"])].append(timeline.current(i))
    return by


def developing(all_items, newest: str, limit: int = 6, window: int = 150, fresh: int = 45):
    """直近に動きがあり、続きが気になる組み合わせ（提出者×会社）を規則で選ぶ。
    - 買い増し: 期間内に2回以上の増加、合計+2pt以上
    - 節目越え: 直近30日に5%以外の節目を越えた／割り込んだ
    資産運用会社の顧客資産・証券会社の在庫は対象外（初心者にとってノイズ）。"""
    if not newest:
        return []
    d_new = dt.date.fromisoformat(newest)
    start = (d_new - dt.timedelta(days=window)).isoformat()
    recent = (d_new - dt.timedelta(days=fresh)).isoformat()
    out = []
    for (filer, code), s in _series(all_items).items():
        last = s[-1]
        if (last["submitted"][:10] < recent or last["purpose"] in CLIENT_MONEY or filer == "Filer name not provided"
                or len(s) < 2 or last["ratio"] >= 90):  # 1件だけ・90%超（買収の完了間近）は「続き」が無いので除く
            continue
        win = [i for i in s if i["submitted"][:10] >= start]
        ups = [i for i in win if (i["change"] or 0) > 0 or i["change"] is None]
        before = [i for i in s if i["submitted"][:10] < start]
        r0 = before[-1]["ratio"] if before else (win[0]["ratio_prev"] if win[0]["change"] is not None else 0.0)
        r0 = r0 or 0.0
        gain = last["ratio"] - r0
        up, down = _crossed(r0, last["ratio"])
        crossed = up if (up and up[0] > 5.0) else None
        kind = None
        if len(ups) >= 2 and gain >= 2:
            kind = "building"
        elif crossed and last["submitted"][:10] >= (d_new - dt.timedelta(days=30)).isoformat():
            kind = "crossed"
        if not kind:
            continue
        # 多くの読者にとって一番の「続き」は、アクティビストが何度も買い増している話。買収の最終段階（50%超）は数を絞る
        score = min(gain, 15) + 4 * len(ups) + (15 if last.get("activist_flag") else 0) + (5 if crossed else 0)
        nm = next_mark(last["ratio"])
        out.append({"filer": filer, "code": code, "issuer": last["issuer"], "kind": kind, "series": win if len(win) > 1 else s[-6:],
                    "start": r0 if r0 else win[0]["ratio"], "n_filings": len(win),
                    "r0": r0, "last": last, "n_ups": len(ups), "since": win[0]["submitted"][:10], "crossed": crossed,
                    "next": nm, "activist": bool(last.get("activist_flag")), "score": score})
    out.sort(key=lambda d: -d["score"])
    seen, picked, big = set(), [], 0
    for d in out:  # 同じ会社・同じ提出者が並ばないように
        if d["code"] in seen or d["filer"] in seen:
            continue
        if d["last"]["ratio"] >= 50:
            if big >= max(1, limit // 3):
                continue
            big += 1
        seen.update((d["code"], d["filer"]))
        picked.append(d)
        if len(picked) >= limit:
            break
    return picked


def spark(series, r0: float, w: int = 240, h: int = 56) -> str:
    pts = [(i["submitted"][:10], i["ratio"]) for i in series]
    vals = [r0] + [v for _, v in pts]
    lo, hi = max(0.0, min(vals) - 1), max(vals) + 1
    nm = next_mark(vals[-1])
    if nm and nm[0] - vals[-1] < 12:  # 次の節目が近ければ図に入れる
        hi = max(hi, nm[0] + 1)
    d0 = dt.date.fromisoformat(pts[0][0]) - dt.timedelta(days=7)
    d1 = dt.date.fromisoformat(pts[-1][0])
    span = max(1, (d1 - d0).days)

    def x(d):
        return 4 + (w - 8) * (dt.date.fromisoformat(d) - d0).days / span

    def y(v):
        return h - 6 - (h - 12) * (v - lo) / max(0.5, hi - lo)

    path = f"M4,{y(r0):.1f}"
    for d, v in pts:
        path += f" H{x(d):.1f} V{y(v):.1f}"
    marks = ""
    show = [m for m in LADDER if min(vals) < m[0] <= vals[-1]][-1:] + ([nm] if nm else [])
    for v, label, *_ in show:
        if lo < v < hi:
            marks += (f"<line x1='0' x2='{w}' y1='{y(v):.1f}' y2='{y(v):.1f}' stroke='#a8261b' stroke-width='1' stroke-dasharray='2 3'/>"
                      f"<text x='2' y='{y(v) - 3:.1f}' font-size='9.5' fill='#a8261b' font-family='sans-serif'>{label}</text>")
    dots = "".join(f"<circle cx='{x(d):.1f}' cy='{y(v):.1f}' r='2.6' fill='#151515'/>" for d, v in pts)
    return (f"<svg class='spark' viewBox='0 0 {w} {h}' role='img' aria-label='Reported stake over time'>{marks}"
            f"<path d='{path}' fill='none' stroke='#151515' stroke-width='1.8'/>{dots}</svg>")


def headline(d) -> str:
    return html.escape(headline_text(d))


def headline_text(d) -> str:
    f, co = d["filer"], d["issuer"]
    if d["kind"] == "crossed":
        return f"{f} passes {d['crossed'][1]} of {co}"
    if d["n_ups"] >= 3:
        return f"{f} keeps adding to {co}"
    return f"{f} builds its stake in {co}"


def story_card(site: str, d, filer_href) -> str:
    last = d["last"]
    kick = ("Activist disclosure" if d["activist"] else "Threshold crossed" if d["kind"] == "crossed" else "Stake building")
    steps = f"{d['n_ups']} increase{'s' if d['n_ups'] != 1 else ''}" if d["kind"] == "building" else "latest filing"
    facts = (f"<b>{d['start']:.2f}% → {last['ratio']:.2f}%</b> · {d['n_filings']} filing{'s' if d['n_filings'] != 1 else ''} "
             f"from {d['since']} to {last['submitted'][:10]}")
    nm = d["next"]
    nxt = (f"<p class='next'><span>Next mark</span> {nm[1]} ({nm[0]:.1f}%), {nm[0] - last['ratio']:.1f} points away: {AIM[nm[0]]}.</p>" if nm else "")
    fh = filer_href(d["filer"])
    who = f"<a href='{fh}'>{html.escape(d['filer'])}</a>" if fh else html.escape(d["filer"])
    return (f"<article class='story'><p class='kicker'>{kick}</p>"
            f"<h3><a href='{site}/company/{d['code']}.html'>{headline(d)}</a></h3>"
            f"{spark(d['series'], d['r0'] or d['start'])}<p class='facts-line'>{facts}</p>{nxt}"
            f"<p class='story-foot'>{who} · <a href='{site}/company/{d['code']}.html'>{html.escape(d['issuer'])} {d['code']}</a></p>"
            f"<button class='follow' type='button' data-k='c:{d['code']}' data-n='{html.escape(d['issuer'])}'>Follow</button></article>")


def stories_html(site: str, stories, filer_href, more: bool = True) -> str:
    if not stories:
        return ""
    return ("<section class='stories'><h2><span class='live'></span>Developing</h2>"
            "<p class='legend'>Positions that are still moving: repeated increases, or a legal threshold crossed in the last 30 days. "
            "Chosen by fixed rules from the filings, not by opinion. Asset managers' client holdings are left out.</p>"
            "<div class='story-grid'>" + "".join(story_card(site, d, filer_href) for d in stories) + "</div>"
            + (f"<p><a href='{site}/developing.html'>All developing positions →</a></p>" if more else "") + "</section>")


# ---- 入門ページ ----
def start_page(site: str, example, n_filings: int, n_cos: int, since: str, subscribe: str) -> str:
    ex = ""
    if example:
        i = example
        chg = "new" if i["change"] is None else f"{i['change']:+.2f}pt"
        ex = ("<h2 id='row'>One line, read slowly</h2>"
              "<p>Here is a real line from this week's record. Every line in the ledger has the same five parts.</p>"
              "<div class='anatomy'>"
              f"<div><span class='n'>1</span><b>Company</b><p><a href='{site}/company/{i['code']}.html'>{html.escape(i['issuer'])}</a> "
              f"<span class='muted'>{i['code']}</span></p><small>The listed company whose shares are held. The four characters are its Tokyo Stock Exchange code.</small></div>"
              f"<div><span class='n'>2</span><b>Filer</b><p>{html.escape(i['filer'])}</p><small>Who holds the shares. When several entities hold together (a fund and its manager, a family), the filing combines them.</small></div>"
              f"<div><span class='n'>3</span><b>Stake</b><p>{i['ratio']:.2f}%</p><small>The share of the company the filer now reports holding.</small></div>"
              f"<div><span class='n'>4</span><b>Change</b><p>{chg}</p><small>Percentage points since the filer's previous report. “New” means this is the first report: they have just crossed 5%.</small></div>"
              f"<div><span class='n'>5</span><b>Purpose</b><p>{html.escape(i['purpose'])}{' †' if i.get('activist_flag') else ''}</p><small>What the filer says the shares are for, in its own words, sorted into a short category. "
              "† marks filers that reserve the right to make proposals to management.</small></div></div>"
              + (f"<p class='meaning'><span>What it means</span> {html.escape(meaning(i) or '')}</p>" if meaning(i) else ""))
    rungs = "".join(f"<li><b>{label if label[0].isdigit() else label.capitalize()}</b>"
                    + ("" if label[0].isdigit() else f" <span class='muted'>({v:.1f}%)</span>") + f" · {short}. "
                    f"<span>{html.escape(up)}</span></li>" for v, label, short, up, _ in LADDER)
    return (
        "<p class='lead'>In Japan, anyone who comes to hold more than 5% of a listed company has to say so in public, within five business days, "
        "and say so again every time the stake moves by a point. Those declarations are the closest thing there is to a live record of who owns corporate Japan. "
        "This page explains how to read them in about three minutes.</p>"
        f"<p class='trust'>{n_filings:,} filings on record · {n_cos:,} companies · since {since} · source: Financial Services Agency of Japan (EDINET)</p>"
        "<h2>The one rule</h2><div class='pillars'>"
        "<div><h3>Cross 5%, declare it</h3><p>A large shareholding report, filed within five business days of crossing 5%. It names the holder, the stake and the purpose.</p></div>"
        "<div><h3>Move a point, declare again</h3><p>A change report every time the stake rises or falls by one percentage point or more. This is how a position becomes a story.</p></div>"
        "<div><h3>Fall below 5%, go quiet</h3><p>One last report on the way out. After that, nothing more has to be filed, so an exit is often the last word you will see.</p></div></div>"
        + ex +
        "<h2 id='ladder'>The ownership ladder</h2>"
        "<p>A stake matters most at a handful of levels set by Japanese law. We mark them on every company page, and when a filer crosses one, the ledger says so.</p>"
        + ladder_svg([], big=True) +
        f"<ol class='rungs'>{rungs}</ol>"
        "<p class='small muted'>The legal thresholds are measured on voting rights, and special resolutions are counted on the votes present at the meeting. "
        "Filings report shares and potential shares held, so read the ladder as a guide to what a stake can do, not a legal opinion.</p>"
        "<h2>Three things worth watching</h2><ol class='brief'>"
        f"<li><span><b>A † beside a new 5% stake.</b> The holder has kept open the option to press management. Most activist campaigns in Japan first appear this way. "
        f"See the <a href='{site}/activists/'>activist tracker</a>.</span></li>"
        f"<li><span><b>The same name, again and again.</b> One increase is a trade; four in three months is a position being built. "
        f"These are collected under <a href='{site}/developing.html'>Developing</a>.</span></li>"
        f"<li><span><b>A stake nearing a rung.</b> One third, half, two thirds and 90% each change what a holder can do. "
        f"Tender offers usually aim for one of them; see <a href='{site}/tender-offers.html'>tender offers</a>.</span></li></ol>"
        "<h2>Make the ledger yours</h2>"
        "<p>Press <b>Follow</b> on any company or investor page. The next time you open this site, the companies you follow are at the top of the front page, "
        "with anything filed since your last visit marked. Nothing to sign up for: the list is kept in this browser only.</p>"
        f"<h2>Still unsure?</h2><p>Ask. Readers' questions are answered in the Saturday edition and on the <a href='{site}/questions.html'>reader questions</a> page.</p>"
        "<h2>What this is not</h2><p>The ledger reports what holders have declared. It does not recommend, rate or predict anything, "
        "and every line links to the original filing so you can check it yourself.</p>"
        + subscribe)


# ---- フォロー用の小さな索引（ブラウザで読む） ----
def ledger_json(by_co, by_filer, newest: str) -> str:
    def brief(i):
        return [i["submitted"][:10], i["ratio"], None if i["change"] is None else round(i["change"], 2)]

    cos = {c: [v[0]["issuer"]] + brief(v[0]) + [v[0]["filer"]] for c, v in by_co.items()}
    fls = {sl: [v[0]["filer"]] + brief(v[0]) + [v[0]["issuer"], v[0]["code"]] for sl, v in by_filer.items()}
    days = defaultdict(int)
    lo = (dt.date.fromisoformat(newest) - dt.timedelta(days=120)).isoformat() if newest else ""
    for v in by_co.values():
        for i in v:
            if i["submitted"][:10] > lo:
                days[i["submitted"][:10]] += 1
    return json.dumps({"newest": newest, "c": cos, "f": fls, "d": dict(sorted(days.items()))}, ensure_ascii=False, separators=(",", ":"))
