"""トップページの最初の画面（英語・日本語）。
初めて来た人が数秒で「何が届くのか」を判断できるよう、宣伝文句ではなく、直近に送った週報の実際の中身を登録欄の隣に見せる。
- edition(): 見本にする号（送信記録のある最新の週）と、その号の数字
- peek(): その号から4件（新しい保有・買い増し・節目越え・売却）を規則で選んで並べる
- contents(): 週報に入っているものの一覧と登録欄（ページの途中に置く）
ここに書く内容は、stakewatch.render() が実際にメールへ載せるものと一致させること。"""
from __future__ import annotations
import datetime as dt, html, json, os, re

import explain
import layout
import tob as tob_mod
from stakewatch import _latest_pairs, highlights

ARCHIVE = f"https://buttondown.com/{layout.BD_USER}/archive/"
TOP_N = 25  # メールの「Biggest moves」の件数（stakewatch.render の top_n と同じ）
_LEGAL = re.compile(r"[\s,]+(?:(?:company|co)\.?,?\s*(?:ltd|limited)\.?|pte\.?,?\s*ltd\.?|corporation|corp\.?|incorporated|inc\.?|limited|ltd\.?|llc|plc|k\.?k\.?)$", re.I)


def short(name: str) -> str:
    """見出し用に、社名の末尾の会社の種類（Co., Ltd. など）だけを省く。大文字・小文字は公式の表記のまま。"""
    s = _LEGAL.sub("", name.strip()).rstrip(" ,")
    return s if len(s) >= 3 else name


def _day(d: str) -> str:
    x = dt.date.fromisoformat(d)
    return f"{x.day} {x:%B}"


def _day_ja(d: str) -> str:
    x = dt.date.fromisoformat(d)
    return f"{x.month}月{x.day}日"


def _sent(root: str, wk: str) -> bool:
    try:
        return json.load(open(os.path.join(root, "sent", f"{wk}-weekly.json"))).get("status") == "sent"
    except (OSError, ValueError):
        return False


def next_saturday(root: str, today: str) -> str:
    """次に届く号の日付。土曜日でも、その日の号を送る前ならその日。"""
    d = dt.date.fromisoformat(today)
    n = (5 - d.weekday()) % 7
    if n == 0 and _sent(root, today):
        n = 7
    return (d + dt.timedelta(days=n)).isoformat()


def edition(root: str, weeks: dict, tob_items: list, today: str) -> dict | None:
    """送信済みの最新の号。送信記録が無いとき（試し組みなど）は、終わった最新の週で代用する。"""
    done = [w for w in weeks if w <= today]
    sent = [w for w in done if _sent(root, w)]
    if not (sent or done):
        return None
    wk = max(sent or done)
    items = weeks[wk]
    pairs = _latest_pairs(items)
    lo = (dt.date.fromisoformat(wk) - dt.timedelta(days=6)).isoformat()
    ds = tob_mod.deals([t for t in tob_items if lo <= t["submitted"][:10] <= wk])
    return {"wk": wk, "items": items, "next": next_saturday(root, today), "picks": _picks(items), "n": len(items),
            "flagged": sum(1 for i in pairs if i["activist_flag"]),
            "moves": min(TOP_N, sum(1 for i in pairs if not i["activist_flag"])),
            "bids": sum(1 for d in ds if d["kind"] == "launched" and not d.get("self_tender")), "tob": len(ds)}


def _kind(i) -> str:
    if i["change"] is None:
        return "new"
    if i["change"] < 0:
        return "out" if i["ratio"] == 0 else "cut"
    up, _ = explain._crossed(i["ratio_prev"] or 0.0, i["ratio"])
    return "crossed" if up and up[0] > 10 else "up"


def _picks(items, limit: int = 4) -> list:
    """週報の「This week in brief」に載る報告から、種類が重ならないように4件。買う側と売る側の両方が見えるようにする。"""
    got: list = []
    highlights(items, picked=got)
    out = []
    for want in (("new",), ("up",), ("crossed",), ("out", "cut")):
        c = [i for i in got if _kind(i) in want and i not in out]
        c.sort(key=lambda i: i["ratio"] >= 50 and want == ("new",))  # 新しい保有は、買収の完了より少数株主の登場を先に
        out += c[:1]
    out += [i for i in got if i not in out][:max(0, limit - len(out))]
    rank = {"new": 0, "up": 1, "crossed": 2, "cut": 3, "out": 3}
    return sorted(out[:limit], key=lambda i: rank[_kind(i)])


def _joint(i) -> bool:
    return i.get("own") is not None and i["ratio"] - i["own"] >= 1


def _fig(r: float) -> str:
    return "0%" if r == 0 else f"{r:.2f}%"


