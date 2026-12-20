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


def run(key: str, today: dt.date, budget_min: float, target_days: int) -> dict:
    os.makedirs("data/filings", exist_ok=True)
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    floor = today - dt.timedelta(days=target_days)
    if not state.get("next"):
        # 既存データ（毎日の自動取得）より前の日から始める
        known = [i["submitted"][:10] for f in os.listdir("data/filings") if f.endswith(".json")
                 for i in load(f"data/filings/{f}") if i.get("submitted")]
        start = dt.date.fromisoformat(min(known)) - dt.timedelta(days=1) if known else today - dt.timedelta(days=1)
        state = {"next": start.isoformat(), "days": 0, "filings": 0, "no_csv_days": 0}
    day = dt.date.fromisoformat(state["next"])
    deadline = time.time() + budget_min * 60
    seen = set()
    for f in os.listdir("data/filings"):
        if f.endswith(".json"):
            seen |= {i["doc_id"] for i in load(f"data/filings/{f}")}
    bucket_path, bucket = None, []
    while day >= floor and time.time() < deadline:
        try:
            metas = sw.list_filings(day.isoformat(), key)
        except Exception as e:  # noqa: BLE001  一時的な障害は次回に持ち越す
            print(f"list failed {day}: {e}", file=sys.stderr)
            break
        if month_path(day) != bucket_path:
            if bucket_path:
                json.dump(bucket, open(bucket_path, "w"), ensure_ascii=False, indent=0)
            bucket_path, bucket = month_path(day), load(month_path(day))
        n_new = 0
        for meta in metas:
            if meta["docID"] in seen:
                continue
            try:
                it = sw.summarize(meta, sw.extract(sw.fetch_csv_rows(meta["docID"], key)))
                it["check"] = sw.check_item(it)
                bucket.append(it)
                seen.add(meta["docID"])
                n_new += 1
            except Exception as e:  # noqa: BLE001
                print(f"skip {meta.get('docID')}: {e}", file=sys.stderr)
            time.sleep(0.25)
        # 平日なのにCSV付きの報告が0件の日が続いたら、CSVの提供期間より前に来たとみなして止める
        state["no_csv_days"] = state.get("no_csv_days", 0) + 1 if (not metas and day.weekday() < 5) else 0
        state["days"] += 1
        state["filings"] += n_new
        day -= dt.timedelta(days=1)
        state["next"] = day.isoformat()
        if state["no_csv_days"] >= 15:
            state["done"] = True
            break
        time.sleep(0.25)
    if bucket_path:
        json.dump(bucket, open(bucket_path, "w"), ensure_ascii=False, indent=0)
    if day < floor:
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
