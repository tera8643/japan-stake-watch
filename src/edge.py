"""他の英語ニュースレターとの差をはっきりさせる機能（すべて無料・静的ページ）。

1. 公開買付（TOB）の一覧と会社ページの公開買付欄（data/tob/ から）
2. アクティビスト・ファンド別の追跡ページ（毎朝のデータ更新で自動的に最新化。系列の提出者はまとめる）
3. サイト内検索（会社名・証券コード・日本語名・提出者名。JSON索引を読み込んでブラウザ内で検索）
"""
from __future__ import annotations
import html, json, os, re
from collections import defaultdict

import layout
import names as names_mod
import timeline
import tob as tob_mod

# --- 2. アクティビスト ---------------------------------------------------------
# 報道で一般にアクティビストと呼ばれる投資家。系列の提出者はひとつにまとめる（英語名・日本語名のどちらかに一致）。
FAMILIES = [
    ("murakami", "Murakami-related funds", "City Index Eleventh, Minami Aoyama Fudosan, Reno, Office Support and related filers (often called the Murakami fund), grouped as commonly reported in the press",
     [r"city ?index", r"シティインデックス", r"南青山不動産", r"minami ?aoyama", r"^(株式会社)?\s*レノ$", r"^reno(,? ?inc\.?|,? ?co\.?,? ?ltd\.?)?$",
      r"オフィスサポート", r"office support", r"エスグラント", r"s-grant", r"村上\s*世彰", r"村上\s*絢", r"野村\s*絢", r"murakami,? ?(yoshiaki|aya)",
      r"(yoshiaki|aya) murakami", r"aya nomura|nomura,? ?aya"]),
    ("oasis", "Oasis Management", "Hong Kong-based fund", [r"oasis management", r"オアシス[・ ]?マネジメント"]),
    ("effissimo", "Effissimo Capital Management", "Singapore-based fund", [r"effissimo", r"エフィッシモ"]),
    ("strategic-capital", "Strategic Capital", "Tokyo-based fund", [r"strategic capital", r"ストラテジックキャピタル"]),
    ("3d", "3D Investment Partners", "Singapore-based fund", [r"3d investment", r"スリーディー[・ ]?インベストメント"]),
    ("dalton-navf", "Dalton Investments / Nippon Active Value Fund", "Dalton, Nippon Active Value Fund and Rising Sun Management",
     [r"dalton", r"ダルトン", r"nippon active value", r"ニッポン[・ ]?アクティブ[・ ]?バリュー", r"rising sun management", r"ライジング[・ ]?サン"]),
    ("elliott", "Elliott Management", "US-based fund", [r"elliott", r"エリオット"]),
    ("valueact", "ValueAct Capital", "US-based fund", [r"valueact", r"バリューアクト"]),
    ("palliser", "Palliser Capital", "UK-based fund", [r"palliser", r"パリサー"]),
    ("hibiki-path", "Hibiki Path Advisors", "Singapore-based fund", [r"hibiki path", r"ひびき[・ ]?パース"]),
    ("kaname", "Kaname Capital", "Tokyo-based fund", [r"kaname capital", r"カナメ[・ ]?キャピタル"]),
    ("avi", "Asset Value Investors (AVI)", "UK-based fund", [r"asset value investors", r"アセット[・ ]?バリュー[・ ]?インベスターズ"]),
    ("yamauchi-no10", "Yamauchi No.10 Family Office", "Kyoto-based family office", [r"yamauchi[- ]?no\.? ?10", r"ヤマウチ[・ ]?ナンバー[・ ]?テン"]),
    ("taiyo", "Taiyo Pacific Partners", "US-based fund", [r"taiyo pacific", r"タイヨウ[・ ]?パシフィック", r"taiyo fund", r"タイヨウ[・ ]?ファンド"]),
    ("ichigo", "Ichigo Asset Management", "Tokyo/Singapore-based fund", [r"ichigo asset", r"いちごアセット"]),
    ("third-point", "Third Point", "US-based fund", [r"third point", r"サード[・ ]?ポイント"]),
    ("starboard", "Starboard Value", "US-based fund", [r"starboard value", r"スターボード"]),
    ("cevian", "Cevian Capital", "Europe-based fund", [r"cevian", r"セビアン"]),
]
# 英語名がEDINETに無い、よく知られた提出者の英語表記（照合は names.ja_key: 会社の種類・空白を無視）
FILER_EN = {names_mod.ja_key(k): v for k, v in [
    ("シティインデックスイレブンス", "City Index Eleventh Co., Ltd."),
    ("シティインデックスフィフス", "City Index Fifth Co., Ltd."),
    ("南青山不動産", "Minami Aoyama Fudosan Co., Ltd."),
    ("エスグラントコーポレーション", "S-Grant Corporation"),
    ("レノ", "Reno, Inc."),
    ("オフィスサポート", "Office Support Co., Ltd."),
    ("村上世彰", "Yoshiaki Murakami"),
    ("村上絢", "Aya Murakami"),
    ("野村絢", "Aya Nomura"),
]}
_RX = [(k, n, d, [re.compile(p, re.I) for p in pats]) for k, n, d, pats in FAMILIES]


