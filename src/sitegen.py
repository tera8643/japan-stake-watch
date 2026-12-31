"""data/filings/*.json から検索流入用の英語サイト（静的HTML）を生成する。
会社ごとのページ（"Who owns 5%+ of <company>"）を自動で増やし、放置でも検索から読者が来る構造にする。
デザインは layout.py に共通化（ヘッダー・表・スマホ表示・フッターの免責）。"""
from __future__ import annotations
import datetime as dt, glob, html, json, os, re, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout
import names as names_mod
import checkpage  # 需要テスト: 英語チェックレポート
import propage  # 需要テスト: 有料版Proの事前登録
import guides  # 検索流入用の解説・ランキング・CSV
import edge  # 公開買付・アクティビスト追跡・サイト内検索
import review  # アクティビストの1年のまとめ
import timeline
import tob as tob_mod
import accuracy  # 原本との照合結果のページ
import questions as qa_mod  # 読者の質問コーナー
import ja as ja_mod  # 日本語版（主要ページ）
import filers as filers_mod  # 提出者の名寄せ
import front  # トップページの最初の画面と週報の見本
import explain  # 初心者向けの読み解き・続きのある話・フォロー
from stakewatch import nfkc, check_item, fill_previous, highlights, consistency_notes, purpose_en, may_propose

SITE = os.environ.get("SITE_URL") or "https://tera8643.github.io/japan-stake-watch"
REPO_URL = "https://github.com/tera8643/japan-stake-watch"  # 公開ソース（解説ページ・構造化データから参照）
SIGNUP = os.environ.get("SIGNUP_URL") or "https://buttondown.com/JapanOwnershipLedger"
CSS = layout.CSS
ACTIVIST_LONG = "Purpose includes making important proposals to management (activist intent)"
PURPOSE_FIX = {"Discretionary investment for clients": "Pure investment for clients (asset manager)"}


def _purpose(i) -> str:
    return "Proposals to management" if i["purpose"] == ACTIVIST_LONG else PURPOSE_FIX.get(i["purpose"], i["purpose"])


def _stake(i) -> str:
    return "n/a" if i["ratio"] is None else "%.2f%%" % i["ratio"]


def _chg(i) -> str:
    c = i["change"]
    if c is None:
        return "<span class='flat'>first report</span>" if i.get("is_amendment") else "<span class='badge b-new'>New 5%+</span>"
    if abs(c) < 0.005:
        s = "<span class='flat'>0.00pt</span>"
    else:
        s = f"<span class='{'up' if c > 0 else 'down'}'>{'▲' if c > 0 else '▼'} {abs(c):.2f}pt</span>"
    if i["ratio"] == 0:
        s += " <span class='badge b-exit'>Exited</span>"
    elif i["ratio"] is not None and i["ratio"] < 5 and (i["ratio_prev"] or 0) >= 5:
        s += " <span class='badge b-exit'>Below 5%</span>"
    return s


def _name(n: str, ja: str | None = None) -> str:
    s = html.escape(n)
    if ja and ja != n:
        s += f"<span class='ja' lang='ja'>{html.escape(ja)}</span>"
    return s


def md_inline(t: str) -> str:
    """ハイライト文（Markdownの **太字** と [リンク](URL) だけ）をHTMLにする。"""
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", lambda m: f"<a href='{html.escape(m.group(2))}'>{m.group(1)}</a>", t)


def filer_link(i) -> str:
    sl = slug(i["filer"])
    return f"<a href='{SITE}/filer/{sl}.html'>{html.escape(i['filer'])}</a>" if sl else html.escape(i["filer"])


def rows(items, with_company=False, with_filer=True):
    out = []
    for i in items:
        flag = " <span class='badge b-flag' title='Filer states it may make important proposals to management'>† Proposals</span>" if i["activist_flag"] else ""
        amd = " <span class='badge b-amd'>Amended</span>" if i.get("is_amendment") else ""
        then = f"<span class='ja'>then {html.escape(i['filer_then'])}</span>" if i.get("filer_then") else ""  # 社名変更前の報告
        note = (f" <span class='badge b-note' title='{html.escape(i['note'])}'>Check filing</span>") if i.get("note") else ""
        co = (f"<td class='lead-cell' data-label='Company'><a href='{SITE}/company/{i['code']}.html'>{_name(i['issuer'])}</a> "
              f"<span class='muted'>{html.escape(i['code'])}</span></td>") if with_company else ""
        fl = f"<td{'' if with_company else ' class=lead-cell'} data-label='Filer'>{filer_link(i)}{amd}{then}</td>" if with_filer else ""
        about = f"<span class='ja'>{timeline.note(i)}</span>" if timeline.note(i) else ""  # 訂正・遅れて出た報告は、いつの話かを添える
        out.append(f"<tr data-d='{html.escape(i['submitted'][:10])}'><td class='date' data-label='Filed'><span>{html.escape(i['submitted'][:10])}{about}</span></td>{co}{fl}"
                   f"<td class='num' data-label='Stake'>{_stake(i)}</td><td class='num' data-label='Change'>{_chg(i)}{note}</td>"
                   f"<td data-label='Purpose'>{html.escape(_purpose(i))}{flag}</td>"
                   f"<td class='src' data-label='Source'><a href='{html.escape(i['url'])}' rel='nofollow noopener'>EDINET ↗</a></td></tr>")
    head = ("<th>Filed</th>" + ("<th>Company</th>" if with_company else "") + ("<th>Filer</th>" if with_filer else "")
            + "<th class='num'>Stake</th><th class='num'>Change</th><th>Purpose</th><th>Source</th>")
    return (HOWTO + f"<div class='tbl'><table class='data'><thead><tr>{head}</tr></thead><tbody>{''.join(out)}</tbody></table></div>")


HOWTO = ("<details class='howto'><summary>How to read this table</summary>"
         "<p><b>Stake</b> is the share of the company the filer reports holding (joint holders combined). "
         "<b>Change</b> is the move in percentage points since the filer's previous report; <b>New 5%+</b> means this is the first report, because the filer has just crossed 5%. "
         "<b>Purpose</b> is what the filer says the shares are for. <span class='dag'>†</span> marks filers that reserve the right to make important proposals to management, "
         "which is how most activist campaigns first appear. <b>Check filing</b> means the previous stake stated in the filing does not match the last report we recorded (hover for details). "
         "<b>EDINET ↗</b> opens the original filing at the Financial Services Agency.</p>"
         f"<p>New to this? <a href='{SITE}/start/'>Read the ledger in three minutes</a>.</p></details>")


def brief_ol(items, title: str, limit: int = 6, skip=()) -> str:
    """注目点の一覧に「何を意味するか」の一文を添える（初めての読者向け）。skip: 同じページの上で見せた報告の書類番号。"""
    picked: list = []
    hl = highlights(items, site=SITE, limit=limit, picked=picked)
    left = [(h, i) for h, i in zip(hl, picked) if i["doc_id"] not in skip]
    if not left:
        return ""
    li = "".join(f"<li><span>{md_inline(h)}" + (f"<span class='why'>{html.escape(m)}</span>" if (m := explain.meaning(i)) else "") + "</span></li>"
                 for h, i in left)
    return f"<h2>{html.escape(title)}</h2><ol class='brief'>{li}</ol>"


def filer_href(name: str) -> str | None:
    sl = slug(name)
    return f"{SITE}/filer/{sl}.html" if sl else None


def slug(name: str) -> str | None:
    """英語（ASCII）名の提出者だけページを作る。日本語名は検索需要が低いので対象外。"""
    if name in filers_mod.SLUGS:
        return filers_mod.SLUGS[name]
    if not name or not name.isascii() or not re.search(r"[A-Za-z]", name):
        return None
    out = "".join(c.lower() if c.isalnum() else "-" for c in name)
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")[:80] or None


def pct(x):
    return "n/a" if x is None else "%.2f%%" % x


def stats(items) -> str:
    n_new, n_up, n_down, _ = timeline.moves(items)
    n_flag = sum(1 for i in items if i["activist_flag"])
    cells = [(len(items), "filings"), (n_new, "new 5%+ positions"), (n_up, "increases"), (n_down, "decreases"), (n_flag, "may make proposals †")]
    return "<div class='stats'>" + "".join(f"<div class='stat'><b>{v:,}</b><span>{l}</span></div>" for v, l in cells) + "</div>"


def latest_by_filer(items):
    holders = {}
    for i in sorted(items, key=timeline.seq):  # 提出順ではなく、いつの時点の保有かで並べる（古い報告の訂正を最新としない）
        holders[i["filer"]] = i
    return holders


