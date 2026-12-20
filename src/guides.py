"""検索流入用の英語ページ（読者集め・放置で効く入口）。

1. 解説ページ（guide/）: 「Japan 5% rule」「large shareholding report」「大量保有報告書 英語」「who owns a Japanese company」
   など、海外の投資家・記者が実際に検索する言葉に答える。本文は固定で、数字の例や一覧は毎回のデータから自動で差し込む。
2. 年間ランキング（rankings/）: 年ごとの最大の新規5%超保有・買い増し・よく報告した提出者・報告の多い会社。データが増えるほど自動で充実する。
3. データのダウンロード（downloads.html, downloads/*.csv）: 研究者・記者が引用・リンクしやすい（被リンク＝検索順位の材料）。

すべて事実の整理のみ（推奨・評価はしない）。法令の説明は 2026-12 時点の公開資料に基づく（出典はページ内に記載）。
"""
from __future__ import annotations
import csv, datetime as dt, html, io, os
from collections import defaultdict

import layout

FSA_FAQ = "https://www.fsa.go.jp/en/laws_regulations/faq_on_fiea/section05.html"
EDINET = "https://disclosure2.edinet-fsa.go.jp/"
LAW_NOTE = ("Based on the Financial Instruments and Exchange Act and the Financial Services Agency's published guidance as of December 2026. "
            "This is a plain-English summary for readers of the filings, not legal advice.")

GUIDES = [  # (path, title, short description)
    ("guide/japan-5-percent-rule.html", "Japan's 5% rule explained: large shareholding reports",
     "What triggers a large shareholding report in Japan, the deadlines, change reports, joint holders, the special reporting system and the 2026 amendments."),
    ("guide/how-to-read-a-large-shareholding-report.html", "How to read a Japanese large shareholding report (with glossary)",
     "A field-by-field English guide to 大量保有報告書 and 変更報告書: holding ratio, joint holders, purpose of holding, important proposals and more."),
    ("guide/find-major-shareholders-of-a-japanese-company.html", "How to find the major shareholders of a Japanese company",
     "Where to look up who owns 5% or more of a Japanese listed company, in English: EDINET, annual reports and this site's company pages."),
    ("guide/activist-investors-in-japan.html", "Activist investors in Japan: who discloses proposals to management",
     "Which filers state in their 5% filings that they may make important proposals to management, which companies they target, and how to read the flag."),
    ("guide/cross-shareholding-unwinding-japan.html", "Cross-shareholding unwinding in Japan: strategic holders selling down",
     "Tracking Japanese cross-shareholdings being sold: 5% filings by strategic and business-relationship holders that cut or exit their stakes, updated every week."),
]

import re as _re
_CORP = _re.compile(r"(co\.|ltd|inc\b|corp|bank|k\.k|llc|limited|holdings|company|insurance|group|trust|株式会社|銀行|保険|信託|組合)", _re.I)


def is_company(name: str) -> bool:
    """持ち合いは会社同士の話なので、個人（創業者など）の報告は除く。"""
    return bool(_CORP.search(name or ""))


STRATEGIC = {"Strategic / business-relationship holding", "Long-term stable shareholding", "Capital / business alliance"}