def bidder_en(d: dict) -> str:
    """公開買付の買付者名。EDINETに英語名が無くても、上の表にある提出者は英語で出す。"""
    return FILER_EN.get(names_mod.ja_key(d["bidder"]), d["bidder"])


def family_of(i: dict) -> str | None:
    for k, _, _, rx in _RX:
        for name in (i.get("filer") or "", i.get("filer_ja") or ""):
            if any(r.search(name.strip()) for r in rx):
                return k
    return None


def _pct(x):
    return "n/a" if x is None else "%.2f%%" % x


def _positions(items):
    """会社ごとに、系列内で最新の報告と、記録上最初の報告。"""
    latest, first = {}, {}
    for i in sorted(items, key=timeline.seq):  # 古い報告の訂正を「最新」としない
        if i.get("ratio") is None:
            continue
        latest[i["code"]] = i
        first.setdefault(i["code"], i)
    return latest, first


def _diff(a, b):
    if a is None or b is None:
        return ""
    d = a - b
    if abs(d) < 0.005:
        return "<span class='flat'>0.00pt</span>"
    return f"<span class='{'up' if d > 0 else 'down'}'>{'▲' if d > 0 else '▼'} {abs(d):.2f}pt</span>"


def _pos_table(site, latest, first, filer_link):
    rows = []
    for c, i in sorted(latest.items(), key=lambda kv: -(kv[1]["ratio"] or 0)):
        f = first[c]
        since = (f"{_pct(f['ratio'])} <span class='muted small'>{timeline.as_of(f)}</span>") if f is not i else "·"
        rows.append(f"<tr><td class='lead-cell' data-label='Company'><a href='{site}/company/{c}.html'>{html.escape(i['issuer'])}</a> "
                    f"<span class='muted'>{c}</span></td><td class='num' data-label='Stake'>{_pct(i['ratio'])}</td>"
                    f"<td class='num' data-label='First tracked'>{since}</td><td class='num' data-label='Change since'>{_diff(i['ratio'], f['ratio']) if f is not i else ''}</td>"
                    f"<td data-label='Filed by'>{filer_link(i)}</td><td class='date' data-label='Last filing'>{i['submitted'][:10]}</td>"
                    f"<td class='src' data-label='Source'><a href='{html.escape(i['url'])}' rel='nofollow noopener'>EDINET ↗</a></td></tr>")
    return ("<div class='tbl'><table class='data'><thead><tr><th>Company</th><th class='num'>Latest stake</th><th class='num'>First tracked</th>"
            "<th class='num'>Change since</th><th>Filed by</th><th>Last filing</th><th>Source</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table></div>")


