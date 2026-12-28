import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
import subscribers  # noqa: E402


def test_report_shows_counts_only_and_never_personal_data():
    subs = [{"type": "regular", "email_address": "reader@example.com", "creation_date": "2026-12-27T16:30:00Z",
             "referrer_url": "https://buttondown.com/JapanOwnershipLedger", "metadata": {"question": "secret question"}},
            {"type": "regular", "email_address": "b@example.com", "creation_date": None}]
    out = "\n".join(subscribers.report({"regular": subs, "unactivated": []}))
    assert "regular（確認済み）: 2人" in out and "unactivated（確認メール未クリック）: 0人" in out
    assert "登録日 2026-12-28: 1人" in out and "登録日 不明: 1人" in out   # 日本時間の日付
    assert "site=buttondown.com" in out
    assert "@" not in out and "secret" not in out
