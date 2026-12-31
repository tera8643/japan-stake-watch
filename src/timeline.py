"""報告の前後関係。「最新の保有割合」を、提出が新しい順ではなく、いつの時点の保有を述べた報告かで決める。

2026-12-30 の照合で見つけた誤り: 会社ページの「最新の保有割合」に、過去の報告を直した訂正報告書の割合が使われていた。
  例: ある提出者は12/8に0.00%（全売却）と報告済みなのに、12/15に出した古い報告の訂正（11.41%）が最新として表示された。
同じことは、何か月も遅れて出された変更報告書でも起きる（2022年12月時点の保有が2026年6月に提出された例がある）。

規則:
  1. 訂正報告書は、訂正する元の報告（EDINETの「訂正対象書類の書類管理番号」）と同じ時点に置き、元の報告の割合を直した値として使う。
  2. 報告義務発生日から提出まで LATE_DAYS 日を超える報告は、提出日ではなく報告義務発生日の時点に置く。
  3. それ以外は、これまでどおり提出順。
  4. 訂正報告書が報告義務発生日を書き直していれば、元の報告もその日付で並べる。割合の「時点」には訂正後の日付を出す
     （2026-12-31 の照合で見つけた誤り: 2023年12月時点の割合に、訂正を出した2026年3月の日付が付いていた）。
annotate() が各報告に印（_seq, _of, _fix, _late）を付ける。印は保存しない。
"""
from __future__ import annotations
import datetime as dt
from collections import defaultdict

LATE_DAYS = 60


def _day(s) -> dt.date | None:
    try:
        return dt.date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def event_day(i: dict) -> dt.date | None:
    """報告義務発生日。提出日より後の日付は書き間違いなので使わない。"""
    e, s = _day(i.get("event")), _day(i.get("submitted"))
    return e if e and s and e <= s else None


def group_key(i: dict):
    return i.get("filer_edinet") or i.get("filer"), i.get("code")


def _near(a, b, tol: float = 0.005) -> bool:
    return a is None and b is None or a is not None and b is not None and abs(a - b) <= tol


def target_of(a: dict, by_id: dict, originals: list[dict]) -> dict | None:
    """訂正報告書 a が直している元の報告。originals は同じ提出者×会社の、訂正でない報告（提出順）。"""
    t, seen = a.get("amends"), set()
    while t in by_id and by_id[t].get("is_amendment") and t not in seen:  # 訂正の訂正
        seen.add(t)
        t = by_id[t].get("amends")
    if t:
        return by_id.get(t) if not (by_id.get(t) or {}).get("is_amendment") else None
    before = [o for o in originals if o.get("submitted", "") <= a.get("submitted", "")]
    if a.get("event"):
        return next((o for o in reversed(before) if o.get("event") == a["event"]), None)
    # 書類番号も報告義務発生日も記録していない古いデータ: 前回の割合か今回の割合が一致する、いちばん新しい報告
    same = [o for o in before if a.get("ratio_prev") is not None and _near(o.get("ratio_prev"), a["ratio_prev"])]
    same = [o for o in same if _near(o.get("ratio"), a.get("ratio"))] or same or [o for o in before if _near(o.get("ratio"), a.get("ratio"))]
    if not same and not a.get("ratio_prev"):  # 前回の割合が無い＝初めての報告の訂正
        same = [o for o in before if not o.get("ratio_prev")]
    return same[-1] if same else None


def void(i: dict) -> bool:
    """取り下げられた報告、または取り下げを届け出ただけの訂正報告書（保有の事実としては使わない）。"""
    return bool(i.get("withdrawn") or i.get("withdraws"))


def mark_withdrawn(by_id: dict) -> None:
    """取り下げの訂正報告書（withdraws）が指す報告に印を付ける。訂正の訂正なら、元の報告までたどる。"""
    for a in [i for i in by_id.values() if i.get("withdraws")]:
        t, seen = a.get("amends"), set()
        while t in by_id and t not in seen:
            seen.add(t)
            by_id[t]["withdrawn"] = True
            t = by_id[t].get("amends") if by_id[t].get("is_amendment") else None