def activists(site, out, items, write, rows, filer_link, newest, reviews=()) -> list:
    os.makedirs(f"{out}/activists", exist_ok=True)
    by = defaultdict(list)
    for i in items:
        k = family_of(i)
        if k:
            by[k].append(i)
    since = min((i["submitted"][:10] for i in items), default=newest)
    urls, summary = [], []
    meta = {k: (n, d) for k, n, d, _ in FAMILIES}
    for k, fam in by.items():
        name, desc = meta[k]
        latest, first = _positions(fam)
        above = {c: i for c, i in latest.items() if i["ratio"] >= 5}
        below = {c: i for c, i in latest.items() if i["ratio"] < 5}
        last = max(i["submitted"][:10] for i in fam)
        summary.append((k, name, len(above), len(fam), last))
        entities = sorted({i["filer"] for i in fam})
        body = (f"<p class='lead'>Japanese listed companies where <b>{html.escape(name)}</b> reported a stake in large shareholding reports (5% rule) on EDINET: "
                f"{len(fam)} filing{'s' if len(fam) != 1 else ''} since {min(i['submitted'][:10] for i in fam)}, "
                f"{len(above)} compan{'ies' if len(above) != 1 else 'y'} at 5% or more in the latest report. Updated every business-day morning, Tokyo time.</p>"
                f"<p class='small muted'>{html.escape(desc)}. Filers grouped here: {html.escape('; '.join(entities[:12]))}{' …' if len(entities) > 12 else ''}. "
                "Stakes are as reported, including joint holders named in each filing.</p>"
                + (f"<h2>Current positions (5% or more)</h2>{_pos_table(site, above, first, filer_link)}" if above else "")
                + (f"<h2>Fell below 5% or exited</h2>{_pos_table(site, below, first, filer_link)}" if below else "")
                + layout.subscribe_box(site, "activists", title=f"Get {name}'s next filing in your inbox",
                                       text="The Saturday edition covers the week's largest moves and every filer that may make proposals to management, "
                                            "with a link to the full list, where any new filing by this investor appears. Free.")
                + "<h2>All filings</h2>" + rows(sorted(fam, key=lambda i: i["submitted"], reverse=True)[:200], with_company=True))
        # 検索語は「<ファンド名> Japan holdings」が多い（stocks/stakes より holdings）。年は最新の報告の年
        write(f"activists/{k}.html", f"{name} Japan holdings: stakes from 5% filings ({last[:4]})",
              f"{name}'s holdings in Japanese listed companies: {len(above)} at 5% or more in the latest filings, with the change since first tracked "
              "and links to each EDINET filing. Updated every business day.",
              body, crumbs=[("activists/", "Activist tracker"), (None, name)])
        urls.append((f"{site}/activists/{k}.html", last))
    summary.sort(key=lambda s: s[4], reverse=True)
    tbl = "".join(f"<tr><td class='lead-cell' data-label='Investor'><a href='{site}/activists/{k}.html'>{html.escape(n)}</a></td>"
                  f"<td class='num' data-label='Companies at 5%+'>{a}</td><td class='num' data-label='Filings'>{f}</td>"
                  f"<td class='date' data-label='Latest filing'>{l}</td></tr>" for k, n, a, f, l in summary)
    recent = sorted((i for v in by.values() for i in v), key=lambda i: i["submitted"], reverse=True)[:40]
    body = ("<p class='lead'>Every 5% filing by well-known activist investors in Japan, grouped by investor, with the latest stake in each company "
            "and how it has moved. Related filers (for example the Murakami-related funds) are grouped together. "
            f"Updated every business-day morning, Tokyo time, from EDINET. Data since {since}.</p>"
            + (f"<p><b>The year in review:</b> " + " · ".join(f"<a href='{site}/activists/{y}.html'>{y}</a>" for y in reviews)
               + ": new positions, the largest stakes built, exits, and tender offers.</p>" if reviews else "") +
            "<div class='tbl'><table class='data'><thead><tr><th>Investor</th><th class='num'>Companies at 5%+</th><th class='num'>Filings</th>"
            f"<th>Latest filing</th></tr></thead><tbody>{tbl}</tbody></table></div>"
            f"<p class='legend'>The list covers investors commonly described as activists in the press. Other filers that state they may make proposals to management "
            f"are on <a href='{site}/proposals.html'>Proposals to management</a>. Inclusion is not a judgement about any investor.</p>"
            + layout.subscribe_box(site, "activists")
            + "<h2>Latest activist filings</h2>" + rows(recent, with_company=True))
    write("activists/", f"Japan activist investor tracker ({newest[:4]}): holdings by fund",
          "Track activist investors in Japan (Oasis, Effissimo, Murakami-related funds, Strategic Capital, 3D, Dalton and more): every 5% filing, latest stakes and changes, updated daily.",
          body, crumbs=[(None, "Activist tracker")])
    urls.insert(0, (f"{site}/activists/", newest))
    return urls