def guide_cross(site, items, rows):
    """持ち合い・政策保有株の売却（保有目的が政策・取引関係・安定株主・提携の報告で、割合が減ったもの）。"""
    v = [i for i in items if i["purpose"] in STRATEGIC and not i.get("is_amendment") and i["ratio"] is not None and is_company(i["filer"])]
    newest = max((i["submitted"][:10] for i in items), default="")
    cut = (dt.date.fromisoformat(newest) - dt.timedelta(days=365)).isoformat() if newest else ""
    v = [i for i in v if i["submitted"][:10] >= cut]
    downs = [i for i in v if (i["change"] or 0) < 0]
    ups = [i for i in v if (i["change"] or 0) > 0]
    exits = [i for i in downs if i["ratio"] < 5 and (i.get("ratio_prev") or 0) >= 5]
    by_m = defaultdict(lambda: [0, 0, 0])
    for i in downs:
        by_m[i["submitted"][:7]][0] += 1
    for i in exits:
        by_m[i["submitted"][:7]][1] += 1
    for i in ups:
        by_m[i["submitted"][:7]][2] += 1
    mt = "".join(f"<tr><td class='lead-cell' data-label='Month'>{dt.date.fromisoformat(m + '-01').strftime('%B %Y')}</td><td class='num' data-label='Cuts'>{a}</td>"
                 f"<td class='num' data-label='Below 5%'>{b}</td><td class='num' data-label='Increases'>{c}</td></tr>" for m, (a, b, c) in sorted(by_m.items(), reverse=True))
    biggest = sorted(downs, key=lambda i: i["change"])[:25]
    latest = sorted(downs, key=lambda i: i["submitted"], reverse=True)[:60]
    body = f"""<div class='prose'>
<p class='lead'>Japanese companies have long held shares in their business partners, banks and customers. These cross-shareholdings (政策保有株式) are being reduced
under the Corporate Governance Code and pressure from investors. When such a holder owns 5% or more, every cut of one point or more shows up in a large shareholding report.
This page tracks those sales from the filings.</p>
<p>A filing is counted here when its stated purpose is a strategic or business-relationship holding, a long-term stable shareholding, or a capital or business alliance, the filer is a company (not an individual), and the stake fell.
Holdings below 5% are not reported, so this shows only the larger blocks.</p></div>
<div class='stats'><div class='stat'><b>{len(downs)}</b><span>cuts by strategic holders</span></div><div class='stat'><b>{len(exits)}</b><span>fell below 5%</span></div>
<div class='stat'><b>{len(ups)}</b><span>increases</span></div><div class='stat'><b>{len({i['code'] for i in downs})}</b><span>companies affected</span></div>
<div class='stat'><b>{len({i['filer'] for i in downs})}</b><span>selling holders</span></div></div>
<p class='legend'>Last 12 months of filings tracked here ({cut} to {newest}). Amendments excluded.</p>
""" + ((f"<h2>By month</h2><div class='tbl'><table class='data'><thead><tr><th>Month</th><th class='num'>Cuts</th><th class='num'>Fell below 5%</th>"
         f"<th class='num'>Increases</th></tr></thead><tbody>{mt}</tbody></table></div>") if mt else "") \
      + (("<h2>Largest reductions</h2>" + rows(biggest, with_company=True)) if biggest else "") \
      + (("<h2>Latest sales by strategic holders</h2>" + rows(latest, with_company=True)) if latest else "<p>No sales by strategic holders in the filings tracked so far.</p>")
    qas = [("What is cross-shareholding in Japan?",
            "Cross-shareholdings (政策保有株式) are shares a company holds in business partners, banks or customers to support the relationship rather than for investment return. Japan's Corporate Governance Code asks companies to explain and reduce them."),
           ("How can I track cross-shareholding sales?",
            "Sales of blocks of 5% or more appear in large shareholding reports. This page lists filings by strategic and business-relationship holders whose stake fell, updated every week. Smaller sales appear only in annual reports."),
           ("Does a sale by a strategic holder mean the shares were sold on the market?",
            "Not necessarily. The shares may be sold on the market, through an offering, back to the company, or to another investor. Check the original filing and the company's announcements.")]
    return body, qas



def _a(site, path, text):
    return f"<a href='{site}/{path}'>{html.escape(text)}</a>"


def _faq(qas):
    body = "<h2>Common questions</h2>" + "".join(
        f"<details class='faq'><summary>{html.escape(q)}</summary><p>{a}</p></details>" for q, a in qas)
    import re
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in qas]}
    return body, ld


def _article_ld(site, path, title, desc, modified):
    return {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
            "mainEntityOfPage": f"{site}/{path}", "dateModified": modified, "inLanguage": "en",
            "publisher": {"@type": "Organization", "name": "Japan Ownership Ledger", "url": f"{site}/"},
            "author": {"@type": "Organization", "name": "Japan Ownership Ledger"}}


def _related(site, current):
    li = "".join(f"<li>{_a(site, p, t)}</li>" for p, t, _ in GUIDES if p != current)
    return (f"<h2>More guides</h2><ul class='cols'>{li}<li>{_a(site, 'rankings/', 'Annual rankings of 5% filings')}</li>"
            f"<li>{_a(site, 'downloads.html', 'Download the data (CSV)')}</li></ul>")


def _example(items, site, rows):
    """解説の中に最新の実例を差し込む（ページが毎週新しくなる＝検索エンジンが再訪する理由にもなる）。"""
    ex = [i for i in items if i["ratio"] is not None and not i.get("is_amendment")][:5]
    return ("<h2>Recent examples from this week's filings</h2>" + rows(ex, with_company=True)) if ex else ""