def annotate(items: list[dict], key=group_key) -> None:
    by_id = {i["doc_id"]: i for i in items}
    groups: dict = defaultdict(list)
    for i in by_id.values():
        for k in ("_seq", "_of", "_fix", "_late"):
            i.pop(k, None)
        groups[key(i)].append(i)
    for v in groups.values():
        v.sort(key=lambda i: i.get("submitted", ""))
        originals = [i for i in v if not i.get("is_amendment")]
        targets = {a["doc_id"]: target_of(a, by_id, originals) for a in v if a.get("is_amendment")}
        restated = {o["doc_id"]: event_day(a) for a in v if a.get("is_amendment")  # 提出順なので、最後の訂正の日付が残る
                    for o in [targets[a["doc_id"]]] if o is not None and event_day(a)}
        prev = None
        for o in originals:
            sub, own = o.get("submitted", ""), event_day(o)
            e = restated.get(o["doc_id"]) or own
            at = sub[:10]
            if e and (_day(sub) - e).days > LATE_DAYS:
                # 「前回の割合」が直前の報告と一致するなら続きの報告なので、日付の方が書き間違い（年の打ち間違いなど）
                typo = prev is not None and prev["_seq"][0] > e.isoformat() and o.get("ratio_prev") is not None and _near(o["ratio_prev"], prev.get("ratio"))
                if not typo:
                    at = e.isoformat()
                    if own and (_day(sub) - own).days > LATE_DAYS:  # 元の報告の表示は、提出されたときの日付のまま
                        o["_late"] = own.isoformat()
            o["_seq"] = (at, sub, sub)
            prev = o
        for a in (i for i in v if i.get("is_amendment")):
            o, sub = targets[a["doc_id"]], a.get("submitted", "")
            if o is not None and "_seq" in o:
                a["_seq"], a["_of"], o["_fix"] = (o["_seq"][0], o["_seq"][1], sub), o, a
            else:  # 元の報告を記録していない（収録期間より前など）: 分かるのは報告義務発生日だけ
                e = event_day(a)
                a["_seq"] = (e.isoformat() if e else "", "", sub)


def seq(i: dict) -> tuple:
    """並べ替えの鍵。大きいほど新しい時点の保有を述べた報告。"""
    s = i.get("submitted", "")
    return i.get("_seq") or (s[:10], s, s)


def current(i: dict) -> dict:
    """元の報告に、後から出た訂正の割合を当てたもの（日付などは元の報告のまま）。"""
    f = i.get("_fix")
    if not f or f.get("ratio") is None or i.get("ratio") is None:
        return i
    p = f.get("ratio_prev")
    if p is None or p == 0 and i.get("ratio_prev") is None:  # 初めての報告の訂正で、前回の割合に0と書く提出者がいる
        p = i.get("ratio_prev")
    return {**i, "ratio": f["ratio"], "ratio_prev": p, "change": None if p is None else round(f["ratio"] - p, 2)}


def as_of(i: dict) -> str:
    """割合がいつの時点のものか（報告義務発生日。分からなければ元の報告の提出日）。"""
    if i.get("is_amendment") and event_day(i):  # 訂正報告書の日付は、訂正した後の報告義務発生日
        return event_day(i).isoformat()
    o = i.get("_of") or i
    if o.get("_late"):
        return o["_late"]
    e = event_day(o)
    return e.isoformat() if e and (_day(o["submitted"]) - e).days <= LATE_DAYS else o.get("submitted", "")[:10]


def note(i: dict) -> str:
    """表に添える短い説明（英語）。普通の報告は空。"""
    if i.get("is_amendment"):
        e = event_day(i)
        if i.get("_of"):
            moved = f" (stake as of {e.isoformat()})" if e and e != event_day(i["_of"]) else ""
            return f"corrects the report filed {i['_of']['submitted'][:10]}{moved}"
        return "corrects an earlier report" + (f" (stake as of {e.isoformat()})" if e else "")
    return f"filed late: stake as of {i['_late']}" if i.get("_late") else ""


def note_ja(i: dict) -> str:
    if i.get("is_amendment"):
        e = event_day(i)
        if i.get("_of"):
            moved = f"（{e.isoformat()} 時点）" if e and e != event_day(i["_of"]) else ""
            return f"{i['_of']['submitted'][:10]} の届け出の訂正{moved}"
        return "過去の届け出の訂正" + (f"（{e.isoformat()} 時点）" if e else "")
    return f"遅れて提出（{i['_late']} 時点）" if i.get("_late") else ""


def plain(items: list[dict]) -> list[dict]:
    """保存用。annotate() の印（互いを指し合うのでJSONにできない）を除く。"""
    return [{k: v for k, v in i.items() if not k.startswith("_")} for i in items]


def moves(items: list[dict]) -> tuple[int, int, int, int]:
    """(新規, 増加, 減少, 訂正) の件数。訂正報告書は新しい動きではないので、新規や増減に数えない。"""
    o = [i for i in items if not i.get("is_amendment")]
    return (sum(1 for i in o if i["change"] is None), sum(1 for i in o if (i["change"] or 0) > 0),
            sum(1 for i in o if (i["change"] or 0) < 0), len(items) - len(o))
