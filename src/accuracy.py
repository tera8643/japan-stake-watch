"""照合結果のページ（accuracy.html / ja/accuracy.html）。

公開中のデータから無作為に選んだ報告を、EDINETの原本と1件ずつ照合した記録（data/accuracy.json）をそのまま載せる。
照合は手作業（原本を読む）なので、数字はビルドのたびには変わらない。新しい照合をしたら data/accuracy.json を差し替え、文章の数字も合わせる。
割合や日付は、照合した時点でサイトに出ていた値。"""
from __future__ import annotations
import datetime as dt
import html
import json
import os

VIEW = "https://disclosure2.edinet-fsa.go.jp/WZEK0040.aspx?"


def load(path: str) -> dict | None:
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def upper(n: int, k: int = 0, level: float = 0.975) -> float:
    """n件中k件が誤りだったとき、本当の割合としてあり得る上限（％、両側95%のClopper-Pearson区間）。"""
    from math import comb
    lo, hi = k / n, 1.0
    for _ in range(60):
        p = (lo + hi) / 2
        lo, hi = (p, hi) if sum(comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(k + 1)) > 1 - level else (lo, p)
    return hi * 100


def _bad(d: dict) -> list[dict]:
    return [r for r in d["rows"] if r.get("as_of_original")]


def _table(site: str, d: dict, names: dict, ja: bool = False) -> str:
    h = ("提出日", "会社", "保有割合", "結果", "原本") if ja else ("Filed", "Company", "Stake shown", "Result", "Original")
    out = []
    for r in d["rows"]:
        name = html.escape(r["issuer_ja"] if ja and r.get("issuer_ja") else names.get(r["code"]) or r["issuer"])  # 英語名は会社ページと同じもの
        co = f"<a href='{site}/company/{r['code']}.html'>{name}</a>" if r["code"] in names else name
        res = "一致" if ja else "All matched"
        if r.get("as_of_original"):
            res = (f"<b>日付が誤り</b>：{r['as_of']} と表示。正しくは {r['as_of_original']}" if ja else
                   f"<b>Wrong date</b>: shown as of {r['as_of']}, should be {r['as_of_original']}")
        out.append(f"<tr><td class='date' data-label='{h[0]}'>{r['filed']}</td><td class='lead-cell' data-label='{h[1]}'>{co} <span class='muted'>{r['code']}</span></td>"
                   f"<td class='num' data-label='{h[2]}'>{r['stake']:.2f}%</td><td data-label='{h[3]}'>{res}</td>"
                   f"<td class='src' data-label='{h[4]}'><a href='{VIEW}{r['id']}' rel='nofollow noopener'>{r['id']} ↗</a></td></tr>")
    return ("<div class='tbl'><table class='data'><thead><tr>" + "".join(f"<th{' class=num' if x == h[2] else ''}>{x}</th>" for x in h)
            + f"</tr></thead><tbody>{''.join(out)}</tbody></table></div>")


def _summary(d: dict, ja: bool = False) -> str:
    n, bad = len(d["rows"]), len(_bad(d))
    items = ([("会社名と証券コード", n), ("提出者", n), ("保有割合と、前回の割合", n), ("保有目的と † の印", n), ("いつの時点の保有か（日付）", n - bad)] if ja else
             [("Company and securities code", n), ("Holder", n), ("Stake, and stake in the previous report", n),
              ("Stated purpose and the † mark", n), ("Date the stake refers to", n - bad)])
    h = ("照合した項目", "一致") if ja else ("What we compared", "Matched")
    of = (lambda k: f"{n}件中{k}件") if ja else (lambda k: f"{k} of {n}")
    return (f"<div class='tbl'><table class='data'><thead><tr><th>{h[0]}</th><th class='num' style='text-align:right'>{h[1]}</th></tr></thead><tbody>"
            + "".join(f"<tr><td class='lead-cell' data-label='{h[0]}'>{a}</td><td class='num' data-label='{h[1]}'>{of(k)}</td></tr>" for a, k in items)
            + "</tbody></table></div>")


def _day(s: str) -> str:
    x = dt.date.fromisoformat(s)
    return f"{x.day} {x.strftime('%B %Y')}"