def _li(fig: str, sub: str, kick: str, text: str, note: str) -> str:
    return (f"<li><span class='fig'><b>{fig}</b><small>{sub}</small></span><span class='tx'><span class='k'>{kick}</span>{text}"
            + (f"<small>{note}</small>" if note else "") + "</span></li>")


def _line(site: str, i) -> str:
    k = _kind(i)
    f = f"<b>{html.escape(short(i['filer']))}</b>" + (" and joint holders" if _joint(i) else "")
    s, their = ("", "their") if _joint(i) else ("s", "a")
    c = f"<a href='{site}/company/{i['code']}.html'>{html.escape(short(i['issuer']))}</a>"
    prev = "first report" if k == "new" else f"from {i['ratio_prev']:.2f}%"
    up, _ = explain._crossed(i["ratio_prev"] or 0.0, i["ratio"])
    kick = {"new": "New position", "up": "Stake raised", "cut": "Stake cut", "out": "Sold out"}.get(k) or f"Now above {up[1]}"
    text = {"new": f"{f} disclose{s} a stake in {c}", "up": f"{f} add{s} to {their} stake in {c}", "crossed": f"{f} raise{s} {their} stake in {c}",
            "cut": f"{f} reduce{s} {their} stake in {c}", "out": f"{f} sell{s} out of {c}"}[k]
    note = ""
    if k == "crossed":
        note = f"The mark that brings {explain.AIM[up[0]]}"
    elif i["activist_flag"]:
        note = "States that it may make proposals to management" if not _joint(i) else "State that they may make proposals to management"
    return _li(_fig(i["ratio"]), prev, kick, text, note)


def _line_ja(site: str, i) -> str:
    import ja
    k = _kind(i)
    bare = lambda n: n.replace("株式会社", "").strip() or n  # 見出しでは会社の種類を省く
    f = f"<b>{html.escape(bare(ja.filer(i)))}</b>" + ("と共同保有者" if _joint(i) else "")
    c = f"<a href='{site}/company/{i['code']}.html'>{html.escape(bare(ja.co(i)))}</a>"
    prev = "初めての届け出" if k == "new" else f"{i['ratio_prev']:.2f}%から"
    up, _ = explain._crossed(i["ratio_prev"] or 0.0, i["ratio"])
    kick = {"new": "新しい保有", "up": "買い増し", "cut": "売却", "out": "全株を売却"}.get(k) or f"{ja.LADDER_JA[up[0]][0]}を超えた"
    text = {"new": f"{f}が{c}の保有を届け出", "up": f"{f}が{c}株を買い増し", "crossed": f"{f}が{c}の保有を引き上げ",
            "cut": f"{f}が{c}の保有を引き下げ", "out": f"{f}が{c}株をすべて手放す"}[k]
    note = (f"{ja.LADDER_JA[up[0]][4]}を得る節目" if k == "crossed" else "経営陣に提案を行う可能性があると記載" if i["activist_flag"] else "")
    return _li(_fig(i["ratio"]), prev, kick, text, note)


def peek(site: str, ed: dict, lang: str = "en") -> str:
    """最初の画面の右側: 直近の号から4件と、その号に入っていたものの数。"""
    if lang == "ja":
        li = "".join(_line_ja(site, i) for i in ed["picks"])
        more = [f"経営陣への提案の可能性を記載した提出者の一覧（{ed['flagged']}名）"] if ed["flagged"] else []
        more += [f"公開買付の開始{ed['bids']}件"] if ed["bids"] else []
        more += [f"そのほかの大きな動き{ed['moves']}件"] if ed["moves"] else []
        return (f"<p class='edition'>{_day_ja(ed['wk'])}（土）の号から</p><ol class='peek'>{li}</ol>"
                + (f"<p class='also'>この号には、ほかに{'、'.join(more)}。</p>" if more else "")
                + f"<p class='also'><a href='{site}/week/{ed['wk']}.html'>この週の届け出 全{ed['n']:,}件を見る（英語）→</a></p>")
    li = "".join(_line(site, i) for i in ed["picks"])
    more = [f"{'all ' if ed['flagged'] > 1 else ''}{ed['flagged']} filer{'s' if ed['flagged'] != 1 else ''} that may make proposals to management"] if ed["flagged"] else []
    more += [f"{ed['bids']} new tender offer{'s' if ed['bids'] != 1 else ''}"] if ed["bids"] else []
    more += [f"the {ed['moves']} largest other moves"] if ed["moves"] > 1 else []
    also = ", ".join(more[:-1]) + (" and " if len(more) > 1 else "") + more[-1] if more else ""
    return (f"<p class='edition'>From the edition of Saturday {_day(ed['wk'])}</p><ol class='peek'>{li}</ol>"
            + (f"<p class='also'>Also in that edition: {also}.</p>" if also else "")
            + f"<p class='also'><a href='{site}/week/{ed['wk']}.html'>See all {ed['n']:,} filings from that week →</a></p>")


