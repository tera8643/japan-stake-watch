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
import timeline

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
     "Tracking Japanese cross-shareholdings being sold: 5% filings by strategic and business-relationship holders that cut or exit their stakes, updated every business day."),
    ("guide/japan-tender-offer-rules.html", "Japan's tender offer (TOB) rules explained: the 30% threshold from May 2026",
     "When a tender offer is mandatory in Japan, how long it runs, what the target company must file, and what changed on 1 May 2026, with the latest offers filed on EDINET."),
    ("guide/edinet-api-large-shareholding-reports.html", "EDINET API: download Japan's large shareholding reports (Python example)",
     "How to collect Japan's 5% filings from the EDINET API v2: the API key, the daily document list, docTypeCode 350 and 360, the CSV format, the element IDs to read and the mistakes to avoid."),
]

FSA_TOB_FAQ = "https://www.fsa.go.jp/en/laws_regulations/faq_on_fiea/section04.html"
DLA_2026 = "https://www.dlapiper.com/en/insights/publications/2026/01/recent-developments-on-tob-rules-and-shareholding-transparency-in-japan"
MONDAQ_TOB = "https://www.mondaq.com/shareholders/1729696/amendment-of-japans-tender-offer-regulations"
BAKER_TIMELINE = "https://resourcehub.bakermckenzie.com/en/resources/global-public-ma-guide/asia-pacific/japan/topics/timeline"
EDINET_API_DOCS = "https://disclosure2dl.edinet-fsa.go.jp/guide/static/disclosure/WZEK0110.html"
EDINET_CODELIST = "https://disclosure2dl.edinet-fsa.go.jp/searchdocument/codelist/Edinetcode.zip"
REPO = "https://github.com/tera8643/japan-stake-watch"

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
            "Sales of blocks of 5% or more appear in large shareholding reports. This page lists filings by strategic and business-relationship holders whose stake fell, updated every business day. Smaller sales appear only in annual reports."),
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
<p>The same reform lowered the mandatory tender offer threshold to 30% of voting rights and extended it to on-market purchases:
see {_a(site, 'guide/japan-tender-offer-rules.html', "Japan's tender offer rules explained")}.</p>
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
    for i in sorted(recent, key=timeline.seq):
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


TOB_DOCS = [
    ("公開買付開始公告", "kōkai kaitsuke kaishi kōkoku", "Public notice of commencement", "Published by the bidder on the first day of the offer."),
    ("公開買付届出書", "kōkai kaitsuke todokedesho", "Tender offer registration statement", "Filed by the bidder on EDINET on the first day: price, period, maximum and minimum, purpose, financing."),
    ("意見表明報告書", "iken hyōmei hōkokusho", "Position statement", "The target's board opinion (support, oppose or neutral), within 10 business days."),
    ("対質問回答報告書", "tai shitsumon kaitō hōkokusho", "Response to questions", "The bidder's answers to questions raised in the position statement."),
    ("訂正公開買付届出書", "teisei kōkai kaitsuke todokedesho", "Amended registration statement", "Changes to the terms, such as a higher price or a longer period."),
    ("公開買付撤回届出書", "kōkai kaitsuke tekkai todokedesho", "Withdrawal notice", "The offer is withdrawn (allowed only in limited cases)."),
    ("公開買付報告書", "kōkai kaitsuke hōkokusho", "Tender offer report", "The result: shares tendered and bought, filed after the period ends."),
]