def guide_5pct(site, items, rows):
    body = f"""<div class='prose'>
<p class='lead'>In Japan, anyone who comes to hold more than 5% of a listed company's shares must disclose it publicly within five business days.
These disclosures, called large shareholding reports (大量保有報告書, <i>tairyō hoyū hōkokusho</i>), are the main way to see who is building or selling a stake in a Japanese company.</p>
<h2>The rule in one paragraph</h2>
<p>A holder whose holding ratio in a listed company exceeds 5% files a <b>large shareholding report</b> on EDINET, the Financial Services Agency's disclosure system,
within five business days. After that, every time the ratio moves by <b>one percentage point or more</b> since the last report, the holder files a
<b>change report</b> (変更報告書), again within five business days. Corrections are filed as <b>amendment reports</b> (訂正報告書). Reports stay public on EDINET for five years.</p>
<h2>What counts towards 5%</h2>
<ul>
<li><b>Shares and share equivalents</b>: shares, plus potential shares such as warrants and convertible bonds, held by the filer.</li>
<li><b>Joint holders</b> (共同保有者): people who have agreed to buy, sell or vote together are added up. Some relationships are counted automatically, such as parent and subsidiary companies and spouses.</li>
<li>The ratio is shown in the report as the <b>holding ratio of share certificates</b> (株券等保有割合). Where holders file jointly, the joint total is the figure that matters; that is the figure we show.</li>
</ul>
<h2>The special reporting system for institutions</h2>
<p>Banks, securities firms, insurers, trust companies, asset managers and similar institutional investors can use a <b>special reporting system</b> (特例報告).
Instead of filing within five business days of each event, they report twice a month, within five business days of reference dates they choose
(the second and fourth Mondays, or the 15th and the last day of the month). It cannot be used when the shares are held to make important proposals to management,
and an institution whose holding falls back from above 10% files a change report on the general schedule.
That is why you see large asset managers filing in regular batches.</p>
<h2>Purpose of holding and “important proposals”</h2>
<p>Each report states the <b>purpose of holding</b> (保有目的), for example pure investment, a strategic or business-relationship holding, or investment with the possibility of
making proposals to management. A separate field asks whether the filer intends <b>acts of making important proposals</b> (重要提案行為等), such as proposals on board members,
major asset sales, dividend policy or business restructuring. Activist funds usually say so here, but parent companies and tender offer bidders do too.
See {_a(site, 'guide/activist-investors-in-japan.html', 'activist investors in Japan')}.</p>
<h2>What changed on 1 May 2026</h2>
<p>The 2024 amendments to the Financial Instruments and Exchange Act took effect on 1 May 2026. For large shareholding reports, the main changes are:</p>
<ul>
<li><b>Cash-settled derivatives</b> count when they are held to acquire the underlying shares, to make important proposals or to influence voting.</li>
<li><b>Joint holders</b> were clarified: ad hoc agreements among financial institutions to vote together on specific proposals no longer make them joint holders, while some relationships (for example a company and its representative, or a person who funds another's purchase) are now deemed joint holding.</li>
<li><b>Important proposals</b> were defined more precisely. Proposals to appoint specific directors are included; general engagement such as asking for explanations usually is not.</li>
<li><b>More detail</b> is required on the purpose of holding, important agreements such as collateral, and plans to raise the stake.</li>
</ul>
<p>The same reform lowered the mandatory tender offer threshold to 30% of voting rights and extended it to on-market purchases.</p>
<p class='small muted'>{LAW_NOTE} Sources: <a href='{FSA_FAQ}' rel='nofollow noopener'>FSA, FAQ on the Financial Instruments and Exchange Act (large shareholding reports)</a>;
<a href='https://www.dlapiper.com/en/insights/publications/2026/01/recent-developments-on-tob-rules-and-shareholding-transparency-in-japan' rel='nofollow noopener'>DLA Piper, January 2026</a>.</p>
<h2>How to follow the filings in English</h2>
<p>EDINET publishes a couple of hundred of these reports in a typical week, almost all in Japanese. Japan Ownership Ledger reads every one, extracts the stake, the change and the stated purpose,
and publishes them in English: {_a(site, '', 'the latest filings')}, {_a(site, 'companies.html', 'a page per company')} and {_a(site, 'filers.html', 'a page per filer')}.</p>
</div>"""
    qas = [("What is the 5% rule in Japan?",
            "Anyone who comes to hold more than 5% of a Japanese listed company must file a large shareholding report on EDINET within five business days, and a change report each time the holding moves by one percentage point or more."),
           ("How quickly must a large shareholding report be filed?",
            "Within five business days of the day the holding exceeds 5%. Institutional investors using the special reporting system report twice a month instead, unless they hold the shares to make important proposals."),
           ("Are large shareholding reports available in English?",
            "The official filings are almost all in Japanese. Japan Ownership Ledger publishes English summaries of every filing each week, free."),
           ("Does a 5% filing mean the investor is an activist?",
            "No. Most filings are from asset managers holding for pure investment. Look at the stated purpose and whether the filer says it may make important proposals to management.")]
    return body, qas