# --- 1. 公開買付 -----------------------------------------------------------------
def _tob_table(site, nm, codes_with_page, newest=None):
    """公開買付の表を作る関数（一覧ページ・会社ページ・解説ページで共通）。"""
    def tname(d):
        if d.get("code") and nm is not None:
            en = nm.issuer_en(d["code"], d.get("target_ja", ""))[0]
            if en:
                return en
        return d["target"]

    def co(d):
        n = html.escape(tname(d))
        if d.get("code") and d["code"] in codes_with_page:
            return f"<a href='{site}/company/{d['code']}.html'>{n}</a> <span class='muted'>{d['code']}</span>"
        return n + (f" <span class='muted'>{d['code']}</span>" if d.get("code") else "")

    def row(d, with_co=True):
        who = "<i>Self-tender (company buying back its own shares)</i>" if d.get("self_tender") else html.escape(bidder_en(d))
        ja = f"<span class='ja' lang='ja'>{html.escape(d['bidder_ja'])}</span>" if (not d.get("self_tender") and d.get("bidder_ja") and d["bidder_ja"] != bidder_en(d)) else ""
        return ("<tr>" + (f"<td class='lead-cell' data-label='Target'>{co(d)}</td>" if with_co else "")
                + f"<td data-label='Bidder'>{who}{ja}</td><td data-label='Status'>{html.escape(tob_mod.status(d, newest))}</td>"
                f"<td class='date' data-label='Launched'>{d.get('launched') or '·'}</td><td class='date' data-label='Last filing'>{d['submitted'][:10]}</td>"
                f"<td class='src' data-label='Source'><a href='{html.escape(d['url'])}' rel='nofollow noopener'>EDINET ↗</a></td></tr>")

    def table(dd, with_co=True):
        return ("<div class='tbl'><table class='data'><thead><tr>" + ("<th>Target</th>" if with_co else "")
                + "<th>Bidder</th><th>Status</th><th>Launched</th><th>Last filing</th><th>Source</th></tr></thead><tbody>"
                + "".join(row(d, with_co) for d in dd) + "</tbody></table></div>")
    return table


def tob_recent(site, tob_items, nm, codes_with_page, n: int = 12) -> dict:
    """解説ページ（guide/japan-tender-offer-rules.html）に差し込む最新の実例と件数。データが無ければ空の辞書。"""
    if not tob_items:
        return {}
    ds = tob_mod.deals(tob_items)
    newest = max(i["submitted"][:10] for i in tob_items)
    since = min(i["submitted"][:10] for i in tob_items)
    others = [d for d in ds if not d.get("self_tender")]
    return {"table": _tob_table(site, nm, codes_with_page, newest)(others[:n]) if others else "", "n": len(ds),
            "n_self": sum(1 for d in ds if d.get("self_tender")), "since": since, "newest": newest,
            "n_withdrawn": sum(1 for d in ds if d["kind"] == "withdrawn")}


def tender_offers(site, out, tob_items, write, nm, codes_with_page, newest) -> tuple[list, dict]:
    """公開買付の一覧ページを作り、会社ページ用の欄（証券コード→HTML）を返す。"""
    guide = f"<p>{_a_guide(site)}</p>"
    if not tob_items:  # 取り込み開始直後（ナビのリンク先が404にならないよう、ページだけは作る）
        write("tender-offers.html", "Tender offers in Japan (TOB tracker, in English)",
              "Every tender offer (TOB) for a Japanese listed company filed on EDINET: target, bidder, status and links to the filings, updated daily.",
              "<p class='lead'>Tender offers (TOBs) for Japanese listed companies, from EDINET. We started collecting them in December 2026 and are loading "
              "the past two years; the list appears here within a few days and is then updated every business-day morning, Tokyo time.</p>"
              + guide + layout.subscribe_box(site, "tob"), crumbs=[(None, "Tender offers")])
        return [(f"{site}/tender-offers.html", newest)], {}

    table = _tob_table(site, nm, codes_with_page, newest or None)
    ds = tob_mod.deals(tob_items)
    since = min(i["submitted"][:10] for i in tob_items)
    last = max(i["submitted"][:10] for i in tob_items)
    n_self = sum(1 for d in ds if d.get("self_tender"))
    body = (f"<p class='lead'>Tender offers (TOBs) for Japanese listed companies filed on EDINET since {since}: {len(ds)} offers, "
            f"of which {n_self} are self-tenders (companies buying back their own shares). Updated every business-day morning, Tokyo time.</p>"
            "<p class='small muted'>Status is based on the latest filing type we have recorded (launch, amendment, withdrawal or result report). A result report is filed whether or not the offer succeeded. "
            "Offer prices, periods and the target's board opinion are in the original filings.</p>" + guide
            + table(ds[:300]) + (f"<p class='small muted'>Showing the latest 300 of {len(ds)}.</p>" if len(ds) > 300 else "")
            + layout.subscribe_box(site, "tob", text="The Saturday edition now lists the week's tender offer filings alongside the largest 5% filings. Free."))
    # 「japan tender offers 2026」のような年付きの検索に合わせ、タイトルに最新の届出の年を入れる
    write("tender-offers.html", f"Tender offers in Japan {last[:4]}: TOB tracker in English",
          f"Every tender offer (TOB) for a Japanese listed company filed on EDINET since {since}: target, bidder, status and links to the filings, updated daily.",
          body, crumbs=[(None, "Tender offers")])
    by_code = defaultdict(list)
    for d in ds:
        if d.get("code"):
            by_code[d["code"]].append(d)
    sections = {c: "<h2>Tender offers</h2>" + table(v, with_co=False) for c, v in by_code.items()}
    return [(f"{site}/tender-offers.html", newest)], sections