def guide_tob(site, items, rows, tob):
    """公開買付の仕組み（2026年5月の改正後）。最新の実例は data/tob/ から差し込む。"""
    d = "".join(f"<tr><td lang='ja' data-label='Japanese'>{html.escape(j)}</td><td data-label='Reading' class='muted'>{html.escape(r)}</td>"
                f"<td class='lead-cell' data-label='English'>{html.escape(e)}</td><td data-label='What it is'>{html.escape(m)}</td></tr>" for j, r, e, m in TOB_DOCS)
    live = ""
    if tob and tob.get("table"):
        live = (f"<h2>Latest tender offers filed on EDINET</h2><p>{tob['n']:,} tender offers filed since {tob['since']} are on record here, "
                f"{tob['n_self']:,} of them self-tenders and {tob['n_withdrawn']:,} withdrawn. The most recent offers by outside bidders:</p>"
                + tob["table"] + f"<p>{_a(site, 'tender-offers.html', 'All tender offers, updated every business day →')}</p>")
    body = f"""<div class='prose'>
<p class='lead'>A tender offer (公開買付, <i>kōkai kaitsuke</i>, usually called a TOB in Japan) is a public offer to buy a company's shares from all shareholders
at a fixed price for a fixed period. In Japan it is the required route for buying a large block of a listed company, and since 1 May 2026 the threshold is 30% of voting rights.</p>
<h2>When a tender offer is required</h2>
<p>From 1 May 2026, a purchase that would take the buyer, together with its special related parties, above <b>30% of the voting rights</b> must be made through a tender offer.
The rule now covers purchases on the exchange as well as off-market purchases. Before the change the threshold was one third, and ordinary purchases on the exchange were outside it.</p>
<ul>
<li>The old “rapid acquisition” rule, which combined market and off-market purchases made within three months, was abolished because the 30% rule now covers both.</li>
<li>A small exception applies: a purchase that raises the stake by less than 0.5 point does not trigger the rule if the buyer made no other purchases in the previous six months and other conditions are met.</li>
<li>Below 30%, a buyer can build a stake on the market, but it must file a large shareholding report above 5% and a change report at each move of one point or more.
See {_a(site, 'guide/japan-5-percent-rule.html', "Japan's 5% rule explained")}.</li>
</ul>
<h2>How a tender offer runs</h2>
<ol>
<li>On the first day the bidder publishes a <b>public notice</b> and files a <b>tender offer registration statement</b> on EDINET with the price, the period, any maximum or minimum number of shares, the purpose and the financing.</li>
<li>The offer stays open for <b>20 to 60 business days</b>.</li>
<li>The target company files a <b>position statement</b> within 10 business days, saying whether its board supports the offer. If the period is shorter than 30 business days, the target can ask for it to be extended to 30.
In an agreed deal the statement is usually filed on the same day as the offer.</li>
<li>The bidder announces the result on the day after the period ends and files a <b>tender offer report</b>. Settlement is usually within five business days.</li>
</ol>
<p>A bidder can set a maximum and buy only part of the shares tendered, except where it would hold <b>two thirds or more</b> of the voting rights after the offer:
then it must accept all shares tendered. Offers aimed at taking a company private usually set a minimum (often two thirds, so that the remaining shares can be bought out by a shareholders' resolution) and no maximum.
The thresholds that matter after an offer, from one third to 90%, are explained in {_a(site, 'start/#ladder', 'the ownership ladder')}.</p>
<h2>Self-tenders</h2>
<p>A company can also buy back its own shares by tender offer (自己株式の公開買付). This is often how a company takes back a block from a strategic holder that is selling a cross-shareholding,
at a price at or below the market. On this site these are labelled self-tenders. More on these sales: {_a(site, 'guide/cross-shareholding-unwinding-japan.html', 'cross-shareholding unwinding in Japan')}.</p>
<h2>What changed on 1 May 2026</h2>
<ul>
<li>Mandatory tender offer threshold lowered from one third to <b>30%</b> of voting rights.</li>
<li>The rule extended to <b>purchases on the exchange</b>.</li>
<li>The three-month rapid acquisition rule abolished.</li>
<li>New flexibility in some cases, for example in how withdrawal and price reductions work, set out in the implementing orders published in July 2025.</li>
<li>Large shareholding reports changed on the same date: cash-settled derivatives can count towards the 5%, and the definition of joint holders was clarified.</li>
</ul>
<h2>Tender offer documents: Japanese and English</h2>
</div>
<div class='tbl'><table class='data'><thead><tr><th>Japanese</th><th>Reading</th><th>English</th><th>What it is</th></tr></thead><tbody>{d}</tbody></table></div>
{live}
<p class='small muted'>{LAW_NOTE} Sources: <a href='{FSA_TOB_FAQ}' rel='nofollow noopener'>FSA, FAQ on the Financial Instruments and Exchange Act (tender offer regulation)</a>;
<a href='{DLA_2026}' rel='nofollow noopener'>DLA Piper, January 2026</a>; <a href='{MONDAQ_TOB}' rel='nofollow noopener'>Amendment of Japan's tender offer regulations (Mondaq)</a>;
<a href='{BAKER_TIMELINE}' rel='nofollow noopener'>Baker McKenzie, Japan public M&amp;A timeline</a>.</p>"""
    qas = [("What is a TOB in Japan?",
            "TOB stands for take-over bid. It is the Japanese name for a tender offer: a public offer to buy shares from all shareholders at a fixed price for a fixed period, filed on EDINET."),
           ("What is the mandatory tender offer threshold in Japan?",
            "Since 1 May 2026, a purchase that would take the buyer above 30% of the voting rights must be made by tender offer, on or off the exchange. Before that date the threshold was one third and did not apply to ordinary purchases on the exchange."),
           ("How long does a tender offer last in Japan?",
            "Between 20 and 60 business days. The target company can ask for an offer shorter than 30 business days to be extended to 30."),
           ("Can a bidder buy only part of the shares in a Japanese tender offer?",
            "Yes, a bidder can set a maximum, unless it would hold two thirds or more of the voting rights after the offer. In that case it must buy all shares tendered.")]
    return body, qas


