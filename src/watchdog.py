"""見張り役（watchdog）: オーナーが何もしなくても配信が続くように、定期的に状態を確認して直す・知らせる。

1. 土曜の週報が送られていなければ、もう一度実行する（最大4回）。それでも駄目なら Issue で知らせる。
2. 失敗した実行（過去取り込み・サイト更新・平日のデータ蓄積）は1回だけ自動で再実行する。
3. 同じ処理が3回続けて失敗したら Issue で知らせる。
4. 無料枠の上限（Buttondownの登録者100人、リポジトリ容量、公開リポジトリであること）に近づいたら Issue で知らせる。
5. 長く更新がないと止まる定期実行が止まっていたら、再開して知らせる。

知らせ方: GitHub の Issue（ラベル「自動監視」）。リポジトリの持ち主には GitHub からメールが届く。
問題が解消したら、その Issue は自動で閉じる。費用はかからない（公開リポジトリの GitHub Actions は無料）。
"""
from __future__ import annotations
import csv, datetime as dt, json, os, sys, urllib.error, urllib.parse, urllib.request

JST = dt.timezone(dt.timedelta(hours=9))
LABEL = "自動監視"
OWNER_MENTION = os.environ.get("OWNER_MENTION", "")   # 例 "@tera8643"（Issueでメール通知を確実にするため）
MAX_WEEKLY_ATTEMPTS = 4
BD_FREE_LIMIT = 100
REPO_SIZE_WARN_KB = 700_000   # GitHubの推奨上限は1GB
WORKFLOWS = {"weekly.yml": "週報・データ取得", "backfill.yml": "過去データ取り込み", "site.yml": "サイト更新"}
ACTIVE = {"queued", "in_progress", "waiting", "requested", "pending"}


# ---------- 判定（テストしやすいよう、通信しない関数に分ける） ----------

def latest_saturday(now: dt.datetime) -> dt.date:
    """直近の「週報の号の日付」（日本時間の土曜）。土曜8時より前なら先週の土曜。"""
    j = now.astimezone(JST)
    sat = j.date() - dt.timedelta(days=(j.weekday() - 5) % 7)
    if sat == j.date() and j.hour < 8:
        sat -= dt.timedelta(days=7)
    return sat


def weekly_window(sat: dt.date) -> tuple[dt.datetime, dt.datetime]:
    """週報を自動で再実行してよい期間: 土曜6時（日本時間）〜月曜0時。過ぎたら古い号は送らず、知らせるだけ。"""
    start = dt.datetime.combine(sat, dt.time(6), JST)
    return start, start + dt.timedelta(hours=42)


def decide_weekly(now: dt.datetime, marker: dict | None, runs: list[dict]) -> tuple[str, str]:
    """戻り値 (action, 説明)。action: ok / wait / retry / alert / stopped"""
    sat = latest_saturday(now)
    if marker and marker.get("status") in ("sent", "draft"):
        return "ok", f"{sat} の週報は {marker['status']}"
    if marker and marker.get("status") == "stopped":
        return "stopped", marker.get("reason") or "安全装置で停止"
    start, end = weekly_window(sat)
    mine = [r for r in runs if _ts(r["created_at"]) >= start]
    if any(r.get("status") in ACTIVE for r in mine):
        return "wait", "実行中または待機中"
    tried = sum(1 for r in mine if r.get("status") == "completed")
    if now < end and tried < MAX_WEEKLY_ATTEMPTS:
        return "retry", f"{sat} の週報が未送信（これまで {tried} 回実行）"
    return "alert", f"{sat} の週報が未送信のまま（{tried} 回実行して失敗）"


def is_saturday_run(run: dict) -> bool:
    return _ts(run["created_at"]).astimezone(JST).weekday() == 5