def _a_guide(site):
    return f"How tender offers work in Japan, including the 30% rule from May 2026: <a href='{site}/guide/japan-tender-offer-rules.html'>Japan's tender offer rules explained</a>."


# --- 3. 検索 ---------------------------------------------------------------------
SEARCH_JS = """<script>
(function(){var q=document.getElementById('sq'),out=document.getElementById('sr'),idx=null,base=%(base)s;
function norm(s){return (s||'').normalize('NFKC').toLowerCase();}
function show(){var v=norm(q.value).trim();if(!idx){return;}
 if(!v){out.innerHTML='';return;}
 var hits=[];for(var i=0;i<idx.length;i++){var e=idx[i],h=norm(e.n+' '+(e.j||'')+' '+(e.c||''));
  var s=(e.c&&e.c.toLowerCase()===v)?0:(norm(e.n).indexOf(v)===0?1:(h.indexOf(v)>=0?2:9));if(s<9){hits.push([s,e]);}}
 hits.sort(function(a,b){return a[0]-b[0]||a[1].n.localeCompare(b[1].n);});
 var lab={c:'Company',f:'Filer',a:'Activist',t:'Guide'};
 out.innerHTML=hits.length?hits.slice(0,60).map(function(h){var e=h[1];var li=document.createElement('li');var a=document.createElement('a');
  a.href=base+'/'+e.u;a.textContent=e.n;li.appendChild(a);var m=document.createElement('span');m.className='muted';
  m.textContent=' · '+lab[e.t]+(e.c?' '+e.c:'')+(e.j?' · '+e.j:'');li.appendChild(m);return li.outerHTML;}).join(''):'<li class=muted>No match. Try a securities code (e.g. 7203) or part of the name.</li>';}
 var p=new URLSearchParams(location.search).get('q');if(p){q.value=p;}
 fetch(base+'/search-index.json').then(function(r){return r.json();}).then(function(d){idx=d;
  if(p){var v=norm(p).trim();for(var i=0;i<d.length;i++){if(d[i].t==='c'&&d[i].c&&d[i].c.toLowerCase()===v){location.replace(base+'/'+d[i].u);return;}}}show();});
 q.addEventListener('input',show);})();
</script>"""


def search(site, out, write, by_co, by_filer, act_urls, extra) -> list:
    idx = []
    for c, v in by_co.items():
        e = {"t": "c", "n": v[0]["issuer"], "c": c, "u": f"company/{c}.html"}
        if v[0].get("issuer_ja") and v[0]["issuer_ja"] != v[0]["issuer"]:
            e["j"] = v[0]["issuer_ja"]
        idx.append(e)
    for sl, v in by_filer.items():
        e = {"t": "f", "n": v[0]["filer"], "u": f"filer/{sl}.html"}
        if v[0].get("filer_ja") and v[0]["filer_ja"] != v[0]["filer"]:
            e["j"] = v[0]["filer_ja"]
        idx.append(e)
    names = {k: n for k, n, _, _ in FAMILIES}
    for u, _ in act_urls:
        k = u.rsplit("/", 1)[-1].removesuffix(".html")
        if k in names:
            idx.append({"t": "a", "n": names[k], "u": f"activists/{k}.html"})
    idx += [{"t": "t", "n": n, "u": u} for u, n in extra]
    json.dump(idx, open(f"{out}/search-index.json", "w"), ensure_ascii=False, separators=(",", ":"))
    write("search.html", "Search companies and investors",
          "Search Japanese listed companies (by English name, Japanese name or securities code) and investors that filed 5% reports.",
          "<p class='lead'>Find a Japanese listed company by English name, Japanese name or securities code, or an investor by name.</p>"
          "<input class='filter' id='sq' type='search' placeholder='e.g. Toyota, 7203, トヨタ, Oasis…' aria-label='Search' autofocus>"
          "<ul class='results' id='sr'></ul>" + SEARCH_JS % {"base": json.dumps(site)},
          crumbs=[(None, "Search")])
    return [(f"{site}/search.html", None)]