def _when(ed: dict, lang: str) -> str:
    """次の号の日付。サイトの更新が止まって日付が過ぎたときは、閲覧時に「毎週土曜」へ戻す。"""
    d = ed["next"]
    text, past = (f"{_day_ja(d)}（土）", "毎週土曜") if lang == "ja" else (f"on Saturday {_day(d)}", "every Saturday")
    return (f"<span class='nx' data-d='{d}'>{text}</span>"
            f"<script>(function(s){{if(new Date(s.getAttribute('data-d')+'T23:59:59+09:00')<new Date())s.textContent='{past}'}})"
            "(document.currentScript.previousSibling)</script>")


def form(site: str, ed: dict | None, medium: str, lang: str = "en") -> str:
    """登録欄。入力はメールアドレスだけ。日本語ページからの登録には目印のタグを付ける。"""
    ja_ = lang == "ja"
    ph, btn = ("メールアドレス", "無料で購読する") if ja_ else ("Your email address", "Subscribe free")
    tag = "<input type='hidden' name='tag' value='lang-ja'>" if ja_ else ""
    if ja_:
        fine = ("週1通、英語のメールです。" + (f"次の号は{_when(ed, lang)}。" if ed else "") + "いつでも解除できます。 "
                f"<span class='nw'><a href='{site}/terms.html'>利用規約</a> · <a href='{site}/privacy.html'>プライバシー</a>（英語）</span>")
    else:
        fine = ("One email a week" + (f"; the next goes out {_when(ed, lang)}" if ed else ", every Saturday") + ". Unsubscribe at any time. "
                f"<span class='nw'><a href='{site}/terms.html'>Terms</a> · <a href='{site}/privacy.html'>Privacy</a></span>")
    return (f"<form class='sub lead-form' action='https://buttondown.com/api/emails/embed-subscribe/{layout.BD_USER}' method='post'>"
            f"<input type='email' name='email' placeholder='{ph}' required autocomplete='email' aria-label='{ph}'>{tag}"
            f"<input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='{html.escape(medium)}'>"
            f"<button type='submit'>{btn}</button></form><p class='fine'>{fine}</p>")


def contents(site: str, ed: dict | None, medium: str, lang: str = "en") -> str:
    """ページの途中に置く「週報の目次」と登録欄。数字は直近の号のもの。"""
    n_flag, n_mv = (ed["flagged"], ed["moves"]) if ed else (0, 0)
    if lang == "ja":
        rows = [("今週の要点", "新しい大量保有、大きな買い増しと売却。それぞれが何を意味するかの一文つき。"),
                ("進行中の動き", "買い集めが続いている保有と、次の法律上の節目までの距離。"),
                ("経営陣への提案の可能性", "そう記載した提出者の一覧。" + (f"直近の号では{n_flag}名。" if n_flag else "")),
                ("大きな動き", (f"上位{n_mv}件" if n_mv else "上位の動き") + "と、それぞれの保有目的。"),
                ("公開買付", "その週に届け出のあった公開買付の、対象会社と買付者。")]
        head, h, sub = "土曜版の中身", "次の号を受け取る", "無料です。入力はメールアドレスだけ。文面は英語で、会社名と提出者名も英語表記になります。"
        past = f"<a href='{ARCHIVE}'>これまでの号を、送ったままの形で読む（英語）</a>"
    else:
        rows = [("The week in brief", "The largest new stakes, increases and exits, with a line on what each one means."),
                ("Developing", "Stakes still being built, and how far each is from the next legal threshold."),
                ("Proposals to management", "Every filer that says it may make them" + (f": {n_flag} in the last edition." if n_flag else ".")),
                ("Largest moves", (f"The top {n_mv} other changes" if n_mv > 1 else "The other large changes") + ", with the stated purpose of each."),
                ("Tender offers", "Those filed during the week, with the target and the bidder.")]
        head, h, sub = "What the Saturday edition contains", "Have the next one sent to you", "Free, and nothing to fill in but your address."
        past = f"<a href='{ARCHIVE}'>Read past editions as they were sent</a>"
    dl = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in rows)
    return (f"<section class='toc'><div><h2>{head}</h2><dl>{dl}</dl></div><div class='toc-form'><h3>{h}</h3><p>{sub}</p>"
            + form(site, ed, medium, lang) + f"<p class='fine'>{past}</p></div></section>")
