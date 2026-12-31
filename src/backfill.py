"""過去の大量保有報告書をEDINETから少しずつ取り込む（会社ページの保有履歴・提出者の過去の動き・検索流入のため）。

- 1回の実行で使う時間を BUDGET_MIN 分に制限し、進み具合を data/backfill_state.json に保存して次回続きから再開する。
- 新しい日付から古い日付へ、TARGET_DAYS 日前（既定730日＝約2年）までさかのぼる。
- 月ごとに data/filings/YYYY-MM-backfill.json に保存する（メールは送らない）。
- EDINET APIは無料。GitHub Actionsは公開リポジトリなら無料。
"""
from __future__ import annotations
import datetime as dt, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names as names_mod
import stakewatch as sw
import tob

STATE = "data/backfill_state.json"


def month_path(day: dt.date) -> str:
    return f"data/filings/{day.strftime('%Y-%m')}-backfill.json"


def load(path: str) -> list:
    return json.load(open(path)) if os.path.exists(path) else []


def needs_recheck(cur: dict) -> bool:
    """古い版の規則で抽出した報告か（stakewatch.EXTRACT_V を上げたら、過去の報告も同じ規則で取り直す）。
    取り直した報告には今の版が付くので、二度は取らない。"""
    return cur.get("v", 0) < sw.EXTRACT_V


def needs_withdrawal_check(cur: dict) -> bool:
    """訂正報告書なのに、前の報告書の取り下げかどうかをまだ見ていない（2026-12-31 に追加した確認）。"""
    return bool(cur.get("is_amendment")) and "withdraws" not in cur


MAX_PASS = 3  # 最後まで行ってもまだ確認が残っていれば、いちばん新しい日から見直す（取れない報告があっても終わるように上限を置く）