def should_rerun(run: dict, now: dt.datetime) -> bool:
    """失敗した実行を1回だけ再実行する。週報（土曜）は decide_weekly が担当するので対象外。"""
    if run.get("status") != "completed" or run.get("conclusion") not in ("failure", "timed_out"):
        return False
    if run.get("run_attempt", 1) >= 2 or now - _ts(run["created_at"]) > dt.timedelta(hours=30):
        return False
    return not (run.get("path", "").endswith("weekly.yml") and is_saturday_run(run))


def consecutive_failures(runs: list[dict], n: int = 3) -> bool:
    done = [r for r in runs if r.get("status") == "completed" and r.get("conclusion") not in ("cancelled", "skipped")]
    return len(done) >= n and all(r.get("conclusion") in ("failure", "timed_out") for r in done[:n])


def latest_subscribers(path: str = "data/metrics.csv") -> int | None:
    try:
        rows = [r for r in csv.DictReader(open(path)) if (r.get("subscribers") or "").strip()]
        return int(rows[-1]["subscribers"]) if rows else None
    except (OSError, ValueError, KeyError):
        return None


def quota_problems(subs: int | None, repo: dict) -> dict[str, tuple[str, str]]:
    out = {}
    if subs is not None and subs >= BD_FREE_LIMIT * 0.8:
        level = "上限目前" if subs >= BD_FREE_LIMIT * 0.95 else "8割に到達"
        out["buttondown"] = (f"メール登録者が無料枠の{level}（{subs}/{BD_FREE_LIMIT}人）",
                             "Buttondownの無料プランは登録者100人までです。超えると有料プラン（月額）が必要になります。"
                             "有料化（Pro）の開始か、Buttondownの有料プラン契約か、別の配信サービスへの移行を判断してください。"
                             "どれも費用や契約が関わるので、自動では何もしていません。")
    if repo.get("size", 0) >= REPO_SIZE_WARN_KB:
        out["repo-size"] = (f"リポジトリ容量が大きくなっています（約{repo['size'] // 1024}MB）",
                            "GitHubの推奨上限は1GBです。古いデバッグ用データ（data/debug）の削除で減らせます。")
    if repo.get("private"):
        out["private"] = ("リポジトリが非公開になっています",
                          "非公開だとGitHub Actionsの無料枠が月2,000分に減り、GitHub Pagesも無料プランでは使えません。公開に戻してください。")
    return out


