"""登録者の人数を画面に出すだけの点検用（.github/workflows/subscribers.yml から手動で起動）。
人数・登録日・入口だけを出す。実行結果は公開されるので、メールアドレスや質問の中身は出さない。何も保存・送信しない。"""
from __future__ import annotations

import collections
import datetime as dt
import os

import stakewatch as sw

TYPES = {"regular": "確認済み", "unactivated": "確認メール未クリック", "unsubscribed": "解除済み"}


def fetch(kind: str, token: str) -> list[dict]:
    out: list[dict] = []
    for page in range(1, 51):
        r = sw._bd_get(f"subscribers?type={kind}&page={page}", token)
        out += r.get("results", [])
        if not r.get("next"):
            break
    return out


def day_jst(created: str) -> str:
    try:
        return dt.datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(sw.JST).date().isoformat()
    except (AttributeError, ValueError):
        return "不明"


def report(by_type: dict[str, list[dict]]) -> list[str]:
    lines = []
    for kind, subs in by_type.items():
        lines.append(f"{kind}（{TYPES.get(kind, kind)}）: {len(subs)}人")
        days = collections.Counter(day_jst(s.get("creation_date")) for s in subs)
        lines += [f"  登録日 {d}: {n}人" for d, n in sorted(days.items())]
        for _, medium, campaign, site, page, n in sw.source_counts(subs):
            lines.append(f"  入口 medium={medium or '-'} campaign={campaign or '-'} site={site or '-'} page={page or '-'}: {n}人")
    return lines


if __name__ == "__main__":
    token = os.environ["BUTTONDOWN_API_KEY"]
    print(f"{dt.datetime.now(sw.JST):%Y-%m-%d %H:%M} JST 時点")
    print("\n".join(report({k: fetch(k, token) for k in TYPES})))