GLOSSARY = [
    ("大量保有報告書", "tairyō hoyū hōkokusho", "Large shareholding report", "First report after crossing 5%."),
    ("変更報告書", "henkō hōkokusho", "Change report", "Filed when the stake moves 1 point or more, or key details change."),
    ("訂正報告書", "teisei hōkokusho", "Amendment report", "Corrects an earlier report."),
    ("特例報告", "tokurei hōkoku", "Special (exceptional) reporting", "Twice-monthly regime for institutional investors."),
    ("発行者の名称", "hakkōsha no meishō", "Name of issuer", "The listed company whose shares are held."),
    ("証券コード", "shōken kōdo", "Securities code", "Four-digit code on the Tokyo Stock Exchange (shown with a trailing 0 in XBRL)."),
    ("提出者", "teishutsusha", "Filer", "The holder submitting the report."),
    ("共同保有者", "kyōdō hoyūsha", "Joint holder", "Holders counted together with the filer."),
    ("株券等保有割合", "kabuken-tō hoyū wariai", "Holding ratio of share certificates", "The stake, in percent, including potential shares."),
    ("直前の報告書に記載された株券等保有割合", "", "Holding ratio in the previous report", "Used to compute the change."),
    ("発行済株式等総数", "hakkōzumi kabushiki-tō sōsū", "Total number of issued shares", "Denominator of the holding ratio."),
    ("保有目的", "hoyū mokuteki", "Purpose of holding", "Stated reason, e.g. pure investment or strategic holding."),
    ("純投資", "jun tōshi", "Pure investment", "Holding for investment returns only."),
    ("政策投資", "seisaku tōshi", "Strategic (policy) investment", "Often a business-relationship or cross-shareholding."),
    ("重要提案行為等", "jūyō teian kōi-tō", "Acts of making important proposals", "The filer may propose changes to management, the board, capital policy, etc."),
    ("担保契約等重要な契約", "", "Important agreements such as collateral", "Pledges, lending and similar arrangements over the shares."),
    ("取得資金", "shutoku shikin", "Funds used for acquisition", "Own funds or borrowings used to buy the shares."),
    ("短期大量譲渡", "tanki tairyō jōto", "Short-term large-scale transfer", "Selling a large block soon after reporting; extra disclosure applies."),
]