def page(site: str, d: dict, names: dict) -> str:
    n, bad, up = len(d["rows"]), len(_bad(d)), upper(len(d["rows"]))
    share = d["date_fault_rows"] / d["published_rows"] * 100
    return f"""<div class='prose'>
<p class='lead'>On {_day(d['checked'])} we drew {n} reports at random from the {d['published_rows']:,} on this site and compared each with the original filing on EDINET.
The company, the holder, the stake and the stated purpose matched in all {n}. In {bad}, the date the stake refers to was wrong. We have corrected that date everywhere it occurred.</p>
{_summary(d)}
<h2>What this does and does not show</h2>
<ul>
<li><b>It is a small sample.</b> No wrong stakes in {n} does not mean there are none. A result like this is consistent with an error rate of up to about {up:.0f}% (95% confidence).</li>
<li><b>It covers two years.</b> The reports were filed between {_day(d['from'])} and {_day(d['to'])}. The {d['already_checked']} we had already checked were left out of the draw.</li>
<li><b>The reading was done by an AI model.</b> It read each original document in Japanese and compared it with our row. A person has not repeated the comparison, so the full list is below for anyone who wants to.</li>
<li><b>It tests our copy, not the filer.</b> If a filer made a mistake in the original, we show the mistake as filed.</li>
</ul>
<h2>What was wrong with the dates</h2>
<p>Both cases were corrections of older reports. One showed a stake held in December 2023 as if it dated from March 2026, when the correction was filed.
The same fault affected {d['date_fault_rows']} rows ({share:.1f}%). It changed only the date, not the stake.</p>
<h2>What we found and fixed before this check</h2>
<ul>
<li><b>30 and 31 December 2026.</b> Two earlier rounds, 100 reports in all, turned up 9 errors. Five were reports the filer had since withdrawn. Two showed one holder's stake instead of the joint total. One change report was labelled as a new position, and one stake was off by 0.01 points.
We then read every report again and corrected or removed 2,231 of 32,757 rows (6.8%). Those 100 were used to find the faults, so they say nothing about the data today. That is why we drew a new {n}.</li>
<li><b>19 December 2026.</b> The weekly email that day named the wrong company in 32 of 264 filings. We corrected it in the next edition.</li>
</ul>
<h2>Known limits</h2>
<ul>
<li>Some corrections carry the old figure in the data file and the new one only in the document. We read the data file, so a few corrected stakes can still show the old figure. The one case we know of is off by 0.01 points.</li>
<li>The † mark follows the lead filer's own statement. If only a joint holder says it may make proposals, the report is not marked.</li>
<li>About 100 reports are held back because their figures do not add up, for example a change report that gives no previous stake.</li>
<li>Our records begin in December 2024. A holder who has filed nothing since then does not appear.</li>
</ul>
<h2>If you find an error</h2>
<p>Reply to any Saturday email with the document number, and we will check it against the original. How the data is collected is on the <a href='{site}/about.html#method'>methodology page</a>, and the whole file is free to <a href='{site}/downloads.html'>download</a>.</p>
<h2>The {n} reports</h2>
<p class='small muted'>Stakes and dates as they stood on this site when the sample was drawn. For a correction that does not repeat the stake, we compared it with the report it corrects. One original prints 7.5% where we show 7.52% (4746); we counted that as a match.</p>
</div>""" + _table(site, d, names)


def page_ja(site: str, d: dict, names: dict) -> str:
    n, bad, up = len(d["rows"]), len(_bad(d)), upper(len(d["rows"]))
    share = d["date_fault_rows"] / d["published_rows"] * 100
    y, m, day = (int(x) for x in d["checked"].split("-"))
    return f"""<div class='prose'>
<p class='lead'>{y}年{m}月{day}日、このサイトに載っている{d['published_rows']:,}件から{n}件を無作為に選び、EDINETの原本と1件ずつ照合しました。
会社、提出者、保有割合、保有目的は{n}件すべてで一致しました。{bad}件は「いつの時点の保有か」の日付が誤っていました。同じ誤りは、すべて直しました。</p>
{_summary(d, True)}
<h2>この結果から言えること、言えないこと</h2>
<ul>
<li><b>少ない件数の調査です。</b>{n}件で割合の誤りが0件でも、全体に誤りが無いとは言えません。統計上は、最大で{up:.0f}%ほど誤りがあってもおかしくない結果です（95%信頼区間）。</li>
<li><b>対象は約2年分です。</b>{d['from']}から{d['to']}までに提出された届け出から選びました。すでに照合していた{d['already_checked']}件は除いています。</li>
<li><b>原本を読んだのはAIです。</b>日本語の原本を1件ずつ読み、サイトの内容と比べました。人の目での再確認はしていないので、確かめたい方のために全件を下に載せています。</li>
<li><b>確かめたのは、写し間違いの有無です。</b>提出者が原本で書き間違えていれば、そのまま載ります。</li>
</ul>
<h2>日付の何が誤っていたか</h2>
<p>2件とも、古い届け出の訂正でした。たとえば2023年12月時点の保有割合に、訂正が提出された2026年3月の日付を付けていました。
同じ誤りは{d['date_fault_rows']}件（{share:.1f}%）ありました。影響したのは日付だけで、保有割合には影響していません。</p>
<h2>この照合の前に見つけて直したこと</h2>
<ul>
<li><b>2026年12月30日・31日</b>：先に行った2回、合わせて100件の照合で、9件の誤りが見つかりました。提出者が後から取り下げた届け出が5件、共同保有の合計ではなく1人分の割合を載せたものが2件、変更の届け出を新規と表示したものが1件、0.01ポイントのずれが1件です。
その後、全件を読み直し、32,757件のうち2,231件（6.8%）を直すか、外しました。この100件は誤りを探すのに使ったので、今の正確さを示すものではありません。そのため、新しく{n}件を選びました。</li>
<li><b>2026年12月19日</b>：この日の週報メールで、264件中32件の会社名が誤っていました。次の号で訂正しました。</li>
</ul>
<h2>残っている限界</h2>
<ul>
<li>訂正の届け出には、データの部分が古い数字のままで、本文だけが直されているものがあります。このサイトはデータの部分を読むため、訂正前の割合が残ることがあります。分かっているのは1件で、ずれは0.01ポイントです。</li>
<li>† の印は、筆頭の提出者本人の記載で付けています。共同保有者だけが「提案の可能性」を書いている届け出には付きません。</li>
<li>前回の割合が書かれていない変更の届け出など、数字のつじつまが合わない約100件は載せていません。</li>
<li>記録は2024年12月からです。それ以降に届け出のない株主は出てきません。</li>
</ul>
<h2>誤りを見つけたら</h2>
<p>土曜の週報メールに、書類番号を添えて返信してください。原本と照合します。</p>
<h2>照合した{n}件</h2>
<p class='small muted'>割合と日付は、選んだ時点でサイトに出ていたものです。割合を書いていない訂正の届け出は、訂正の対象になった届け出と比べました。1件（4746）は原本が7.5%、サイトが7.52%ですが、丸めの違いなので一致に数えています。</p>
</div>""" + _table(site, d, names, True)