def faq_block(qas) -> tuple[str, dict]:
    """よくある質問（表示用HTMLと、検索エンジン向けのFAQPage構造化データ）。"""
    body = "<h2>Questions about this page</h2>" + "".join(
        f"<details class='faq'><summary>{html.escape(q)}</summary><p>{a}</p></details>" for q, a in qas)
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in qas]}
    return body, ld


def proposals_board(flagged) -> str:
    """提案の可能性を示した提出者ごとの一覧（対象会社と最新の保有比率）。"""
    by = defaultdict(dict)
    for i in sorted(flagged, key=timeline.seq):
        by[i["filer"]][i["code"]] = i
    if not by:
        return ""
    r = "".join(
        f"<tr><td class='lead-cell' data-label='Filer'>{filer_link({'filer': f})}</td><td class='num' data-label='Companies'>{len(cos)}</td>"
        f"<td data-label='Latest stakes'>" + ", ".join(f"<a href='{SITE}/company/{i['code']}.html'>{html.escape(i['issuer'])}</a> {_stake(i)}"
                                                      for i in sorted(cos.values(), key=lambda i: i["submitted"], reverse=True)[:6]) + "</td>"
        f"<td class='date' data-label='Latest'>{max(i['submitted'][:10] for i in cos.values())}</td></tr>"
        for f, cos in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])))
    return ("<h2>By filer</h2><div class='tbl'><table class='data'><thead><tr><th>Filer</th><th class='num'>Companies</th>"
            f"<th>Latest reported stakes</th><th>Latest</th></tr></thead><tbody>{r}</tbody></table></div>")


def week_of(day: str) -> str:
    """提出日を含む週（日曜〜土曜）の土曜日。週報の「week ending」と同じ区切り。"""
    d = dt.date.fromisoformat(day)
    return (d + dt.timedelta(days=(5 - d.weekday()) % 7)).isoformat()


CHART_COLORS = ["#151515", "#a8261b", "#1f5f3f", "#8a6d3b", "#6f6a60"]