API_FIELDS = [
    ("jplvh_cor:NameOfIssuer", "発行者の名称", "Name of the issuer (the listed company)"),
    ("jplvh_cor:SecurityCodeOfIssuer", "発行者の証券コード", "The issuer's securities code"),
    ("…:FilerNameInEnglishDEI", "提出者名（英語表記）", "The filer's English name, when the filer gives one"),
    ("jplvh_cor:IndividualOrCorporation", "個人・法人の別", "Whether the filer is an individual or a corporation"),
    ("jplvh_cor:HoldingRatioOfShareCertificatesEtc", "株券等保有割合", "Holding ratio, as a fraction (0.0690 means 6.90%)"),
    ("jplvh_cor:HoldingRatioOfShareCertificatesEtcPerLastReport", "直前の報告書に記載された株券等保有割合", "Holding ratio in the previous report (empty in a first report)"),
    ("jplvh_cor:PurposeOfHolding", "保有目的", "Purpose of holding, free text in Japanese"),
    ("jplvh_cor:ActOfMakingImportantProposalEtc", "重要提案行為等", "Whether the filer may make important proposals to management"),
    ("jplvh_cor:ReasonForFilingChangeReportCoverPage", "変更報告書提出事由", "Why a change report was filed"),
]

API_EXAMPLE = r"""import csv, io, json, urllib.parse, urllib.request, zipfile

API = "https://api.edinet-fsa.go.jp/api/v2"
KEY = "your-subscription-key"

def get(path, **params):
    q = urllib.parse.urlencode({**params, "Subscription-Key": KEY})
    with urllib.request.urlopen(f"{API}/{path}?{q}", timeout=60) as r:
        return r.read()

# 1. the day's documents, keep large shareholding reports (350) and amendments (360)
docs = json.loads(get("documents.json", date="2026-12-18", type=2))["results"]
docs = [d for d in docs if d["docTypeCode"] in ("350", "360")
        and d["withdrawalStatus"] == "0" and d["csvFlag"] == "1"]

# 2. one filing as CSV: a zip of tab-separated UTF-16 files
blob = get(f"documents/{docs[0]['docID']}", type=5)
rows = []
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    for name in z.namelist():
        if name.endswith(".csv"):
            rows += csv.DictReader(io.StringIO(z.read(name).decode("utf-16")), delimiter="\t")

# 3. read fields by exact element ID; with joint holders the total is the row whose context names no holder
def values(element):
    return [r["値"] for r in rows if r["要素ID"] == element]

issuer = values("jplvh_cor:NameOfIssuer")
code = values("jplvh_cor:SecurityCodeOfIssuer")
ratios = [r for r in rows if r["要素ID"] == "jplvh_cor:HoldingRatioOfShareCertificatesEtc"
          and r["値"].strip() not in ("", "－")]
total = [r for r in ratios if not r["コンテキストID"].endswith("Member")] or ratios
ratio = float(total[0]["値"])
print(issuer[0], code[0], f"{ratio * 100:.2f}%")"""