def guide_read(site, items, rows):
    g = "".join(f"<tr><td lang='ja' data-label='Japanese'>{html.escape(j)}</td><td data-label='Reading' class='muted'>{html.escape(r)}</td>"
                f"<td class='lead-cell' data-label='English'>{html.escape(e)}</td><td data-label='Meaning'>{html.escape(m)}</td></tr>" for j, r, e, m in GLOSSARY)
    body = f"""<div class='prose'>
<p class='lead'>A Japanese large shareholding report has a fixed structure. Once you know where the stake, the change and the purpose sit, you can read any filing in a minute, even without Japanese.</p>
<h2>The parts of a report</h2>
<ol>
<li><b>Cover page</b> (表紙): the filer, the date, and whether it is a first report, a change report or an amendment.</li>
<li><b>Part 1, issuer information</b> (発行者に関する事項): the company name and securities code.</li>
<li><b>Part 2, filer information</b> (提出者に関する事項): who the filer is, its <b>purpose of holding</b>, any <b>important proposals</b>, the shares held, the acquisition history over the last 60 days, important agreements such as collateral, and the funds used.</li>
<li><b>Joint holders</b> (共同保有者): the same items for each joint holder, then a <b>summary</b> (提出者及び共同保有者に関する総括表) with the combined holding ratio.</li>
</ol>
<h2>The three figures to read first</h2>
<ul>
<li><b>Holding ratio</b> (株券等保有割合): the current stake. With joint holders, read the combined figure in the summary table.</li>
<li><b>Ratio in the previous report</b> (直前の報告書に記載された株券等保有割合): the change is the difference between the two.</li>
<li><b>Purpose of holding</b> (保有目的) and <b>important proposals</b> (重要提案行為等): what the filer says it intends to do.</li>
</ul>
<p>Japan Ownership Ledger extracts these fields from the structured data attached to each filing and shows them on {_a(site, 'companies.html', 'each company page')}, with a link to the original on EDINET.</p>
</div>
<h2>Glossary: Japanese terms in 5% filings</h2>
<div class='tbl'><table class='data'><thead><tr><th>Japanese</th><th>Reading</th><th>English</th><th>Meaning</th></tr></thead><tbody>{g}</tbody></table></div>
<p class='small muted'>{LAW_NOTE}</p>"""
    qas = [("What is 大量保有報告書 in English?", "It is a large shareholding report, the filing required under Japan's 5% rule when a holder's stake in a listed company exceeds 5%."),
           ("What is the difference between 大量保有報告書 and 変更報告書?",
            "大量保有報告書 is the first report after crossing 5%. 変更報告書 is a change report, filed when the holding moves by one percentage point or more, or when important details change."),
           ("What does 重要提案行為等 mean?",
            "Acts of making important proposals: the filer may propose matters such as board appointments, major asset sales, dividend policy or restructuring to the company's management.")]
    return body, qas


def guide_find(site, items, rows, n_companies):
    body = f"""<div class='prose'>
<p class='lead'>Japanese companies do not publish a full shareholder register, but there are three public, free sources that together show who owns most of a listed company.</p>
<h2>1. Large shareholding reports (5% and above)</h2>
<p>Anyone holding more than 5% must file a large shareholding report, and update it at every 1-point move. This is the most up-to-date source: filings appear within days of a trade.
The originals are on <a href='{EDINET}' rel='nofollow noopener'>EDINET</a> in Japanese. In English, use {_a(site, 'companies.html', f'our company pages ({n_companies:,} companies so far)')}:
search by English name or the four-digit securities code, and each page lists every 5% holder in the latest reports, with a chart of stakes over time.</p>
<h2>2. The annual report's “major shareholders” table</h2>
<p>Each annual securities report (有価証券報告書) lists the ten largest shareholders as of the fiscal year end (大株主の状況). It is complete for the top ten but up to a year old,
and custodian banks often appear instead of the real investors. Many companies publish an English version of this table in their integrated report or investor relations pages.</p>
<h2>3. The company's own disclosures</h2>
<p>Companies announce changes in major shareholders (主要株主の異動) and parent companies through the Tokyo Stock Exchange's timely disclosure system, and some publish shareholder breakdowns by type
(financial institutions, foreign investors, individuals) in their annual reports.</p>
<h2>Which source to use</h2>
<div class='tbl'><table class='data'><thead><tr><th>Question</th><th>Best source</th></tr></thead><tbody>
<tr><td class='lead-cell' data-label='Question'>Who has bought or sold a big stake recently?</td><td data-label='Best source'>Large shareholding reports ({_a(site, '', 'latest filings')})</td></tr>
<tr><td class='lead-cell' data-label='Question'>Is an activist involved?</td><td data-label='Best source'>Purpose of holding in the 5% filings ({_a(site, 'proposals.html', 'proposals list')})</td></tr>
<tr><td class='lead-cell' data-label='Question'>Who are the top ten holders?</td><td data-label='Best source'>Annual securities report, major shareholders table</td></tr>
<tr><td class='lead-cell' data-label='Question'>What else does a fund own in Japan?</td><td data-label='Best source'>{_a(site, 'filers.html', 'Filer pages')} (every company the fund reported on)</td></tr>
</tbody></table></div>
<p>Holders below 5% do not have to file, so no public source shows every shareholder.</p>
</div>"""
    qas = [("How can I see who owns a Japanese company?",
            "Check the large shareholding reports (for holders above 5%) and the major shareholders table in the annual securities report. Japan Ownership Ledger shows the 5% holders of each company in English."),
           ("Is there an English version of EDINET?",
            "EDINET has an English interface, but most large shareholding reports themselves are written in Japanese. This site translates the key fields."),
           ("Can I find shareholders below 5%?", "Generally no. Only the top ten shareholders in the annual report and holders above 5% are disclosed.")]
    return body, qas