def _ts(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


# ---------- GitHub API ----------

class GH:
    def __init__(self, repo: str, token: str):
        self.base, self.token = f"https://api.github.com/repos/{repo}", token

    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(self.base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                                              "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "stakewatch-watchdog"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}

    def runs(self, wf: str, n: int = 20) -> list[dict]:
        return self.call("GET", f"/actions/workflows/{wf}/runs?per_page={n}").get("workflow_runs", [])


def main() -> int:
    gh = GH(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
    now = dt.datetime.now(dt.timezone.utc)
    actions_url = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions"
    problems: dict[str, tuple[str, str]] = {}
    log: list[str] = []

    # 1. 週報
    sat = latest_saturday(now)
    mpath = f"data/sent/{sat.isoformat()}-weekly.json"
    marker = json.load(open(mpath)) if os.path.exists(mpath) else None
    weekly_runs = gh.runs("weekly.yml", 30)
    action, why = decide_weekly(now, marker, weekly_runs)
    log.append(f"weekly: {action} — {why}")
    if action == "retry":
        gh.call("POST", "/actions/workflows/weekly.yml/dispatches",
                {"ref": "main", "inputs": {"mode": "weekly", "end_date": sat.isoformat()}})
    elif action == "alert":
        problems[f"weekly-{sat}"] = (f"{sat} の週報を送れませんでした",
                                     f"{why}。自動で{MAX_WEEKLY_ATTEMPTS}回まで再実行しましたが成功しませんでした。"
                                     f"GitHubやEDINETの障害が続いている可能性があります。来週の号は通常どおり自動で実行されます。\n\n実行履歴: {actions_url}/workflows/weekly.yml")
    elif action == "stopped":
        problems[f"weekly-{sat}"] = (f"{sat} の週報は安全装置で配信を止めました",
                                     f"理由: {why}\n\n誤ったデータを送らないための停止です。サイトには検証を通った報告だけが載っています。"
                                     f"抽出の修正が必要な可能性があるので、Claudeに「週報が安全装置で止まった」と伝えてください。\n\n実行履歴: {actions_url}/workflows/weekly.yml")

    # 2-3. 失敗の再実行と、連続失敗の通知
    for wf, label in WORKFLOWS.items():
        runs = weekly_runs if wf == "weekly.yml" else gh.runs(wf)
        latest = next((r for r in runs if r.get("status") == "completed"), None)
        if latest and should_rerun(latest, now):
            try:
                gh.call("POST", f"/actions/runs/{latest['id']}/rerun-failed-jobs")
                log.append(f"{wf}: re-ran failed run {latest['id']}")
            except urllib.error.HTTPError as e:
                log.append(f"{wf}: rerun refused ({e.code})")
        if consecutive_failures(runs):
            problems[f"failing-{wf}"] = (f"「{label}」が3回続けて失敗しています",
                                         f"自動の再実行でも直っていません。原因の調査が必要です。Claudeに「{label}が失敗し続けている」と伝えてください。\n\n実行履歴: {actions_url}/workflows/{wf}")

    # 5. 長期間更新がないと定期実行が止まる（公開リポジトリは60日）。止まっていたら再開する
    for w in gh.call("GET", "/actions/workflows").get("workflows", []):
        if w.get("state") == "disabled_inactivity":
            try:
                gh.call("PUT", f"/actions/workflows/{w['id']}/enable")
                log.append(f"re-enabled {w['path']}")
            except urllib.error.HTTPError as e:
                problems[f"disabled-{os.path.basename(w['path'])}"] = (f"定期実行「{w['name']}」が停止しています",
                                                                      f"自動で再開できませんでした（{e.code}）。Actions画面の該当ワークフローで「Enable workflow」を押してください。\n\n{actions_url}")

    # 4. 無料枠
    problems.update(quota_problems(latest_subscribers(), gh.call("GET", "")))

    sync_issues(gh, problems, log)
    summary = "\n".join(["## 見張り役（watchdog）", ""] + [f"- {x}" for x in log] + [f"- 問題: {t}" for t, _ in problems.values()])
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(summary + "\n")
    return 0


def sync_issues(gh: GH, problems: dict[str, tuple[str, str]], log: list[str]) -> None:
    """問題ごとに Issue を1つだけ開き、解消したものは閉じる。タイトル先頭の [key] で対応づける。"""
    try:
        gh.call("POST", "/labels", {"name": LABEL, "color": "d73a4a"})
    except urllib.error.HTTPError:
        pass  # 既にある
    open_issues = gh.call("GET", f"/issues?state=open&labels={urllib.parse.quote(LABEL)}&per_page=100")
    by_key = {}
    for i in open_issues:
        t = i.get("title", "")
        if t.startswith("[") and "]" in t:
            by_key[t[1:t.index("]")]] = i
    for key, (title, body) in problems.items():
        if key in by_key:
            continue
        gh.call("POST", "/issues", {"title": f"[{key}] {title}", "labels": [LABEL],
                                    "body": f"{body}\n\n{OWNER_MENTION}\n\n---\nこの Issue は見張り役が自動で作成しました。解消すると自動で閉じます。"})
        log.append(f"opened issue: {key}")
    for key, issue in by_key.items():
        if key not in problems:
            gh.call("POST", f"/issues/{issue['number']}/comments", {"body": "解消を確認したので自動で閉じます。"})
            gh.call("PATCH", f"/issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
            log.append(f"closed issue: {key}")


if __name__ == "__main__":
    sys.exit(main())