def guide_api(site, items, rows):
    """EDINET API で大量保有報告書を集める方法（開発者・クオンツ向け。このサイトの実装と同じ手順）。"""
    days = defaultdict(int)
    for i in items:
        days[i["submitted"][:10]] += 1
    per_day = sorted(days.values())[len(days) // 2] if days else 0
    f = "".join(f"<tr><td class='lead-cell' data-label='Element ID'><code>{html.escape(e)}</code></td><td lang='ja' data-label='Label'>{html.escape(j)}</td>"
                f"<td data-label='Meaning'>{html.escape(m)}</td></tr>" for e, j, m in API_FIELDS)
    body = f"""<div class='prose'>
<p class='lead'>EDINET, the Financial Services Agency's disclosure system, has a free API that returns every filing, including Japan's large shareholding reports (the “5% rule” filings).
This is the method Japan Ownership Ledger uses to read every report each business day. The full code is open source <a href='{REPO}' rel='noopener'>on GitHub</a>.</p>
<h2>1. Get an API key</h2>
<p>Sign in to EDINET and create an account, confirm it by phone (a text message or an automated call), register your contact details, and the site issues a key,
called the <code>Subscription-Key</code>. There is no charge. The steps and the full specification (Version 2, in Japanese) are on the
<a href='{EDINET_API_DOCS}' rel='nofollow noopener'>EDINET API page</a>. The key goes in the query string of every request.</p>
<h2>2. List the day's documents</h2>
<p><code>GET https://api.edinet-fsa.go.jp/api/v2/documents.json?date=2026-12-18&amp;type=2&amp;Subscription-Key=…</code> returns every document filed that day,
with its metadata, in <code>results</code>. Keep the rows where:</p>
<ul>
<li><code>docTypeCode</code> is <b>350</b> (large shareholding reports, including change reports) or <b>360</b> (amendments to them),</li>
<li><code>withdrawalStatus</code> is <code>"0"</code> (not withdrawn), and</li>
<li><code>csvFlag</code> is <code>"1"</code> (a CSV version exists).</li>
</ul>
<p>In the filings tracked here, the median business day has {per_day} such reports, so one list call and a few dozen downloads a day are enough.
Tender offer documents come in the same list with <code>docTypeCode</code> 240 to 280.</p>
<h2>3. Download each filing as CSV</h2>
<p><code>GET https://api.edinet-fsa.go.jp/api/v2/documents/{{docID}}?type=5&amp;Subscription-Key=…</code> returns a zip of CSV files converted from the XBRL.
The files are tab-separated and encoded in UTF-16. Each row has an element ID (<code>要素ID</code>), a Japanese label (<code>項目名</code>), a context and a value (<code>値</code>).
Other <code>type</code> values return the original XBRL (1), the PDF (2), attachments (3) and English files (4).</p>
<h2>4. Read the fields that matter</h2>
</div>
<div class='tbl'><table class='data'><thead><tr><th>Element ID</th><th>Label</th><th>Meaning</th></tr></thead><tbody>{f}</tbody></table></div>
<div class='prose'>
<h2>Mistakes to avoid</h2>
<ul>
<li><b>Match element IDs exactly.</b> The CSV also carries the filer's own cover data, including <code>SecurityCodeDEI</code>, the filer's own securities code when the filer is itself listed.
Searching labels for “証券コード” picks that up instead of the issuer's code. We made this mistake early on and now match the full element ID.</li>
<li><b>Take the total from the summary row, not the largest value.</b> When there are joint holders, the holding ratio appears once per holder and once as the total, which is the figure that counts for the 5% rule. A single holder's figure can be larger than the total: in one filing here the largest value was 29.96% and the total 23.49%.
Use <code>コンテキストID</code> to tell them apart. Holders end in <code>…LargeVolumeHolder1Member</code> or <code>…JointHolder1Member</code>; the total has no holder. In a first report the total previous ratio is empty, while a joint holder who filed earlier may still show one.</li>
<li><b>A correction can withdraw a report.</b> Some amendments (360) say that the earlier report is withdrawn (取り下げ), often because it was filed under the wrong name. <code>withdrawalStatus</code> stays <code>"0"</code> and the CSV does not say so; the sentence is only in the document itself (<code>type=1</code>). Miss it and the same holding appears twice.</li>
<li><b>Ratios are fractions.</b> <code>0.0690</code> in the CSV is 6.90% in the PDF.</li>
<li><b>First report or change report.</b> Both have <code>docTypeCode</code> 350. A change report fills in the ratio in the previous report; a first report leaves it empty.</li>
<li><b>Classify the purpose from the main sentence.</b> The purpose field is free text, and a trailing note about collateral or lending can mislead a keyword match.</li>
<li><b>English names.</b> The EDINET code list (<a href='{EDINET_CODELIST}' rel='nofollow noopener'>Edinetcode.zip</a>) gives the official English name of each listed company. Many filers give an English name in the filing itself.</li>
</ul>
<h2>A minimal Python example</h2>
</div>
<pre class='code'><code>{html.escape(API_EXAMPLE)}</code></pre>
<div class='prose'>
<h2>If you only need the data</h2>
<p>Every report tracked here is available as one CSV file in English, updated every weekday: {_a(site, 'downloads.html', 'download the data')}.
The code that produces it, including the checks that hold back inconsistent filings, is in the <a href='{REPO}' rel='noopener'>public repository</a>,
and we publish {_a(site, 'accuracy.html', 'how a random sample compared with the originals')}.</p>
<p class='small muted'>EDINET data is provided by the Financial Services Agency of Japan under the Public Data License 1.0; if you publish data derived from it, state the source and that it has been edited.
API details as of December 2026; check the official specification for changes.</p>
</div>"""
    qas = [("Is the EDINET API free?", "Yes. You need to register for an API key (Subscription-Key), which is free."),
           ("What is the docTypeCode for large shareholding reports?",
            "350 for large shareholding reports, including change reports, and 360 for amendments. Tender offer documents use 240 to 280."),
           ("Does EDINET have an English API?",
            "The API is the same for everyone and its element IDs are in English, but most large shareholding reports are written in Japanese. The official English names of listed companies are in the EDINET code list.")]
    return body, qas


def _starts_late(years: list[str], y: str, v: list[dict]) -> bool:
    """もう終わった年なのに、記録がその年の途中から始まっているか。"""
    return y != years[0] and min(i["submitted"] for i in v)[5:7] != "01"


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
        late = _starts_late(years, y, v)  # 記録が年の途中から始まっている年（2024年は最後の1週間だけ）
        body = (f"<p class='lead'>Rankings of Japan's large shareholding reports filed in {y}"
                + (" so far" if partial else "") + f" ({len(v):,} reports, {span}), from the filings tracked by Japan Ownership Ledger."
                + (" Updated every business day." if partial else "")
                + (f" Our records begin on {span[:10]}, so this is not a ranking of the whole year." if late else "") + "</p>" + stats(v)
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
              body, crumbs=[("rankings/", "Rankings"), (None, y)], robots="noindex,follow" if late else "")
        if not late:
            urls.append((f"{site}/rankings/{y}.html", max(i["submitted"][:10] for i in v)))
    li = "".join(f"<li>{_a(site, f'rankings/{y}.html', f'{y}')} <span class='muted'>· {sum(not i.get('is_amendment') for i in by_year[y]):,} reports"
                 + (f", from {min(i['submitted'][:10] for i in by_year[y])} only" if _starts_late(years, y, by_year[y]) else "") + "</span></li>" for y in years)
    write("rankings/", "Rankings of Japan's 5% shareholding filings by year",
          "Yearly rankings of Japanese large shareholding reports: largest new stakes, biggest increases, most active investors and most-held companies.",
          f"<p class='lead'>Yearly rankings built from every large shareholding report tracked by Japan Ownership Ledger.</p><ul class='cols'>{li}</ul>"
          + layout.subscribe_box(site, "rankings"), crumbs=[(None, "Rankings")])
    urls.append((f"{site}/rankings/", max((i["submitted"][:10] for i in items), default=None)))
    return urls


CSV_FIELDS = ["submitted", "code", "issuer", "issuer_ja", "filer", "ratio", "ratio_prev", "change", "purpose", "proposals_flag", "amendment", "doc_id", "url", "stake_as_of", "corrects_doc_id"]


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
                    int(bool(i.get("is_amendment"))), i["doc_id"], i["url"], timeline.as_of(i),
                    i.get("amends") or (i.get("_of") or {}).get("doc_id", "")])
    open(f"{out}/downloads/japan-5pct-filings.csv", "w", encoding="utf-8").write(buf.getvalue())
    newest = max((i["submitted"][:10] for i in items), default="")
    cols = "".join(f"<li><code>{c}</code></li>" for c in CSV_FIELDS)
    write("downloads.html", "Download Japan's 5% shareholding filings as CSV",
          "Free CSV download of Japanese large shareholding reports (5% rule) in English: issuer, filer, holding ratio, change, purpose and proposals flag.",
          f"<div class='prose'><p class='lead'>Every large shareholding report tracked by Japan Ownership Ledger, in one CSV file ({len(items):,} rows, data through {newest}). Updated every weekday.</p>"
          f"<p><a class='btn' href='{site}/downloads/japan-5pct-filings.csv' download>Download CSV</a></p>"
          f"<h2>Columns</h2><ul class='cols'>{cols}</ul>"
          "<p><code>ratio</code>, <code>ratio_prev</code> and <code>change</code> are in percent / percentage points. <code>change</code> is empty for a first report (new 5%+ position). "
          "<code>proposals_flag</code> is 1 when the filer states it may make important proposals to management. "
          "<code>stake_as_of</code> is the date the stake refers to. When <code>amendment</code> is 1, the row corrects the earlier report in <code>corrects_doc_id</code> (if known) and is not a new move.</p>"
          "<h2>Licence and attribution</h2><p>Source: EDINET (Financial Services Agency of Japan), used under the Public Data License 1.0. "
          "Translated, summarised and edited by Japan Ownership Ledger; this is not the original government data. If you use the data, please cite "
          f"“Japan Ownership Ledger ({site}/), based on EDINET” and link to this page. Figures are as reported by filers; check the original filing via the <code>url</code> column. "
          f"See {_a(site, 'accuracy.html', 'how accurate the data is')}, from a random sample compared with the originals.</p></div>"
          + layout.subscribe_box(site, "downloads"), crumbs=[(None, "Download data")], jsonld=[dataset_ld(site, items)])
    return [(f"{site}/downloads.html", newest)]