def guide_activists(site, items, rows, filer_link):
    flagged = [i for i in items if i["activist_flag"]]
    newest = max((i["submitted"][:10] for i in items), default="")
    cut = (dt.date.fromisoformat(newest) - dt.timedelta(days=365)).isoformat() if newest else ""
    recent = [i for i in flagged if i["submitted"][:10] >= cut]
    by = defaultdict(dict)
    for i in sorted(recent, key=lambda i: i["submitted"]):
        by[i["filer"]][i["code"]] = i
    top = sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:30]
    t = "".join(f"<tr><td class='lead-cell' data-label='Filer'>{filer_link({'filer': f})}</td><td class='num' data-label='Companies'>{len(cos)}</td>"
                f"<td data-label='Companies'>" + ", ".join(f"<a href='{site}/company/{i['code']}.html'>{html.escape(i['issuer'])}</a> {'' if i['ratio'] is None else '%.2f%%' % i['ratio']}"
                                                          for i in sorted(cos.values(), key=lambda i: -(i['ratio'] or 0))[:5]) + "</td></tr>"
                for f, cos in top)
    table = ("<h2>Filers that disclosed possible proposals, last 12 months</h2><div class='tbl'><table class='data'><thead><tr><th>Filer</th><th class='num'>Companies</th>"
             f"<th>Largest reported stakes</th></tr></thead><tbody>{t}</tbody></table></div>"
             f"<p class='legend'>{len(recent)} filings from {len(by)} filers between {cut} and {newest}, from the filings tracked here. Parent companies and tender offer bidders are included because they make the same disclosure.</p>") if top else ""
    body = f"""<div class='prose'>
<p class='lead'>Activist investors in Japan rarely announce themselves in a press release first. The earliest public sign is usually a large shareholding report in which the filer states
that it may make important proposals to management. This page lists those filers from the filings tracked by Japan Ownership Ledger, and explains how to read the disclosure.</p>
<h2>How to spot an activist position</h2>
<ul>
<li><b>Purpose of holding</b> (保有目的) mentions “important proposals” (重要提案行為), advice to management, or dialogue aimed at improving corporate value.</li>
<li>The <b>important proposals</b> field (重要提案行為等) is filled in rather than “none”.</li>
<li>Repeated <b>change reports</b> show the stake rising in steps, often by just over one point each time.</li>
</ul>
<p>Since 1 May 2026, filers must give more detail about planned proposals and about plans to raise their stake, so recent filings say more than older ones.
The same disclosure is also made by parent companies and tender offer bidders, so check the filer before drawing conclusions. More on the rules: {_a(site, 'guide/japan-5-percent-rule.html', "Japan's 5% rule explained")}.</p>
</div>{table}
<p>{_a(site, 'proposals.html', 'See every filing with the proposals flag →')}</p>"""
    qas = [("Who are the activist investors in Japan?",
            "There is no official list. A practical signal is a large shareholding report stating that the filer may make important proposals to management; this page lists those filers from recent filings."),
           ("What is 重要提案行為?",
            "An act of making important proposals: proposing matters such as board appointments, major asset sales, dividend policy or restructuring to a company's management. Filers must disclose this intent in their 5% reports."),
           ("Does the proposals flag mean a campaign is under way?",
            "No. It means the filer reserves the right to make proposals. Many filers state it without a public campaign, and parent companies and bidders state it too.")]
    return body, qas


