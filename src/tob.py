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


UNKNOWN = "Company name not available"   # コードリストから消えた会社。EDINETコード（E12345）を社名として見せない


def _target(nm: names_mod.Names, ed: str, code: str, ja: str) -> tuple[str, str, str]:
    """対象会社の (証券コード, 日本語名, 表示名)。上場廃止の会社と投資法人はコードリストに証券コードが無いので、
    日本語名を手がかりに、大量保有報告書で見た証券コード（nm.learn）を使う。"""
    ja = ja or nm.ja_by_edinet.get(ed, "") or (nm.ja_by_code.get(code, "") if code else "")
    code = code or (nm.code_hint.get(names_mod.ja_key(ja), "") if ja else "")
    en = (nm.issuer_en(code, ja)[0] if code else None) or nm.en_by_edinet.get(ed) or names_mod.latin_name(ja) or ja
    return code, ja, names_mod.nfkc(en)


def refresh(items: list[dict], nm: names_mod.Names) -> list[dict]:
    """保存済みの記録の対象会社名と証券コードを、今分かっている名前で引き直す（保存時点では分からなかった会社が多いため）。"""
    out = []
    for i in items:
        code, ja, en = _target(nm, i.get("target_edinet") or "", i.get("code") or "", i.get("target_ja") or "")
        old = i.get("target") or ""
        if old in (i.get("target_edinet"), UNKNOWN):
            old = ""
        if old and not names_mod.is_english(en):  # 保存時に分かっていた英語名を、日本語名で上書きしない
            en = old
        out.append({**i, "code": code, "target_ja": ja, "target": en or UNKNOWN})
    return out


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
    code, target_ja, target_en = _target(nm, target_ed, code, "")
    bidder_ja = names_mod.nfkc(meta.get("filerName", ""))
    bidder_en = nm.en_by_edinet.get(bidder_ed) or names_mod.latin_name(bidder_ja) or bidder_ja
    return {
        "doc_id": meta["docID"], "submitted": meta.get("submitDateTime", ""), "kind": kind,
        "self_tender": bool(bidder_ed) and bidder_ed == target_ed,
        "bidder": names_mod.nfkc(bidder_en), "bidder_ja": bidder_ja, "bidder_edinet": bidder_ed,
        "target": target_en or UNKNOWN, "target_ja": target_ja, "target_edinet": target_ed, "code": code,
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


def _attach_stray_launches(items: list[dict]) -> list[dict]:
    """対象会社のEDINETコードを書き間違えた公開買付届出書を、同じ買付者の案件に戻す（例: 2026-07-30 フューチャーへの買付）。
    対象の社名が分からない届出で、同じ買付者が60日以内に、届出書の記録が無い別の案件の続きを出しているときだけ直す。"""
    out = []
    for i in items:
        if i["kind"] == "launched" and i["target"] == UNKNOWN and i.get("bidder_edinet"):
            day = dt.date.fromisoformat(i["submitted"][:10])
            rest = [x for x in items if x.get("bidder_edinet") == i["bidder_edinet"] and x["target"] != UNKNOWN]
            launched = {x["target_edinet"] for x in rest if x["kind"] == "launched"}
            follow = {x["target_edinet"]: x for x in rest if x["target_edinet"] not in launched
                      and 0 <= (dt.date.fromisoformat(x["submitted"][:10]) - day).days <= 60}
            if len(follow) == 1:
                x = next(iter(follow.values()))
                i = {**i, **{k: x.get(k, "") for k in ("target", "target_ja", "target_edinet", "code")}}
        out.append(i)
    return out


def deals(items: list[dict]) -> list[dict]:
    """同じ買付者×対象会社の届出をひとつの案件にまとめる（最新の状態と、開始日）。新しい順。
    結果報告や撤回のあとに出た新しい届出書は、別の案件として数える（毎年の自社株TOBなど）。"""
    cur: dict = {}
    out: list[dict] = []
    for i in sorted(_attach_stray_launches(items), key=lambda i: i["submitted"]):
        k = (i.get("bidder_edinet") or i["bidder"], i.get("target_edinet") or i["target"])
        d = cur.get(k)
        if d is None or (i["kind"] == "launched" and d["kind"] in ("result", "result (amended)", "withdrawn")):
            d = cur[k] = {**i, "launched": None, "docs": []}
            out.append(d)
        d.update({x: i[x] for x in ("kind", "submitted", "url", "bidder", "target", "code")})
        if i["kind"] == "launched" and not d["launched"]:
            d["launched"] = i["submitted"][:10]
        d["docs"].append(i)
    return sorted(out, key=lambda d: d["submitted"], reverse=True)


STALE_DAYS = 100  # 買付期間は最長60営業日（延長すると訂正届出書が出る）。これより長く届出が無ければ、続いているとは言えない


def status(d: dict, today: str | None = None) -> str:
    k = d["kind"]
    if k in ("result", "result (amended)"):
        return "Ended (result reported)"  # 公開買付報告書は、買付が成立しなかったときも提出される
    if k == "withdrawn":
        return "Withdrawn"
    if today and (dt.date.fromisoformat(today) - dt.date.fromisoformat(d["submitted"][:10])).days > STALE_DAYS:
        return "No result on record"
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
        who = "self-tender (buyback) by the company" if d.get("self_tender") else f"bidder: {d['bidder'].rstrip('.')}"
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