def run(key: str, today: dt.date, budget_min: float, target_days: int) -> dict:
    os.makedirs("data/filings", exist_ok=True)
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    floor = today - dt.timedelta(days=target_days)
    known = [i["submitted"][:10] for f in os.listdir("data/filings") if f.endswith(".json")
             for i in load(f"data/filings/{f}") if i.get("submitted")]
    floor = min([floor] + [dt.date.fromisoformat(d) for d in known])  # 取り直しでは、収録済みのいちばん古い日まで見る
    if not state.get("next"):
        # 既存データ（毎日の自動取得）の最初の日から始める（その日は一部しか取れていないことがある。取得済みの報告は飛ばす）
        start = dt.date.fromisoformat(min(known)) if known else today - dt.timedelta(days=1)
        state = {"next": start.isoformat(), "days": 0, "filings": 0, "no_csv_days": 0}
    day = dt.date.fromisoformat(state["next"])
    deadline = time.time() + budget_min * 60
    store = {f"data/filings/{f}": load(f"data/filings/{f}") for f in sorted(os.listdir("data/filings")) if f.endswith(".json")}
    where: dict = {}  # doc_id → 保存場所（週報と日次の両方に入っている報告もある）
    for path, items in store.items():
        for n, i in enumerate(items):
            where.setdefault(i["doc_id"], []).append((path, n))
    changed: set = set()

    def flush() -> None:
        for path in changed:
            json.dump(store[path], open(path, "w"), ensure_ascii=False, indent=0)
        changed.clear()

    while day >= floor and time.time() < deadline:
        try:
            metas = sw.list_filings(day.isoformat(), key)
        except Exception as e:  # noqa: BLE001  一時的な障害は次回に持ち越す
            print(f"list failed {day}: {e}", file=sys.stderr)
            break
        n_new = 0
        for d in sw.withdrawn(day.isoformat(), key):  # 収録した後に取り下げられた報告は、載せるのをやめる
            for p, n in where.get(d, []):
                if not store[p][n].get("withdrawn"):
                    store[p][n]["withdrawn"] = True
                    state["withdrawn"] = state.get("withdrawn", 0) + 1
                    changed.add(p)
        for meta in metas:
            old = where.get(meta["docID"], [])
            if old and not any(needs_recheck(store[p][n]) for p, n in old):
                if any(needs_withdrawal_check(store[p][n]) for p, n in old):
                    for p, n in old:
                        sw.note_withdrawal(store[p][n], key)
                        changed.add(p)
                    state["amendments_checked"] = state.get("amendments_checked", 0) + 1
                    time.sleep(0.25)
                continue
            try:
                it = sw.summarize(meta, sw.extract(sw.fetch_csv_rows(meta["docID"], key)))
                sw.note_withdrawal(it, key)
                it["check"] = sw.check_item(it)
            except Exception as e:  # noqa: BLE001
                print(f"skip {meta.get('docID')}: {e}", file=sys.stderr)
                continue
            if old:
                state["rechecked"] = state.get("rechecked", 0) + 1
            else:
                bucket = store.setdefault(month_path(day), [])
                bucket.append(None)
                old = where[meta["docID"]] = [(month_path(day), len(bucket) - 1)]
                n_new += 1
            for p, n in old:
                store[p][n] = it
                changed.add(p)
            time.sleep(0.25)
        if day.day == 1:
            flush()
        # 平日なのにCSV付きの報告が0件の日が続いたら、CSVの提供期間より前に来たとみなして止める
        state["no_csv_days"] = state.get("no_csv_days", 0) + 1 if (not metas and day.weekday() < 5) else 0
        state["days"] += 1
        state["filings"] += n_new
        day -= dt.timedelta(days=1)
        state["next"] = day.isoformat()
        if state["no_csv_days"] >= 15:
            day = floor - dt.timedelta(days=1)
            break
        time.sleep(0.25)
    flush()
    if day < floor:
        left = [i for its in store.values() for i in its if needs_recheck(i) or needs_withdrawal_check(i)]
        if left and known and state.get("pass", 1) < MAX_PASS:
            state.update({"pass": state.get("pass", 1) + 1, "next": max(i["submitted"][:10] for i in left), "no_csv_days": 0})
            print(f"{len(left)} reports still to check; starting again from {state['next']}")
        else:
            state["done"] = True
    json.dump(state, open(STATE, "w"), indent=1)
    return state


def main() -> int:
    key = os.environ["EDINET_API_KEY"]
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    sw.NAMES = names_mod.Names(cache=names_mod.CACHE_BF, extra_caches=(names_mod.CACHE,))
    # 公開買付の過去分（書類一覧だけなので1日1回の呼び出し。2年分でも数分）
    ts = tob.backfill(key, dt.date.today(), sw.list_tob, sw.NAMES, budget_sec=int(os.environ.get("TOB_SEC", "300")),
                      target_days=int(os.environ.get("TARGET_DAYS", "730")))
    print(f"tender offers backfill: next={ts.get('next')} added={ts.get('added')} done={ts.get('done', False)}")
    if state.get("done"):
        print("backfill already complete"); return 0
    st = run(key, dt.date.today(), float(os.environ.get("BUDGET_MIN", "45")), int(os.environ.get("TARGET_DAYS", "730")))
    # 取り込んだ会社の英語名を探す（backfill専用のキャッシュと索引に書く。日次実行のファイルとは別なので同時でも衝突しない）
    codes = [i["code"] for f in sorted(os.listdir("data/filings"), reverse=True) if f.endswith(".json")
             for i in load(f"data/filings/{f}") if i.get("code")]
    n = names_mod.resolve(sw.NAMES, list(dict.fromkeys(codes)), key, dt.date.today(), budget_sec=int(os.environ.get("NAMES_SEC", "600")),
                          index_path=names_mod.INDEX_BF)
    print(f"english names found: {n}")
    print(f"backfill: next={st['next']} days={st['days']} filings={st['filings']} done={st.get('done', False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
