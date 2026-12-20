"""公開買付（TOB）の届出を EDINET の書類一覧（メタデータ）だけから記録する。

- 本文の解析はしない（価格や期間は原本で確認してもらう）。書類一覧は大量保有報告書の取得と同じ1回の呼び出しで得られるので、追加のAPI呼び出しはほぼ無い。
- 対象会社は書類一覧の subjectEdinetCode（対象EDINETコード）から、EDINETコードリストで証券コード・社名を引く。
- 月ごとに data/tob/YYYY-MM.json に保存（docIDで重複を除く）。過去分は tob_backfill() が1日1回の呼び出しでさかのぼる。
- 出典: EDINET（金融庁）。公共データ利用規約（PDL1.0）。
"""
from __future__ import annotations
import datetime as dt, glob, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names as names_mod

DIR = "data/tob"
STATE = "data/tob_state.json"
# 240=公開買付届出書 250=訂正公開買付届出書 260=公開買付撤回届出書 270=公開買付報告書 280=訂正公開買付報告書
KIND = {"240": "launched", "250": "amended", "260": "withdrawn", "270": "result", "280": "result (amended)"}
LABEL = {"launched": "Tender offer launched", "amended": "Terms amended", "withdrawn": "Tender offer withdrawn",
         "result": "Result reported", "result (amended)": "Result amended"}


def from_meta(meta: dict, nm: names_mod.Names | None) -> dict | None:
    """書類一覧の1行（公開買付関係）を記録用の辞書にする。対象会社が分からない行は None。"""
    kind = KIND.get(meta.get("docTypeCode") or "")
    if not kind or meta.get("withdrawalStatus", "0") != "0":
        return None
    bidder_ed = meta.get("edinetCode") or ""
    target_ed = meta.get("subjectEdinetCode") or meta.get("issuerEdinetCode") or ""
    if not target_ed and meta.get("ordinanceCode") == "050":  # 発行者による公開買付（自社株TOB）は提出者＝対象
        target_ed = bidder_ed
    if not target_ed:
        return None
    nm = nm or names_mod.Names(codelist="")
    code_by_ed = getattr(nm, "_code_by_ed", None)
    if code_by_ed is None:
        code_by_ed = nm._code_by_ed = {v: k for k, v in nm.edinet_by_code.items()}
    code = code_by_ed.get(target_ed, "")
    target_ja = nm.ja_by_code.get(code, "") if code else ""
    target_en = (nm.issuer_en(code, target_ja)[0] if code else None) or nm.en_by_edinet.get(target_ed) or target_ja
    bidder_ja = names_mod.nfkc(meta.get("filerName", ""))
    bidder_en = nm.en_by_edinet.get(bidder_ed) or names_mod.latin_name(bidder_ja) or bidder_ja
    return {
        "doc_id": meta["docID"], "submitted": meta.get("submitDateTime", ""), "kind": kind,
        "self_tender": bool(bidder_ed) and bidder_ed == target_ed,
        "bidder": names_mod.nfkc(bidder_en), "bidder_ja": bidder_ja, "bidder_edinet": bidder_ed,
        "target": names_mod.nfkc(target_en or target_ed), "target_ja": target_ja, "target_edinet": target_ed, "code": code,
        "url": f"https://disclosure2.edinet-fsa.go.jp/WZEK0040.aspx?{meta['docID']}",
    }


def collect(metas: list[dict], nm) -> list[dict]:
    out = []
    for m in metas:
        try:
            r = from_meta(m, nm)
        except Exception as e:  # noqa: BLE001  1件の不具合で全体を止めない
            print(f"tob skip {m.get('docID')}: {e}", file=sys.stderr)
            continue
        if r:
            out.append(r)
    return out