def rankings(site, items, write, rows, filer_link, stats):
    """年ごとのランキング（rankings/YYYY.html）と一覧（rankings/index.html）。"""
    urls = []
    by_year = defaultdict(list)
    for i in items:
        by_year[i["submitted"][:4]].append(i)
    years = sorted(by_year, reverse=True)
    for y in years:
        v = [i for i in by_year[y] if not i.get("is_amendment")]
        if not v:
            continue
        span = f"{min(i['submitted'][:10] for i in v)} to {max(i['submitted'][:10] for i in v)}"
        news = sorted((i for i in v if i["change"] is None and i["ratio"] is not None), key=lambda i: -i["ratio"])[:25]
        ups = sorted((i for i in v if (i["change"] or 0) > 0), key=lambda i: -i["change"])[:25]
        cnt, cos = defaultdict(int), defaultdict(set)
        for i in v:
            if i["filer"] == "Filer name not provided":
                continue
            cnt[i["filer"]] += 1
            cos[i["filer"]].add(i["code"])
        active = sorted(cos.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:25]
        per_co = defaultdict(set)
        names = {}
        for i in v:
            per_co[i["code"]].add(i["filer"])
            names[i["code"]] = i["issuer"]
        crowded = sorted(per_co.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:25]
        act = "".join(f"<tr><td class='lead-cell' data-label='Filer'>{filer_link({'filer': f})}</td><td class='num' data-label='Companies'>{len(c)}</td>"
                      f"<td class='num' data-label='Filings'>{cnt[f]}</td></tr>" for f, c in active)
        crw = "".join(f"<tr><td class='lead-cell' data-label='Company'><a href='{site}/company/{c}.html'>{html.escape(names[c])}</a> <span class='muted'>{c}</span></td>"
                      f"<td class='num' data-label='Filers'>{len(f)}</td></tr>" for c, f in crowded)
        partial = y == years[0]
        body = (f"<p class='lead'>Rankings of Japan's large shareholding reports filed in {y}"
                + (" so far" if partial else "") + f" ({len(v):,} reports, {span}), from the filings tracked by Japan Ownership Ledger."
                + (" Updated every week." if partial else "") + "</p>" + stats(v)
                + (("<h2>Largest new 5%+ positions</h2>" + rows(news, with_company=True)) if news else "")
                + layout.subscribe_box(site, "rankings")
                + (("<h2>Biggest stake increases</h2>" + rows(ups, with_company=True)) if ups else "")
                + (("<h2>Most active filers</h2><div class='tbl'><table class='data'><thead><tr><th>Filer</th><th class='num'>Companies</th><th class='num'>Filings</th></tr></thead>"
                    f"<tbody>{act}</tbody></table></div>") if act else "")
                + (("<h2>Companies with the most 5% filers</h2><div class='tbl'><table class='data'><thead><tr><th>Company</th><th class='num'>Filers</th></tr></thead>"
                    f"<tbody>{crw}</tbody></table></div>") if crw else "")
                + "<p class='legend'>Amendment reports are excluded. Stakes are as reported by the filer. Rankings describe filings and are not recommendations.</p>"
                + "<p>" + " · ".join(_a(site, f"rankings/{o}.html", o) for o in years if o != y) + "</p>")
        title = f"Japan 5% filings in {y}: largest new stakes and most active investors"
        write(f"rankings/{y}.html", title,
              f"Rankings of Japanese large shareholding (5% rule) reports in {y}: largest new 5%+ positions, biggest increases, most active filers and most-held companies, in English.",
              body, crumbs=[("rankings/", "Rankings"), (None, y)])
        urls.append((f"{site}/rankings/{y}.html", max(i["submitted"][:10] for i in v)))
    li = "".join(f"<li>{_a(site, f'rankings/{y}.html', f'{y}')} <span class='muted'>· {len(by_year[y]):,} reports</span></li>" for y in years)
    write("rankings/", "Rankings of Japan's 5% shareholding filings by year",
          "Yearly rankings of Japanese large shareholding reports: largest new stakes, biggest increases, most active investors and most-held companies.",
          f"<p class='lead'>Yearly rankings built from every large shareholding report tracked by Japan Ownership Ledger.</p><ul class='cols'>{li}</ul>"
          + layout.subscribe_box(site, "rankings"), crumbs=[(None, "Rankings")])
    urls.append((f"{site}/rankings/", max((i["submitted"][:10] for i in items), default=None)))
    return urls


CSV_FIELDS = ["submitted", "code", "issuer", "issuer_ja", "filer", "ratio", "ratio_prev", "change", "purpose", "proposals_flag", "amendment", "doc_id", "url"]


