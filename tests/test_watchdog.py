import datetime as dt, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import watchdog as wd
import stakewatch as sw

UTC = dt.timezone.utc


def t(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=UTC)


def run(created, status="completed", conclusion="failure", attempt=1, path=".github/workflows/weekly.yml"):
    return {"id": 1, "created_at": created + "Z", "status": status, "conclusion": conclusion, "run_attempt": attempt, "path": path}


def test_latest_saturday():
    assert wd.latest_saturday(t("2026-12-25T22:30:00")) == dt.date(2026, 12, 19)  # 土曜7:30 JST はまだ先週の号
    assert wd.latest_saturday(t("2026-12-26T00:30:00")) == dt.date(2026, 12, 26)  # 土曜9:30 JST
    assert wd.latest_saturday(t("2026-12-28T03:00:00")) == dt.date(2026, 12, 26)  # 月曜


def test_decide_weekly():
    now = t("2026-12-26T00:30:00")
    assert wd.decide_weekly(now, {"status": "sent"}, [])[0] == "ok"
    assert wd.decide_weekly(now, {"status": "stopped", "reason": "x"}, [])[0] == "stopped"
    assert wd.decide_weekly(now, None, [])[0] == "retry"  # 定期実行が起動しなかった
    assert wd.decide_weekly(now, None, [run("2026-12-25T22:05:00", status="in_progress")])[0] == "wait"
    assert wd.decide_weekly(now, None, [run("2026-12-25T22:05:00")])[0] == "retry"
    four = [run("2026-12-25T22:05:00")] * 4
    assert wd.decide_weekly(now, None, four)[0] == "alert"
    assert wd.decide_weekly(t("2026-12-27T16:00:00"), None, [])[0] == "alert"  # 月曜になったら古い号は送らない
    assert wd.decide_weekly(now, None, [run("2026-12-18T22:05:00")] * 9)[0] == "retry"  # 先週の実行は数えない


def test_should_rerun():
    now = t("2026-12-22T23:15:00")
    assert wd.should_rerun(run("2026-12-21T22:10:00"), now)  # 平日のデータ蓄積
    assert not wd.should_rerun(run("2026-12-21T22:10:00", attempt=2), now)
    assert not wd.should_rerun(run("2026-12-21T22:10:00", conclusion="success"), now)
    assert not wd.should_rerun(run("2026-12-19T22:10:00"), now)  # 古い
    assert not wd.should_rerun(run("2026-12-25T22:10:00"), t("2026-12-26T00:30:00"))  # 土曜の週報は別扱い
    assert wd.should_rerun(run("2026-12-25T22:10:00", path=".github/workflows/site.yml"), t("2026-12-26T00:30:00"))


def test_consecutive_failures():
    f, s = run("2026-12-21T00:00:00"), run("2026-12-21T00:00:00", conclusion="success")
    c = run("2026-12-21T00:00:00", conclusion="cancelled")
    assert wd.consecutive_failures([f, c, f, f])
    assert not wd.consecutive_failures([f, f, s, f])
    assert not wd.consecutive_failures([f, f])


def test_quota():
    assert "buttondown" in wd.quota_problems(80, {"size": 1})
    assert not wd.quota_problems(79, {"size": 1})
    assert "private" in wd.quota_problems(None, {"private": True})
    assert "repo-size" in wd.quota_problems(None, {"size": 800_000})


def test_baseline_and_volume_check():
    hist = [{"doc_id": f"d{w}-{k}", "submitted": (dt.date(2026, 12, 18) - dt.timedelta(days=7 * w)).isoformat() + " 15:00"}
            for w in range(1, 11) for k in range(100)]
    hist += hist[:50]  # 重複保存は数えない
    base = sw.weekly_baseline(hist, dt.date(2026, 12, 19))
    assert base == 100
    try:
        sw.quality_check(20, [{"check": None}] * 20, baseline=base)
        assert False
    except sw.QualityError as e:
        assert e.transient
    sw.quality_check(80, [{"check": None}] * 80, baseline=base)
    assert sw.weekly_baseline(hist[:300], dt.date(2026, 12, 19)) is None  # 8週未満は判定しない


def test_quality_error_kinds():
    try:
        sw.quality_check(100, [{"check": "ratio out of range"}] + [{"check": None}] * 99)
    except sw.QualityError as e:
        assert not e.transient
    try:
        sw.quality_check(100, [{"check": None}] * 50)  # 半分しか取得できなかった
    except sw.QualityError as e:
        assert e.transient


def test_indexnow_recent_urls():
    import indexnow
    sm = ("<urlset><url><loc>https://x/a.html</loc><lastmod>2026-12-19</lastmod></url>"
          "<url><loc>https://x/b.html</loc><lastmod>2025-01-01</lastmod></url><url><loc>https://x/c.html</loc></url></urlset>")
    assert indexnow.recent_urls(sm, today=dt.date(2026, 12, 20)) == ["https://x/a.html"]