def save(items: list[dict], d: str = DIR, suffix: str = "") -> int:
    """月ごとのファイルに追記（docIDで重複を除く）。追加した件数を返す。
    過去分の取り込みは suffix="-bf" の別ファイルに書く（日次実行と同じファイルを同時に書いてgitが衝突しないように）。"""
    if not items:
        return 0
    os.makedirs(d, exist_ok=True)
    added = 0
    by_month: dict = {}
    for i in items:
        by_month.setdefault(i["submitted"][:7] or "unknown", []).append(i)
    for m, its in by_month.items():
        p = f"{d}/{m}{suffix}.json"
        cur = json.load(open(p)) if os.path.exists(p) else []
        ids = {x["doc_id"] for x in cur}
        new = [i for i in its if i["doc_id"] not in ids]
        if new:
            cur = sorted(cur + new, key=lambda x: x["submitted"])
            json.dump(cur, open(p, "w"), ensure_ascii=False, indent=0)
            added += len(new)
    return added


def load(d: str = DIR) -> list[dict]:
    out, seen = [], set()
    for f in sorted(glob.glob(f"{d}/*.json")):
        try:
            for i in json.load(open(f)):
                if i["doc_id"] not in seen:
                    seen.add(i["doc_id"])
                    out.append(i)
        except Exception:  # noqa: BLE001
            pass
    return out


def deals(items: list[dict]) -> list[dict]:
    """同じ買付者×対象会社の届出をひとつの案件にまとめる（最新の状態と、開始日）。新しい順。"""
    by: dict = {}
    for i in sorted(items, key=lambda i: i["submitted"]):
        k = (i.get("bidder_edinet") or i["bidder"], i.get("target_edinet") or i["target"])
        d = by.setdefault(k, {**i, "launched": None, "docs": []})
        d.update({x: i[x] for x in ("kind", "submitted", "url", "bidder", "target", "code")})
        if i["kind"] == "launched" and not d["launched"]:
            d["launched"] = i["submitted"][:10]
        d["docs"].append(i)
    return sorted(by.values(), key=lambda d: d["submitted"], reverse=True)


def status(d: dict) -> str:
    k = d["kind"]
    if k in ("result", "result (amended)"):
        return "Completed (result reported)"
    if k == "withdrawn":
        return "Withdrawn"
    return "Open (as of last filing)"


def render_md(items: list[dict], site: str, limit: int = 15) -> list[str]:
    """週報メールの「公開買付」節（Markdown）。該当が無ければ空。"""
    if not items:
        return []
    ds = deals(items)
    lines = ["## Tender offers filed this week", "",
             "Tender offer filings on EDINET (launches, amendments, withdrawals and results). Prices and periods are in the original filing.", ""]
    for d in ds[:limit]:
        co = f"[{d['target']}]({site}/company/{d['code']}.html) ({d['code']})" if d.get("code") else d["target"]
        who = "self-tender (buyback) by the company" if d.get("self_tender") else f"bidder: {d['bidder']}"
        lines.append(f"- **{LABEL.get(d['kind'], d['kind'])}**: {co}, {who}. [Filing]({d['url']})")
    if len(ds) > limit:
        lines.append(f"- … and {len(ds) - limit} more on [the tender offer page]({site}/tender-offers.html)")
    return lines + [""]


def backfill(key: str, today: dt.date, list_fn, nm, budget_sec: int = 300, target_days: int = 730, state_path: str = STATE) -> dict:
    """過去の公開買付を1日1回の一覧取得でさかのぼる（本文は取らないので速い）。進み具合は state_path に保存。"""
    st = json.load(open(state_path)) if os.path.exists(state_path) else {}
    if st.get("done"):
        return st
    day = dt.date.fromisoformat(st.get("next") or (today - dt.timedelta(days=1)).isoformat())
    floor = today - dt.timedelta(days=target_days)
    deadline = time.time() + budget_sec
    n = 0
    while day >= floor and time.time() < deadline:
        try:
            metas = list_fn(day.isoformat(), key)
        except Exception as e:  # noqa: BLE001  一時的な障害は次回へ
            print(f"tob list failed {day}: {e}", file=sys.stderr)
            break
        n += save(collect(metas, nm), suffix="-bf")
        day -= dt.timedelta(days=1)
        time.sleep(0.25)
    st.update({"next": day.isoformat(), "added": st.get("added", 0) + n})
    if day < floor:
        st["done"] = True
    os.makedirs(os.path.dirname(state_path) or ".", exist_ok=True)
    json.dump(st, open(state_path, "w"), indent=1)
    return st