def dataset_ld(site, items) -> dict:
    """Google Dataset Search 用（データセットの入口ページに置く）。"""
    oldest = min((i["submitted"][:10] for i in items), default="")
    newest = max((i["submitted"][:10] for i in items), default="")
    ld = {"@context": "https://schema.org", "@type": "Dataset",
            "name": "Japan large shareholding reports (5% rule filings) in English",
            "description": ("Every large shareholding report and change report filed on EDINET (Japan's Financial Services Agency) and tracked by Japan Ownership Ledger, "
                            "with issuer, securities code, filer, holding ratio, previous ratio, change, stated purpose of holding and whether the filer may make "
                            f"important proposals to management, in English. {len(items):,} filings. Updated every weekday."),
            "url": f"{site}/downloads.html", "sameAs": REPO, "isAccessibleForFree": True, "inLanguage": "en",
            "keywords": ["Japan", "large shareholding report", "5% rule", "EDINET", "activist investors", "ownership", "大量保有報告書"],
            "creator": {"@type": "Organization", "name": "Japan Ownership Ledger", "url": f"{site}/"},
            "license": "https://www.digital.go.jp/resources/open_data/public_data_license_v1.0",
            "spatialCoverage": {"@type": "Place", "name": "Japan"},
            "temporalCoverage": f"{oldest}/{newest}" if oldest else None,
            "dateModified": newest or None,
            "variableMeasured": ["holding ratio (%)", "previous holding ratio (%)", "change (percentage points)", "purpose of holding", "proposals flag"],
            "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{site}/downloads/japan-5pct-filings.csv"}],
            "citation": f"Japan Ownership Ledger ({site}/), based on EDINET, Financial Services Agency of Japan"}
    return {k: v for k, v in ld.items() if v is not None}


def build(site, out, items, write, rows, filer_link, stats, n_companies, tob=None):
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
        GUIDES[5][0]: lambda: guide_tob(site, items, rows, tob or {}),
        GUIDES[6][0]: lambda: guide_api(site, items, rows),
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