def downloads(site, out, items, write):
    """全件のCSV（研究者・記者が使える＝引用・被リンクの材料）。個人の提出者名も公開情報だが、ここでも報告書の記載のままに限る。"""
    os.makedirs(f"{out}/downloads", exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_FIELDS)
    for i in sorted(items, key=lambda i: i["submitted"], reverse=True):
        w.writerow([i["submitted"], i["code"], i["issuer"], i.get("issuer_ja") or "", i["filer"],
                    "" if i["ratio"] is None else i["ratio"], "" if i.get("ratio_prev") is None else i["ratio_prev"],
                    "" if i["change"] is None else i["change"], i["purpose"], int(bool(i["activist_flag"])),
                    int(bool(i.get("is_amendment"))), i["doc_id"], i["url"]])
    open(f"{out}/downloads/japan-5pct-filings.csv", "w", encoding="utf-8").write(buf.getvalue())
    newest = max((i["submitted"][:10] for i in items), default="")
    cols = "".join(f"<li><code>{c}</code></li>" for c in CSV_FIELDS)
    write("downloads.html", "Download Japan's 5% shareholding filings as CSV",
          "Free CSV download of Japanese large shareholding reports (5% rule) in English: issuer, filer, holding ratio, change, purpose and proposals flag.",
          f"<div class='prose'><p class='lead'>Every large shareholding report tracked by Japan Ownership Ledger, in one CSV file ({len(items):,} rows, data through {newest}). Updated every weekday.</p>"
          f"<p><a class='btn' href='{site}/downloads/japan-5pct-filings.csv' download>Download CSV</a></p>"
          f"<h2>Columns</h2><ul class='cols'>{cols}</ul>"
          "<p><code>ratio</code>, <code>ratio_prev</code> and <code>change</code> are in percent / percentage points. <code>change</code> is empty for a first report (new 5%+ position). "
          "<code>proposals_flag</code> is 1 when the filer states it may make important proposals to management.</p>"
          "<h2>Licence and attribution</h2><p>Source: EDINET (Financial Services Agency of Japan), used under the Public Data License 1.0. "
          "Translated, summarised and edited by Japan Ownership Ledger; this is not the original government data. If you use the data, please cite "
          f"“Japan Ownership Ledger ({site}/), based on EDINET” and link to this page. Figures are as reported by filers; check the original filing via the <code>url</code> column.</p></div>"
          + layout.subscribe_box(site, "downloads"), crumbs=[(None, "Download data")])
    return [(f"{site}/downloads.html", newest)]


def build(site, out, items, write, rows, filer_link, stats, n_companies):
    """sitegen.build() から呼ばれる。追加したURLの一覧（sitemap用）を返す。"""
    os.makedirs(f"{out}/guide", exist_ok=True)
    os.makedirs(f"{out}/rankings", exist_ok=True)
    items = sorted(items, key=lambda i: i["submitted"], reverse=True)
    newest = items[0]["submitted"][:10] if items else dt.date.today().isoformat()
    urls = []
    makers = {
        GUIDES[0][0]: lambda: guide_5pct(site, items, rows),
        GUIDES[1][0]: lambda: guide_read(site, items, rows),
        GUIDES[2][0]: lambda: guide_find(site, items, rows, n_companies),
        GUIDES[3][0]: lambda: guide_activists(site, items, rows, filer_link),
        GUIDES[4][0]: lambda: guide_cross(site, items, rows),
    }
    for path, title, desc in GUIDES:
        body, qas = makers[path]()
        faq, faq_ld = _faq(qas)
        ex = _example(items, site, rows) if path in (GUIDES[0][0], GUIDES[1][0]) else ""
        write(path, title, desc, body + layout.subscribe_box(site, "guide") + ex + faq + _related(site, path),
              crumbs=[("guide/", "Guides"), (None, title.split(":")[0])],
              jsonld=[_article_ld(site, path, title, desc, newest), faq_ld], og_type="article")
        urls.append((f"{site}/{path}", newest))
    li = "".join(f"<div><h3>{_a(site, p, t)}</h3><p>{html.escape(d)}</p></div>" for p, t, d in GUIDES)
    write("guide/", "Guides to Japan's 5% shareholding filings",
          "Plain-English guides to Japan's large shareholding reports: the 5% rule, how to read a filing, finding major shareholders and activist investors.",
          f"<p class='lead'>Plain-English guides for investors, analysts and journalists who follow ownership of Japanese listed companies.</p><div class='pillars two'>{li}</div>"
          f"<p>{_a(site, 'rankings/', 'Annual rankings')} · {_a(site, 'downloads.html', 'Download the data (CSV)')}</p>"
          + layout.subscribe_box(site, "guide"), crumbs=[(None, "Guides")])
    urls.append((f"{site}/guide/", newest))
    urls += rankings(site, items, write, rows, filer_link, stats)
    urls += downloads(site, out, items, write)
    return urls