def ownership_chart(items, newest: str) -> str:
    """保有比率の推移（提出者ごとの階段グラフ、インラインSVG）。報告が1件しかなければ出さない。"""
    series = defaultdict(list)
    for i in sorted(items, key=timeline.seq):
        if i["ratio"] is not None and not i.get("is_amendment"):  # 訂正報告は点を増やさず、元の報告の割合を直す
            series[i["filer"]].append((timeline.seq(i)[0], timeline.current(i)["ratio"]))
    if sum(len(v) for v in series.values()) < 2:
        return ""
    top = sorted(series, key=lambda f: -max(r for _, r in series[f]))[:5]
    dates = [d for f in top for d, _ in series[f]]
    d0, d1 = dt.date.fromisoformat(min(dates)), dt.date.fromisoformat(max(max(dates), newest))
    if (d1 - d0).days < 30:
        d0 = d1 - dt.timedelta(days=30)
    ymax = max(r for f in top for _, r in series[f])
    ymax = max(10, (int(ymax * 1.1) // 5 + 1) * 5)
    W, H, L, R, T, B = 760, 260, 44, 16, 14, 30

    def x(d):
        return L + (W - L - R) * (dt.date.fromisoformat(d) - d0).days / max(1, (d1 - d0).days)

    def y(v):
        return T + (H - T - B) * (1 - v / ymax)

    g = []
    step = 5 if ymax <= 30 else 10 if ymax <= 60 else 20
    for v in range(0, ymax + 1, step):
        g.append(f"<line x1='{L}' x2='{W - R}' y1='{y(v):.1f}' y2='{y(v):.1f}' stroke='#d8d1c2' stroke-width='1'/>"
                 f"<text x='{L - 8}' y='{y(v) + 4:.1f}' text-anchor='end'>{v}%</text>")
    g.append(f"<line x1='{L}' x2='{W - R}' y1='{y(5):.1f}' y2='{y(5):.1f}' stroke='#a8261b' stroke-width='1' stroke-dasharray='3 3'/>"
             f"<text x='{W - R}' y='{y(5) - 5:.1f}' text-anchor='end' fill='#a8261b'>5% threshold</text>")
    g.append(f"<text x='{L}' y='{H - 8}'>{d0.isoformat()}</text><text x='{W - R}' y='{H - 8}' text-anchor='end'>{d1.isoformat()}</text>")
    legend = []
    for n, f in enumerate(top):
        c = CHART_COLORS[n % len(CHART_COLORS)]
        pts = series[f]
        path = f"M{x(pts[0][0]):.1f},{y(pts[0][1]):.1f}"
        for (da, _), (db, rb) in zip(pts, pts[1:]):
            path += f" H{x(db):.1f} V{y(rb):.1f}"
        path += f" H{x(d1.isoformat()):.1f}"
        dots = "".join(f"<circle cx='{x(d):.1f}' cy='{y(r):.1f}' r='3' fill='{c}'><title>{html.escape(f)}: {r:.2f}% ({d})</title></circle>" for d, r in pts)
        g.append(f"<path d='{path}' fill='none' stroke='{c}' stroke-width='2'/>{dots}")
        legend.append(f"<li><span style='background:{c}'></span>{html.escape(f)} <b>{pts[-1][1]:.2f}%</b></li>")
    return ("<figure class='chart'><svg viewBox='0 0 {W} {H}' role='img' aria-label='Reported stakes over time'>".format(W=W, H=H)
            + "".join(g) + "</svg><ul class='key'>" + "".join(legend) + "</ul>"
            "<figcaption>Reported stake by filer over time, from the filings tracked here. Each step is a filing; the line holds the last reported value.</figcaption></figure>")


def company_page(name, code, ja, items, by_filer_codes, co_names, newest=""):
    """事実だけを並べた英語の解説（推奨・評価はしない）。"""
    holders = latest_by_filer(items)
    current = sorted((h for h in holders.values() if h["ratio"] is not None and h["ratio"] >= 5), key=lambda h: h["ratio"], reverse=True)
    exited = sorted((h for h in holders.values() if h["ratio"] is not None and h["ratio"] < 5), key=lambda h: h["submitted"], reverse=True)
    last = items[0]
    first_seen = min(i["submitted"][:10] for i in items)
    flagged = sorted({i["filer"] for i in items if i["activist_flag"]})
    parts = [f"<p class='lead'>Large shareholding reports (the 5% rule filings) for <b>{html.escape(name)}</b> "
             f"(TSE {code}) filed on EDINET and tracked by Japan Ownership Ledger since {first_seen}: "
             f"{len(items)} filing{'s' if len(items) != 1 else ''} from {len(holders)} filer{'s' if len(holders) != 1 else ''}.</p>"]
    facts = [("Securities code", f"TSE {code}"), ("Japanese name", ja or name), ("Filings tracked", str(len(items))),
             ("Latest filing", last["submitted"][:10]), ("Holders above 5% (latest reports)", str(len(current)))]
    parts.append("<dl class='facts'>" + "".join(f"<div><dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd></div>" for k, v in facts) + "</dl>")
    if last["ratio"] is not None:
        move = ("a new 5%+ position" if last["change"] is None else
                "an increase of %.2f points" % last["change"] if last["change"] > 0 else
                "a decrease of %.2f points" % -last["change"] if last["change"] < 0 else "no change in the stake")
        if timeline.note(last):  # 訂正や遅れて出た報告を、今の動きのように書かない
            move = timeline.note(last)
        parts.append(f"<p>The most recent filing was submitted on {html.escape(last['submitted'][:10])} by "
                     f"{filer_link(last)}, reporting a stake of {pct(last['ratio'])} ({move}). "
                     f"Stated purpose: {html.escape(_purpose(last).lower())}.</p>")
        m = None if timeline.note(last) else explain.meaning(last)
        if m:
            parts.append(f"<p class='meaning'><span>What it means</span> {html.escape(m)}</p>")
    if current:
        parts.append("<h2>On the ownership ladder</h2>" + explain.ladder_svg(
            [(h["filer"], h["ratio"]) for h in current[:3]],
            caption="The largest holders in their latest reports, set against the thresholds in Japanese company law. "
                    f"<a href='{SITE}/start/#ladder'>What the marks mean</a>."))
    chart = ownership_chart(items, newest or last["submitted"][:10])
    if chart:
        parts.append("<h2>Ownership over time</h2>" + chart)
    if current:
        r = "".join(f"<tr><td class='lead-cell' data-label='Filer'>{filer_link(h)}</td><td class='num' data-label='Stake'>{pct(h['ratio'])}</td>"
                    f"<td class='num' data-label='Change'>{_chg(h)}</td><td data-label='Purpose'>{html.escape(_purpose(h))}</td>"
                    f"<td class='date' data-label='As of'>{html.escape(timeline.as_of(h))}</td></tr>" for h in current[:10])
        parts.append("<h2>5%+ holders in the latest reports</h2><div class='tbl'><table class='data'><thead><tr><th>Filer</th>"
                     f"<th class='num'>Stake</th><th class='num'>Last change</th><th>Purpose</th><th>As of</th></tr></thead><tbody>{r}</tbody></table></div>"
                     "<p class='legend'>Each filer's most recent report tracked here. Stakes are as reported by the filer and are not adjusted for later share count changes.</p>")
    if exited:
        parts.append("<p class='muted'>Fell below 5% or sold out: " + ", ".join(
            f"{filer_link(h)} ({pct(h['ratio'])}, {timeline.as_of(h)})" for h in exited[:8]) + ".</p>")
    if flagged:
        parts.append("<p class='box note'><span class='dag'>†</span> " + ", ".join(html.escape(f) for f in flagged[:5]) +
                     f" stated that {'it' if len(flagged) == 1 else 'they'} may make proposals to management (重要提案行為). "
                     "This is a disclosure category that also covers parent companies and tender offer bidders, not a judgement about the filer.</p>")
    # 同じ提出者が報告している他の会社（回遊用）
    related = []
    for f in holders:
        for c in sorted(by_filer_codes.get(f, ())):
            if c != code and c not in related:
                related.append(c)
    top = current[:3]
    a1 = ("Based on the large shareholding reports tracked here, the largest reported holders are " +
          "; ".join(f"{html.escape(h['filer'])} ({pct(h['ratio'])}, as of {timeline.as_of(h)})" for h in top) +
          ". Shareholders below 5% do not have to file these reports, so this is not a complete shareholder register.") if top else (
          "No filer currently reports a stake of 5% or more in the filings tracked here.")
    qas = [(f"Who are the major shareholders of {name}?", a1),
           (f"Has any investor said it may make proposals to {name}'s management?",
            (", ".join(html.escape(f) for f in flagged[:5]) + " stated that they may make important proposals to management.") if flagged
            else "None of the filings tracked here state that the filer may make important proposals to management."),
           ("Where do these figures come from?",
            "From large shareholding reports filed with Japan's Financial Services Agency on EDINET. Every row below links to the original filing. "
            "Figures are as reported by the filer.")]
    faq, ld = faq_block(qas)
    rel = ""
    if related:
        rel = ("<h2>Other companies these filers report on</h2><ul class='cols'>" + "".join(
            f"<li><a href='{SITE}/company/{c}.html'>{html.escape(co_names.get(c, c))}</a> <span class='muted'>{c}</span></li>" for c in related[:12]) + "</ul>")
    return "".join(parts), faq, ld, rel


def _localise(i, nm: names_mod.Names):
    """古いデータの修復と名前の整形: 証券コードの取り違え（2026-12-19以前）を日本語名で直し、英語社名を当てる。"""
    i = dict(i)
    ja = nfkc(i.get("issuer_ja") or i["issuer"])
    i["code"] = nm.fix_code(i.get("code", ""), ja)
    en = nm.issuer_en(i["code"], ja)[0]
    i["issuer"] = nfkc(en) if en else ja
    i["issuer_ja"] = ja if ja != i["issuer"] else None
    f = nfkc(i["filer"])
    listed = nm.en_by_edinet.get(i.get("filer_edinet") or "")
    if (listed and names_mod.is_english(f) and names_mod.ja_key(nm.ja_by_edinet.get(i["filer_edinet"], "")) == names_mod.ja_key(i.get("filer_ja") or "")
            and not names_mod.same_name(f, listed)):
        f = nfkc(listed)  # 代表者の個人名などが英語名の欄に書かれていた報告（stakewatch.filer_name と同じ規則を過去分にも当てる）
    if f in names_mod_EMPTY:
        f = nfkc(i.get("filer_ja") or "") or "Filer name not provided"
    f = filers_mod.tidy(person_case(f), is_person({**i, "filer": f}))
    i["filer"] = edge.FILER_EN.get(names_mod.ja_key(i.get("filer_ja") or "")) or edge.FILER_EN.get(names_mod.ja_key(f), f)
    i["purpose"] = PURPOSE_FIX.get(i["purpose"], i["purpose"])
    pj = i.get("purpose_ja") or ""
    if i.get("activist_flag") and re.search(r"重要な?提案行為", pj) and not may_propose(pj):
        # 2026-12-23 以前の抽出は「重要提案行為等を行う予定はない」という否定の文も†にしていた。保存済みの原文から判定し直す
        i["activist_flag"], i["purpose"] = False, purpose_en(pj)
    if i["purpose"] != ACTIVIST_LONG and not i["purpose"].startswith("May make"):
        # 分類ルールの改善を過去データにも反映（保存されている日本語の保有目的から分類し直す）
        p = purpose_en(i.get("purpose_ja") or "")
        if p not in ("Other (see original filing)", "Not stated") or i["purpose"].startswith("Other"):
            i["purpose"] = p
    return i


CORP = re.compile(r"\b(CO|LTD|INC|LLC|LLP|PLC|GK|KK|K\.K|CORP|CORPORATION|COMPANY|LIMITED|FUND|LP|L\.P|CAPITAL|HOLDINGS?|PARTNERS|MANAGEMENT|TRUST|BANK|"
                  r"SECURITIES|INVESTMENTS?|ASSET|GROUP|PTE|SA|AG|AB|GMBH|NV|BV|ASSOCIATION|ADVISORS|FOUNDATION|INTERNATIONAL|JAPAN)\b", re.I)


def person_case(name: str) -> str:
    """「YOSHIKAWA MOTOHIRO」のような全大文字の個人名を「Yoshikawa Motohiro」に揃える（会社名は変えない）。"""
    w = name.split()
    if name.isupper() and 2 <= len(w) <= 3 and all(x.isalpha() for x in w) and not CORP.search(name):
        return " ".join(x.capitalize() for x in w)
    return name


names_mod_EMPTY = {"", "-", "－", "―", "—"}

# 日本語名に法人・団体を示す語が無く、英語名にも無い短い名前＝個人（創業者・役員・個人投資家）とみなす
_JA_ORG = re.compile(r"(株式会社|有限会社|合同会社|合資会社|合名会社|組合|銀行|信託|保険|証券|ファンド|投資|財団|社団|法人|機構|基金|ホールディングス|"
                     r"キャピタル|マネジメント|パートナーズ|アセット|インベスト|リミテッド|カンパニー|コーポレーション|エルエルシー|エルピー|持株会|"
                     r"商事|商会|工業|産業|興産|物産|製作所|[会社店堂園舎庫所部局省市町村県府都道院寺学校]$|[A-Za-zＡ-Ｚａ-ｚ]{2,})")


def is_person(i: dict) -> bool:
    ja = re.sub(r"\s", "", i.get("filer_ja") or "")
    return bool(ja) and len(ja) <= 12 and not _JA_ORG.search(ja) and not CORP.search(i.get("filer") or "")


def build(data_dir="data/filings", out="docs", codelist="codelist/EdinetcodeDlInfo.csv") -> int:
    nm = names_mod.Names(codelist, cache=os.path.join(os.path.dirname(data_dir.rstrip("/")) or ".", "names_en.json"),
                         extra_caches=(os.path.join(os.path.dirname(data_dir.rstrip("/")) or ".", "names_en_bf.json"),),
                         override=os.path.join(os.path.dirname(data_dir.rstrip("/")) or ".", "names_override.csv"))
    by_co, seen, weeks, months = defaultdict(list), set(), {}, {}
    all_raw = []
    loaded = [(f, json.load(open(f))) for f in sorted(glob.glob(f"{data_dir}/*.json"), reverse=True)]  # 新しいデータ（英語名など修正後）を優先
    nm.learn(i for _, its in loaded for i in its)
    pool = []
    for _, its in loaded:
        for i in its:
            if i["doc_id"] in seen or not i.get("code"):
                continue
            seen.add(i["doc_id"])
            pool.append(i)
    fill_previous(pool, [])  # 「直前の割合」が空の変更報告書は、記録済みの前回の報告で補う
    code_moves = defaultdict(lambda: defaultdict(int))  # 古いデータの証券コード → 直したコード（古いURLから転送するため）
    for i in pool:
        if check_item(i):  # 配信と同じ基準: 検証を通らない報告は載せない
            continue
        raw_code = i.get("code", "")
        i = _localise(i, nm)
        if raw_code and raw_code != i["code"]:
            code_moves[raw_code][i["code"]] += 1
        all_raw.append(i)
        by_co[i["code"]].append(i)
        weeks.setdefault(week_of(i["submitted"][:10]), []).append(i)
        months.setdefault(i["submitted"][:7], []).append(i)
    moved = filers_mod.unify(all_raw, slug)  # 同じ提出者の表記ゆれをまとめ、同姓同名の別人を分ける
    consistency_notes(all_raw)  # 怪しい値（前回の割合の食い違い）に注意表示
    for d in ("company", "filer", "week"):
        os.makedirs(f"{out}/{d}", exist_ok=True)
    urls = []  # (url, lastmod)
    all_items = [i for v in by_co.values() for i in v]
    newest = max((i["submitted"][:10] for i in all_items), default="")
    if weeks:
        _today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date().isoformat()  # 日本時間。土曜を過ぎた週＝配信済みの号
        _done = [w for w in weeks if w <= _today]
        layout.SAMPLE_URL = f"{SITE}/week/{max(_done or weeks)}.html"

    def write(path, title, desc, body, **kw):
        fn = (path + "index.html") if path.endswith("/") else (path or "index.html")  # 'guide/' → guide/index.html（URLは末尾スラッシュ）
        open(f"{out}/{fn}", "w").write(layout.page(SITE, path, title, desc, body, updated=newest, **kw))

    root = os.path.dirname(data_dir.rstrip("/")) or "."
    tob_items = tob_mod.refresh(tob_mod.load(os.path.join(root, "tob")), nm)
    tob_urls, tob_sections = edge.tender_offers(SITE, out, tob_items, write, nm, set(by_co), newest)
    tob_info = edge.tob_recent(SITE, tob_items, nm, set(by_co))
    urls += tob_urls

    by_filer_codes = defaultdict(set)
    for i in all_items:
        by_filer_codes[i["filer"]].add(i["code"])
    co_names = {c: v[0]["issuer"] for c, v in by_co.items()}

    for code, items in by_co.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        name = items[0]["issuer"]
        ja = items[0].get("issuer_ja")
        title = f"{name} ({code}): major shareholders and 5% filings"
        sub = f"<p class='muted' lang='ja'>{html.escape(ja)} · TSE {code}</p>" if ja else ""
        summary, faq, ld, rel = company_page(name, code, ja, items, by_filer_codes, co_names, newest)
        fb = f"<button class='follow' type='button' data-k='c:{code}' data-n='{html.escape(name)}'>Follow</button>"
        body = (f"<div class='titlebar'><h1>{html.escape(title)}</h1>{fb}</div>" + sub + summary + checkpage.offer_box(SITE, name, code) + layout.subscribe_box(SITE, "company", title="Japan's 5% filings, by email on Saturdays",
                                                       text="The week's largest new stakes, increases and exits across Japan, every filer that may make proposals to management, "
                                                            "and a link to the full list, where any new filing on this company appears. Free.")
                + tob_sections.get(code, "") + "<h2>All filings</h2>" + rows(items) + rel + faq + qa_mod.ask_box(SITE, f"company/{code}", name))
        top = sorted((h for h in latest_by_filer(items).values() if h["ratio"] is not None), key=lambda h: -h["ratio"])[:2]
        desc = (f"Major shareholders of {name} ({code}) from Japan's 5% rule filings, in English"
                + (": " + ", ".join(f"{h['filer']} {pct(h['ratio'])}" for h in top) if top else "") + ". Updated every business day.")
        write(f"company/{code}.html", title, desc[:300], body, jsonld=[ld], h1="", key=f"c:{code}",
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
        latest, first = {}, {}
        for i in sorted(items, key=timeline.seq):
            latest[i["code"]] = i
            first.setdefault(i["code"], i)
        hold = sorted(latest.values(), key=lambda i: -(i["ratio"] or 0))
        n_new, n_up, n_down, _ = timeline.moves(items)
        purposes = sorted({_purpose(i) for i in items})
        intro = (f"<p class='lead'>Japanese listed companies in which <b>{html.escape(name)}</b> reported a stake in large shareholding reports "
                 f"filed on EDINET: {len(items)} filing{'s' if len(items) != 1 else ''} across {len(latest)} compan{'ies' if len(latest) != 1 else 'y'} "
                 f"since {min(i['submitted'][:10] for i in items)} ({n_new} new 5%+ position{'s' if n_new != 1 else ''}, {n_up} increase{'s' if n_up != 1 else ''}, "
                 f"{n_down} decrease{'s' if n_down != 1 else ''}).</p>"
                 f"<p>Stated purposes: {html.escape('; '.join(p.lower() for p in purposes))}.</p>")
        r = "".join(f"<tr><td class='lead-cell' data-label='Company'><a href='{SITE}/company/{i['code']}.html'>{_name(i['issuer'])}</a> "
                    f"<span class='muted'>{i['code']}</span></td><td class='num' data-label='Stake'>{_stake(i)}</td>"
                    f"<td class='num' data-label='Last change'>{_chg(i)}</td>"
                    f"<td class='num' data-label='First tracked'>{_stake(first[i['code']]) if first[i['code']] is not i else '·'} "
                    f"<span class='muted small'>{timeline.as_of(first[i['code']]) if first[i['code']] is not i else ''}</span></td>"
                    f"<td class='date' data-label='As of'>{timeline.as_of(i)}</td></tr>" for i in hold)
        table = ("<h2>Latest reported stake by company</h2><div class='tbl'><table class='data'><thead><tr><th>Company</th><th class='num'>Stake</th>"
                 f"<th class='num'>Last change</th><th class='num'>First tracked</th><th>As of</th></tr></thead><tbody>{r}</tbody></table></div>")
        ftitle = f"{name}: Japanese stock holdings from 5% filings"
        intro = (f"<div class='titlebar'><h1>{html.escape(ftitle)}</h1><button class='follow' type='button' data-k='f:{sl}' "
                 f"data-n='{html.escape(name)}'>Follow</button></div>") + intro
        # 1社だけを報告した個人（創業者・役員など）のページは、会社ページと同じ1行の繰り返しで検索需要も薄く、個人名でもあるので
        # 検索結果には出さない（ページ自体は会社ページからのリンク先として残す）。複数社を報告した個人投資家は対象のまま。
        quiet = len(latest) == 1 and is_person(items[0])
        write(f"filer/{sl}.html", ftitle,
              f"Japanese companies where {name} reported holding 5% or more ({len(latest)} compan{'ies' if len(latest) != 1 else 'y'}), from EDINET large shareholding reports, in English.",
              intro + table + layout.subscribe_box(SITE, "filer") + "<h2>All filings</h2>" + rows(items, with_company=True, with_filer=False),
              crumbs=[("filers.html", "Investors"), (None, name)], h1="", key=f"f:{sl}", robots="noindex,follow" if quiet else "")
        if not quiet:
            urls.append((f"{SITE}/filer/{sl}.html", items[0]["submitted"][:10]))

    # 以前に公開したが今は無いURL（コードの取り違えを直した会社ページなど）は、正しいページへ転送する。
    # 過去の週報メールとそのWeb版アーカイブに古いURLが残っており、Googleがたどると404になるため。
    redirects = load_redirects(os.path.join(root, "redirects.csv"))
    for old, targets in code_moves.items():
        new = max(targets, key=targets.get)
        redirects.setdefault(f"company/{old}.html", f"company/{new}.html")
    for old, new in redirects.items():
        if not os.path.exists(f"{out}/{old}") and os.path.exists(f"{out}/{new}"):
            code = new.rsplit("/", 1)[-1][:-5]
            label = f"{by_co[code][0]['issuer']} ({code})" if new.startswith("company/") and code in by_co else new
            os.makedirs(os.path.dirname(f"{out}/{old}") or out, exist_ok=True)
            open(f"{out}/{old}", "w").write(layout.redirect(f"{SITE}/{new}", label))

    for old, new in moved.items():  # 名寄せで無くなったページは、まとめた先へ転送する（検索結果や外部のリンクを切らさない）
        if old not in by_filer and new in by_filer:
            open(f"{out}/filer/{old}.html", "w").write(layout.redirect(f"{SITE}/filer/{new}.html", by_filer[new][0]["filer"]))

    review_urls = review.build(SITE, out, all_items, tob_items, write, newest)  # アクティビストの1年のまとめ（activists/YYYY.html）
    act_urls = edge.activists(SITE, out, all_items, write, rows, filer_link, newest, reviews=review.years(all_items))
    urls += act_urls + review_urls

    fl_sorted = sorted(by_filer.items(), key=lambda kv: kv[1][0]["filer"].lower())
    fl_list = "".join(f"<li><a href='{SITE}/filer/{sl}.html'>{html.escape(v[0]['filer'])}</a> <span class='muted'>· {len({i['code'] for i in v})}</span></li>"
                      for sl, v in fl_sorted)
    write("filers.html", "Investors filing 5% reports in Japan", "Funds, companies and individuals that filed large shareholding reports on Japanese listed companies, with their stakes in English.",
          f"<p class='lead'>{len(by_filer):,} filers with an English name, and the number of Japanese companies each reported on.</p>"
          "<input class='filter' id='q' type='search' placeholder='Filter by name…' aria-label='Filter filers'>"
          f"<ul class='cols' id='cl'>{fl_list}</ul>" + FILTER_JS, crumbs=[(None, "Investors")])
    urls.append((f"{SITE}/filers.html", newest))

    today_jst = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date().isoformat()
    for wk, items in weeks.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        n_new, n_up, n_down, n_amend = timeline.moves(items)
        n_flag = sum(1 for i in items if i["activist_flag"])
        partial = wk > today_jst  # 土曜になれば、その週の報告は出そろっている（土日は提出が無い）
        intro = ((f"<p class='kicker'>Week in progress: updated each weekday</p>" if partial else "")
                 + f"<p class='lead'>{len(items)} large shareholding reports were tracked for the week ending {wk}: "
                 f"{n_new} new 5%+ positions, {n_up} increases and {n_down} decreases"
                 + (f"; {n_amend} more correct{'s' if n_amend == 1 else ''} earlier reports. " if n_amend else ". ") +
                 f"{n_flag} filer{'s' if n_flag != 1 else ''} stated that they may make proposals to management.</p>")
        hl_html = brief_ol(items, "In brief")
        write(f"week/{wk}.html", f"Japan 5% shareholding filings, week ending {wk}",
              f"All Japanese large shareholding (5% rule) reports filed in the week ending {wk}, in English: {n_new} new positions, {n_up} increases, {n_down} decreases.",
              intro + stats(items) + hl_html + layout.subscribe_box(SITE, "week") + "<h2>All filings this week</h2>" + rows(items, with_company=True),
              crumbs=[("weeks.html", "Weekly archive"), (None, f"Week ending {wk}")])
        urls.append((f"{SITE}/week/{wk}.html", wk))

    by_year = defaultdict(list)
    for w in sorted(weeks, reverse=True):
        by_year[w[:4]].append(w)
    wk_list = "".join(f"<h3>{y}</h3><ul class='cols'>" + "".join(
        f"<li><a href='{SITE}/week/{w}.html'>Week ending {w}</a> <span class='muted'>· {len(weeks[w])}</span></li>" for w in ws) + "</ul>"
        for y, ws in sorted(by_year.items(), reverse=True))
    mo_list = "".join(f"<li><a href='{SITE}/month/{m}.html'>{dt.date.fromisoformat(m + '-01').strftime('%B %Y')}</a> <span class='muted'>· {len(v)}</span></li>"
                      for m, v in sorted(months.items(), reverse=True))
    write("weeks.html", "Archive of Japan 5% filings by week and month", "Every week and month of Japanese large shareholding reports, in English.",
          f"<p class='lead'>Every large shareholding report tracked so far, by month and by week ({len(all_items):,} filings).</p>"
          f"<h2>Monthly reviews</h2><ul class='cols'>{mo_list}</ul><h2>Weeks</h2>{wk_list}"
          + layout.subscribe_box(SITE, "weeks"), crumbs=[(None, "Archive")])
    urls.append((f"{SITE}/weeks.html", newest))

    os.makedirs(f"{out}/month", exist_ok=True)
    for m, items in months.items():
        items.sort(key=lambda i: i["submitted"], reverse=True)
        label = dt.date.fromisoformat(m + "-01").strftime("%B %Y")
        news = sorted((i for i in items if i["change"] is None and not i.get("is_amendment") and not i.get("_late")), key=lambda i: -(i["ratio"] or 0))[:20]
        exits = sorted((i for i in items if not i.get("is_amendment") and i["ratio"] is not None and i["ratio"] < 5 and (i["ratio_prev"] or 0) >= 5), key=lambda i: -(i["ratio_prev"] or 0))[:20]
        flags = [i for i in items if i["activist_flag"]]
        cnt = defaultdict(int)
        for i in items:
            cnt[i["filer"]] += 1
        busiest = sorted(cnt.items(), key=lambda kv: -kv[1])[:10]
        body = (f"<p class='lead'>{len(items):,} large shareholding reports on {len({i['code'] for i in items})} Japanese companies were tracked in {label}.</p>"
                + stats(items)
                + brief_ol(items, "The month in brief", limit=8)
                + (("<h2>Largest new 5%+ positions</h2>" + rows(news, with_company=True)) if news else "")
                + (("<h2>Filers that may make proposals <span class='dag'>†</span></h2>" + rows(flags, with_company=True)) if flags else "")
                + (("<h2>Fell below 5% or sold out</h2>" + rows(exits, with_company=True)) if exits else "")
                + (("<h2>Most active filers</h2><ul class='cols'>" + "".join(
                    f"<li>{filer_link({'filer': f})} <span class='muted'>· {n}</span></li>" for f, n in busiest) + "</ul>") if busiest else "")
                + layout.subscribe_box(SITE, "month"))
        write(f"month/{m}.html", f"Japan 5% shareholding filings in {label}",
              f"Large shareholding reports in Japan in {label}, in English: largest new stakes, exits and filers that may make proposals to management.",
              body, crumbs=[("weeks.html", "Archive"), (None, label)])
        urls.append((f"{SITE}/month/{m}.html", max(i["submitted"][:10] for i in items)))

    flagged = sorted((i for i in all_items if i["activist_flag"]), key=lambda i: i["submitted"], reverse=True)
    write("proposals.html", "Activist investors in Japan: 5% filers that may make proposals to management",
          "Large shareholding reports in Japan where the filer states it may make important proposals to management (activist-style disclosures), in English.",
          "<p class='lead'>Filings where the stated purpose or the important-proposal field indicates the filer may make proposals to management. "
          "This includes activist investors but also parent companies and tender offer bidders, so check each filing. "
          f"For well-known activist funds grouped by investor, see the <a href='{SITE}/activists/'>activist tracker</a>.</p>"
          + proposals_board(flagged) + "<h2>Latest filings</h2>" + rows(flagged[:150], with_company=True)
          + (f"<p class='small muted'>Showing the latest 150 of {len(flagged)} filings. Older ones are on each company and filer page.</p>" if len(flagged) > 150 else "") + layout.subscribe_box(SITE, "proposals"), crumbs=[(None, "Proposals to management")])
    urls.append((f"{SITE}/proposals.html", newest))

    co_sorted = sorted(by_co.items(), key=lambda kv: kv[1][0]["issuer"].lower())
    co_list = "".join(f"<li><a href='{SITE}/company/{c}.html'>{_name(v[0]['issuer'], v[0].get('issuer_ja') if not names_mod.is_english(v[0]['issuer']) else None)}</a> "
                      f"<span class='muted'>{c}</span></li>" for c, v in co_sorted)
    write("companies.html", "Japanese companies with 5% shareholding filings", "All Japanese listed companies tracked by Japan Ownership Ledger, with their large shareholding reports in English.",
          f"<p class='lead'>{len(by_co):,} listed companies with at least one large shareholding report tracked so far. Search by English name or securities code.</p>"
          "<input class='filter' id='q' type='search' placeholder='Filter by name or code…' aria-label='Filter companies'>"
          f"<ul class='cols' id='cl'>{co_list}</ul>" + FILTER_JS,
          crumbs=[(None, "Companies")])
    urls.append((f"{SITE}/companies.html", newest))

    write("about.html", "About Japan Ownership Ledger and our methodology",
          "What Japan Ownership Ledger covers, how the data is collected from EDINET, how it is translated, and its limitations.",
          ABOUT + layout.subscribe_box(SITE, "about"), crumbs=[(None, "About & methodology")], h1="About & methodology")
    urls.append((f"{SITE}/about.html", None))

    acc = accuracy.load(os.path.join(root, "accuracy.json"))
    if acc:
        write("accuracy.html", "How accurate is this data? 50 filings checked against the originals",
              f"We compared {len(acc['rows'])} randomly chosen reports with the original filings on EDINET: what matched, what was wrong, what we fixed and what the check cannot show.",
              accuracy.page(SITE, acc, set(by_co)), crumbs=[("about.html", "About"), (None, "Accuracy")], h1="How accurate is this data?")
        urls.append((f"{SITE}/accuracy.html", acc["checked"]))

    import legal
    write("privacy.html", "Privacy Policy", "How Japan Ownership Ledger collects and uses email addresses and other personal data.",
          legal.privacy(bool(layout.CF_BEACON)), crumbs=[(None, "Privacy Policy")])
    write("terms.html", "Terms of Use", "Terms of use for the Japan Ownership Ledger website and email digest. Factual information only, not investment advice.",
          legal.TERMS, crumbs=[(None, "Terms of Use")])
    urls += [(f"{SITE}/privacy.html", None), (f"{SITE}/terms.html", None)]

    latest_wk = max(weeks) if weeks else None
    latest = sorted(all_items, key=lambda i: i["submitted"], reverse=True)[:30]
    fl_links = "".join(f"<li><a href='{SITE}/filer/{sl}.html'>{html.escape(v[0]['filer'])}</a> <span class='muted'>· {len(v)}</span></li>"
                       for sl, v in sorted(by_filer.items(), key=lambda kv: -len(kv[1]))[:24])
    since = min((i["submitted"][:10] for i in all_items), default=newest)
    stories = explain.developing(all_items, newest, limit=24)
    ed = front.edition(root, weeks, tob_items, today_jst)  # 見本にする直近の号
    hero = ("<section class='hero front'><div class='wrap'><div id='subscribe'>"
            "<div class='top-slot'><div class='since'></div><div class='mine'></div></div>"
            "<p class='kicker'>Who owns corporate Japan, in English</p>"
            "<h1>Who is buying into Japanese companies, and who is getting out.</h1>"
            "<p class='lead'>Anyone who takes more than 5% of a listed Japanese company has to declare it, and declare it again as the stake moves. "
            "The filings are in Japanese. Every Saturday we set out the week's in plain English, in one free email.</p>"
            + front.form(SITE, ed, "home")
            + f"<p class='newhere'><a class='btn line' href='{SITE}/start/'>New here? Read the ledger in three minutes →</a></p></div>"
            "<aside class='side'><div class='since'></div><div class='mine'></div>" + (front.peek(SITE, ed) if ed and ed["picks"] else "")
            + "</aside></div></section>")
    review_years = review.years(all_items)
    find = (f"<div class='find'><form class='hs' action='{SITE}/search.html' method='get' role='search'><input type='search' name='q' "
            "placeholder='Look up a company, code (e.g. 7203) or investor' aria-label='Search companies and investors'><button type='submit'>Search</button></form>"
            f"<div class='quick'><a href='{SITE}/activists/'>Activist tracker</a>"
            + (f"<a href='{SITE}/activists/{review_years[0]}.html'>Activists in {review_years[0]}: the year in review</a>" if review_years else "") + f"<a href='{SITE}/tender-offers.html'>Tender offers</a>"
            f"<a href='{SITE}/companies.html'>All companies</a><a href='{SITE}/downloads.html'>Download CSV</a></div></div>")
    # 最初の画面で見せた報告は繰り返さない。週の途中は「今週ここまで」、週末から月曜までは同じ号の残りを出す
    shown = {i["doc_id"] for i in ed["picks"]} if ed else set()
    same = bool(ed) and ed["wk"] == latest_wk
    wk_block = ""
    if latest_wk:
        h = f"More from the week ending {latest_wk}" if same else f"This week so far (ending {latest_wk})"
        ol = brief_ol(weeks[latest_wk], h, limit=8 if same else 6, skip=shown if same else ())
        wk_block = (ol or f"<h2>{h}</h2>").replace("</h2>", "</h2>" + stats(weeks[latest_wk]), 1)
    why = ("<h2>Why read it here</h2><div class='pillars'>"
           "<div><h3>Every filing, every company</h3><p>Every large shareholding and change report, not a top ten, "
           "including the small and mid caps that rarely reach English-language news, plus <a href='tender-offers.html'>tender offers</a>. "
           "Each company has its own page with the full history and a chart.</p></div>"
           "<div><h3>What a stake can do</h3><p>Each filing is set against the thresholds in Japanese company law (a third, a half, two thirds, 90%), "
           "so you can see when a holder gains a veto, a majority or the power to buy out the rest.</p></div>"
           "<div><h3>Figures you can trace</h3><p>Taken from the official structured data by fixed rules, checked before publishing, "
           "with every line linked to the original filing on EDINET.</p></div></div>")
    faq_html, faq_ld = faq_block([
        ("What is a large shareholding report?",
         "Under Japan's Financial Instruments and Exchange Act, anyone who comes to hold more than 5% of a listed company's shares must file a large shareholding report "
         "within five business days, and file a change report when the stake moves by one percentage point or more. Filings are published on EDINET, mostly in Japanese."),
        ("I am new to this. Where should I start?",
         f"With the three-minute guide, <a href='{SITE}/start/'>Start here</a>. It explains the one rule behind every filing, how to read a line, "
         "and the ownership ladder: the thresholds at which a stake gives its holder a veto, a majority or the power to buy out the rest."),
        ("How is this different from reading EDINET directly?",
         "EDINET lists filings one by one in Japanese. We collect them every business day, extract the stake, the change and the stated purpose, use official English names "
         "where available, and keep the history, with a page for each company and investor."),
        ("How does Follow work?",
         "Press Follow on a company or investor page. The list is stored in your own browser (nothing is sent to us, and there is no account), "
         "and the front page shows those names first, marking anything filed since your last visit."),
        ("Does it cost anything?", "The site and the Saturday edition are free. You can unsubscribe at any time."),
        ("Is this investment advice?", "No. We publish factual summaries of public filings. We do not recommend or rate any security, and every reader receives the same content."),
    ])
    trust = (f"<p class='trust'><b>{len(all_items):,}</b> filings on record · <b>{len(by_co):,}</b> companies · {since} to {newest} · "
             "source: Financial Services Agency of Japan (EDINET) · every line links to the original filing · "
             f"<a href='{SITE}/about.html'>how we read them</a></p>")
    body = (trust + find + explain.stories_html(SITE, stories[:6], filer_href).replace(
                "<div class='story-grid'>", "<p class='small muted' id='followhint'>Press <b>Follow</b> on any company or investor and it will be at the top of this page, "
                "with anything new marked, the next time you come back. Kept in this browser only.</p><div class='story-grid'>", 1)
            + wk_block + front.contents(SITE, ed, "home-mid")
            + "<h2>Latest filings</h2>" + rows(latest[:15], with_company=True)
            + f"<p><a href='{SITE}/proposals.html'>All filers that may make proposals →</a> &nbsp; "
            + (f"<a href='{SITE}/week/{latest_wk}.html'>Full list for the week ending {latest_wk} →</a>" if latest_wk else "") + "</p>"
            + propage.teaser(SITE) + why
            + (f"<h2>Most active investors</h2><ul class='cols'>{fl_links}</ul><p><a href='{SITE}/filers.html'>All investors →</a></p>" if fl_links else "")
            + f"<p><a href='{SITE}/companies.html'>Browse all {len(by_co):,} companies →</a> &nbsp; <a href='{SITE}/weeks.html'>Weekly and monthly archive →</a>"
            + (f" &nbsp; <a href='{SITE}/month/{max(months)}.html'>{dt.date.fromisoformat(max(months) + '-01').strftime('%B %Y')} in review →</a>" if months else "") + "</p>"
            + "<h2>Guides</h2><ul class='cols'>" + f"<li><a href='{SITE}/start/'>Start here: reading the ledger in three minutes</a></li>"
            + "".join(f"<li><a href='{SITE}/{p}'>{html.escape(t)}</a></li>" for p, t, _ in guides.GUIDES)
            + f"<li><a href='{SITE}/rankings/'>Annual rankings</a></li><li><a href='{SITE}/downloads.html'>Download the data (CSV)</a></li></ul>"
            + faq_html + qa_mod.ask_box(SITE, "home") + layout.subscribe_box(SITE, "home-bottom"))
    # 続きのある話（一覧）・入門ページ・フォロー用の索引
    write("developing.html", "Developing: Japanese stakes that are still moving",
          "Positions in Japanese listed companies that are still being built or have just crossed a legal threshold, from 5% rule filings, in English.",
          "<p class='lead'>The filings where the story is not over: an investor adding to a stake filing after filing, or a holding that has just crossed "
          "one of the thresholds in Japanese company law. Each card shows the next mark on the ladder and how far away it is.</p>"
          + (explain.stories_html(SITE, stories, filer_href, more=False) if stories else "<p>No positions meet the rules this week.</p>")
          + f"<p class='small muted'>Rules: at least two increases (or a first filing and an increase) in the last {150} days adding up to 2 points or more, "
          "or a threshold above 5% crossed in the last 30 days; latest filing within 45 days. Client holdings of asset managers and brokers' trading inventory "
          f"are left out. <a href='{SITE}/start/#ladder'>About the thresholds</a>.</p>"
          + layout.subscribe_box(SITE, "developing"), crumbs=[(None, "Developing")])
    urls.append((f"{SITE}/developing.html", newest))
    ex = next((i for i in latest if i.get("activist_flag") and i["ratio"] is not None and not i.get("is_amendment")), None) or \
        next((i for i in latest if i["ratio"] is not None and not i.get("is_amendment")), None)
    os.makedirs(f"{out}/start", exist_ok=True)
    write("start/", "How to read Japan's 5% shareholding filings, in three minutes",
          "A plain-English introduction to Japan's large shareholding reports: the 5% rule, how to read a filing, and the ownership thresholds that matter.",
          explain.start_page(SITE, ex, len(all_items), len(by_co), since, layout.subscribe_box(SITE, "start")),
          crumbs=[(None, "Start here")], h1="Reading the ledger in three minutes")
    urls.append((f"{SITE}/start/", None))
    write("questions.html", "Reader questions about Japan's 5% filings",
          "Questions from readers about Japanese large shareholding reports, activist investors and tender offers, answered in plain English.",
          qa_mod.page_body(SITE, qa_mod.load(os.path.join(root, "questions.json"))), crumbs=[(None, "Reader questions")])
    urls.append((f"{SITE}/questions.html", None))
    # 日本語版（トップ・はじめての方へ・進行中の動き・読者の質問）
    for d in ("ja", "ja/start"):
        os.makedirs(f"{out}/{d}", exist_ok=True)

    def write_ja(path, title, desc, body, **kw):
        fn = (path + "index.html") if path.endswith("/") else path
        open(f"{out}/{fn}", "w").write(layout.page_ja(SITE, path, title, desc, body, updated=newest, **kw))
        urls.append((f"{SITE}/{path}", newest if path in ("ja/", "ja/developing.html") else None))

    ja_hero, ja_body = ja_mod.top(SITE, latest_wk, weeks.get(latest_wk, []), ed, stories, latest[:15], len(all_items), len(by_co), since, newest, highlights)
    write_ja("ja/", "日本企業の大量保有報告書（5%ルール）を毎日読み解く台帳",
             "上場企業の株を5%超保有した者の届け出（大量保有報告書・変更報告書）を毎営業日に集め、買い増し・売却・アクティビストの動きを会社ごとに記録。法律上の節目に照らした読み解き付き。",
             ja_body, hero=ja_hero, h1="")
    write_ja("ja/start/", "大量保有報告書の読み方：3分でわかる5%ルール",
             "5%ルールとは何か、届け出の1行の読み方、3分の1・過半数・3分の2・90%という持ち分の節目が持つ意味を、3分で。",
             ja_mod.start(SITE, ex, len(all_items), len(by_co), since), h1="3分でわかる、台帳の読み方", crumbs=[(None, "はじめての方へ")])
    write_ja("ja/developing.html", "進行中の動き：買い増しが続く大株主・節目を越えた保有",
             "何度も買い増しているアクティビストや、3分の1・過半数などの節目を越えたばかりの保有を、規則に基づいて一覧に。次の節目までの距離付き。",
             ja_mod.developing(SITE, stories), crumbs=[(None, "進行中の動き")])
    write_ja("ja/questions.html", "読者の質問：大量保有報告書・アクティビスト・TOB",
             "大量保有報告書やアクティビスト、公開買付についての読者の質問に、わかりやすくお答えします。",
             ja_mod.questions_page(SITE, qa_mod.load(os.path.join(root, "questions.json"))), crumbs=[(None, "読者の質問")])
    if acc:
        write_ja("ja/accuracy.html", "データはどのくらい正確か：50件を原本と照合した結果",
                 f"無作為に選んだ{len(acc['rows'])}件の届け出をEDINETの原本と照合した結果。一致した項目、見つかった誤り、直したこと、残っている限界。",
                 accuracy.page_ja(SITE, acc, set(by_co)), h1="データはどのくらい正確か", crumbs=[(None, "データの正確さ")])
    open(f"{out}/ledger.json", "w").write(explain.ledger_json(by_co, by_filer, newest))
    # データセットの構造化データ（Google Dataset Search 用）はデータの入口である downloads.html に置く（guides.downloads）
    site_ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "Japan Ownership Ledger",
                "url": f"{SITE}/", "inLanguage": "en",
                "description": "English digest of Japan's large shareholding reports (5% rule), updated every business day."},
               {"@context": "https://schema.org", "@type": "Organization", "name": "Japan Ownership Ledger", "url": f"{SITE}/",
                "sameAs": [REPO_URL]},
               faq_ld]
    write("", "Japan 5% shareholding filings in English",
          "Who is buying into Japanese listed companies and who is selling, from the 5% rule filings, in English. A free weekly email, and a page for every company.",
          body, hero=hero, h1="", jsonld=site_ld)
    urls.insert(0, (f"{SITE}/", newest))
    urls.extend(checkpage.build(out, SITE))
    urls.append((propage.build(out, SITE), None))
    urls.extend(guides.build(SITE, out, all_items, write, rows, filer_link, stats, len(by_co), tob=tob_info))
    urls.extend(edge.search(SITE, out, write, by_co, by_filer, act_urls,
                            [("activists/", "Activist investor tracker"), ("tender-offers.html", "Tender offers (TOB tracker)")]
                            + [(p, t) for p, t, _ in guides.GUIDES]))
    write_sitemaps(out, urls)
    import shutil  # SNSで共有されたときの画像など（static/ の中身をそのまま公開）
    sdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
    if os.path.isdir(sdir):
        for fn in os.listdir(sdir):
            shutil.copy(os.path.join(sdir, fn), os.path.join(out, fn))
    open(f"{out}/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/sitemap-index.xml\n")
    write_feed(out, weeks)
    open(f"{out}/{indexnow_key()}.txt", "w").write(indexnow_key())  # IndexNow（Bing等への更新通知）の所有確認ファイル
    open(f"{out}/404.html", "w").write(layout.page(SITE, "404.html", "Page not found", "This page does not exist.",
        f"<p>This page does not exist. Try <a href='{SITE}/companies.html'>all companies</a> or <a href='{SITE}/'>the latest filings</a>.</p>"))
    return len(by_co)


def load_redirects(path: str) -> dict:
    """data/redirects.csv（old,new ＝ サイト内のパス）。以前に公開したURLを残すための転送表。"""
    out = {}
    if os.path.exists(path):
        import csv
        for r in csv.DictReader(open(path, encoding="utf-8")):
            if r.get("old") and r.get("new"):
                out[r["old"].strip().lstrip("/")] = r["new"].strip().lstrip("/")
    return out


SITEMAP_PARTS = [("companies", ("company/",)), ("investors", ("filer/", "activists/")), ("archive", ("week/", "month/")), ("pages", ())]


def write_sitemaps(out: str, urls: list) -> None:
    """sitemap.xml（全件、IndexNow もこれを読む）に加え、種類別の小さなサイトマップと、それを束ねる sitemap-index.xml を出す。
    Search Console で種類ごとの登録数が見られ、取得に失敗し続けるときに別のURLで送り直せる。"""
    def urlset(us):
        return ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + "".join(f"<url><loc>{html.escape(u)}</loc>" + (f"<lastmod>{m}</lastmod>" if m else "") + "</url>" for u, m in us) + "</urlset>")
    open(f"{out}/sitemap.xml", "w").write(urlset(urls))
    parts = {name: [] for name, _ in SITEMAP_PARTS}
    for u, m in urls:
        rel = u[len(SITE) + 1:] if u.startswith(SITE + "/") else u
        name = next((n for n, pre in SITEMAP_PARTS if pre and rel.startswith(pre)), "pages")
        parts[name].append((u, m))
    idx = []
    for name, us in parts.items():
        if not us:
            continue
        open(f"{out}/sitemap-{name}.xml", "w").write(urlset(us))
        last = max((m for _, m in us if m), default=None)
        idx.append(f"<sitemap><loc>{SITE}/sitemap-{name}.xml</loc>" + (f"<lastmod>{last}</lastmod>" if last else "") + "</sitemap>")
    open(f"{out}/sitemap-index.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                                + "".join(idx) + "</sitemapindex>")


def indexnow_key() -> str:
    """IndexNowの鍵（公開されて問題ない識別子）。サイトURLから決まるので保存不要。"""
    import hashlib
    return hashlib.sha256(("indexnow:" + SITE).encode()).hexdigest()[:32]


def write_feed(out: str, weeks: dict, _unused=None, limit: int = 20) -> None:
    """週ごとのまとめページのRSS。RSSリーダーや検索エンジンが新しい号を自動で見つけられるようにする。"""
    from email.utils import format_datetime
    items = []
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date().isoformat()  # 日本時間
    for wk in [w for w in sorted(weeks, reverse=True) if w <= today][:limit]:  # 途中の週は載せない
        v = weeks[wk]
        n_new = timeline.moves(v)[0]
        n_flag = sum(1 for i in v if i.get("activist_flag"))
        when = dt.datetime.combine(dt.date.fromisoformat(wk) - dt.timedelta(days=1), dt.time(22), dt.timezone.utc)  # 土曜7:00 JST
        url = f"{SITE}/week/{wk}.html"
        desc = (f"{len(v)} large shareholding reports filed in Japan in the week ending {wk}: {n_new} new 5%+ positions; "
                f"{n_flag} filers said they may make proposals to management.")
        items.append(f"<item><title>Japan 5% filings, week ending {wk}</title><link>{url}</link><guid isPermaLink='true'>{url}</guid>"
                     f"<pubDate>{format_datetime(when)}</pubDate><description>{html.escape(desc)}</description></item>")
    open(f"{out}/feed.xml", "w").write(
        "<?xml version='1.0' encoding='UTF-8'?><rss version='2.0'><channel><title>Japan Ownership Ledger</title>"
        f"<link>{SITE}/</link><description>Japan's large shareholding (5% rule) filings in English, every week.</description>"
        "<language>en</language>" + "".join(items) + "</channel></rss>")


FILTER_JS = ("<script>document.getElementById('q').addEventListener('input',function(e){var q=e.target.value.toLowerCase();"
             "document.querySelectorAll('#cl li').forEach(function(li){li.style.display=li.textContent.toLowerCase().indexOf(q)<0?'none':''})})</script>")


ABOUT = """<div class='prose'>
<p class='lead'>Japan Ownership Ledger is an independent English digest of Japan's large shareholding reports, the filings required under the “5% rule”.
It is written for investors, analysts and journalists outside Japan who follow ownership changes in Japanese listed companies but do not read the original Japanese filings every day.</p>

<h2 id='what'>What we cover</h2>
<ul>
<li><b>Large shareholding reports</b> (大量保有報告書): filed when a holder's stake in a listed company exceeds 5%.</li>
<li><b>Change reports</b> (変更報告書): filed when that stake moves by one percentage point or more, or when key details change.</li>
<li><b>Amendments</b> (訂正報告書): corrections to earlier filings, marked “Amended” with the date of the report they correct. A correction replaces the figure of that report; it is not counted as a new position and does not replace a later report. Reports filed more than 60 days after the event are marked “filed late” and placed at the date they describe.</li>
<li><b>Tender offers</b> (公開買付届出書・撤回届出書・公開買付報告書): launches, amendments, withdrawals and result reports, listed by target and bidder from the EDINET filing index.</li>
</ul>
<p>The weekly email covers every report filed in the previous seven days. This website keeps a page for each company, with a chart of reported stakes over time, a page for each filer with an English name, and weekly and monthly archives. The records go back to December 2024. The website is updated every business-day morning (Tokyo time) with the previous day's filings; the email goes out on Saturdays.</p>
<p>The <a href='activists/'>activist tracker</a> groups the filings of well-known activist investors by fund, with related filers (for example the Murakami-related funds) combined. <a href='search.html'>Search</a> finds any company by English name, Japanese name or securities code.</p>

<h2 id='method'>Methodology</h2>
<ol>
<li><b>Collection.</b> Every weekday we query the official EDINET API of the Financial Services Agency for all large shareholding filings submitted that day
(<a href='""" + SITE + """/guide/edinet-api-large-shareholding-reports.html'>the method, step by step</a>). The code is <a href='""" + REPO_URL + """' rel='noopener'>open source on GitHub</a>.</li>
<li><b>Extraction.</b> We read the structured XBRL data attached to each filing: issuer, securities code, filer, holding ratio, the ratio in the previous report, stated purpose of holding and the “important proposals” field. Where holders file jointly, we use the joint total. When most of an increase comes from a holder who has just joined the group, the weekly email says “joint holder added” instead of describing it as a purchase.</li>
<li><b>Change.</b> “Change” is the difference, in percentage points, between the current holding ratio and the ratio stated in the filer's previous report. “New 5%+” means there was no previous report.</li>
<li><b>English names.</b> Company names use, in order: the official English name registered on EDINET; the English name the company gives on the cover of its own annual or semi-annual report, or its listing registration statement, on EDINET; or the Latin-script part of the Japanese name (for example 株式会社GA technologies → GA technologies). If none exists, the name is shown as filed, in Japanese, with the securities code. Filer names use the English name given in the filing. Filers often spell their own name in more than one way, so filings under the same EDINET code are shown under one name: the English name used most often under the filer's current Japanese name. If the filer has since been renamed, the name at the time is shown beside the filing.</li>
<li><b>Purpose.</b> The stated purpose of holding is mapped to a short English category (for example “Pure investment” or “Strategic / business-relationship holding”) by fixed rules, not by a language model. The category is taken from the main sentence of the stated purpose; supplementary notes (for example about collateral agreements) are ignored. Anything that does not match a rule is labelled “Other (see original filing)”.</li>
<li><b>† Proposals.</b> A filing is flagged when the stated purpose says the filer makes, plans or may make important proposals (重要提案行為), or the dedicated field is filled in. Statements that no such proposals are intended are not flagged. This category includes activist investors, but also parent companies and tender offer bidders. It describes what the filer disclosed and is not a judgement about the filer.</li>
<li><b>Quality checks.</b> Each filing is checked automatically before publishing. Filings whose values look inconsistent (for example, a stake outside 0–100%, or both the current and previous stake below 5%) are held back until verified. Filings whose stated previous stake does not match the last report we recorded from the same filer are shown with a “Check filing” note. If the API returns no filings, fewer than 70% of filings pass the checks, or more than 25% are held back, the weekly email is not sent. We also compare a random sample with the original documents and <a href='accuracy.html'>publish the result</a>.</li>
</ol>

<h2 id='limits'>Limitations</h2>
<ul>
<li>Figures are taken from the filings as submitted. Filers sometimes correct them later, so always check the original filing (every row links to it on EDINET).</li>
<li>Holding ratios are those reported by the filer and may differ from figures based on the latest share count.</li>
<li>Translation of names and purposes is automated and may be imperfect.</li>
</ul>

<h2 id='name'>Our name</h2>
<p>This publication was called “Japan Stake Watch” until December 2026, when it was renamed Japan Ownership Ledger to avoid confusion with other publications of similar name. It is not affiliated with any other newsletter or data service.</p>

<h2 id='disclaimer'>Disclaimer</h2>
<p>Japan Ownership Ledger publishes factual summaries of public regulatory filings. It does not provide investment advice, does not recommend or rate any security,
and does not answer individual investment questions. Every reader receives the same content. Nothing on this site or in the email is an offer or solicitation
to buy or sell any security. Use the information at your own risk and verify it against the original filing before making any decision.</p>

<h2 id='license'>Data source and licence</h2>
<p>Source: EDINET, operated by the Financial Services Agency of Japan, used under the
<a href='https://www.digital.go.jp/resources/open_data/public_data_license_v1.0' rel='nofollow noopener'>Public Data License 1.0</a>.
The content has been translated, summarised and edited by Japan Ownership Ledger; it is not the original government data, and the Financial Services Agency is not responsible for it.</p>

<h2 id='contact'>Corrections</h2>
<p>Spotted an error? Reply to any digest email and we will review it. What our own checks have found is on the <a href='accuracy.html'>accuracy page</a>.</p>
</div>"""


if __name__ == "__main__":
    print(build(*sys.argv[1:]), "company pages")
