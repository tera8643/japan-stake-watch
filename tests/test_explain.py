import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import explain


def item(ratio, prev, change, flag=False, d="2026-12-10", filer="Fund A", code="1111", purpose="Pure investment"):
    return {"ratio": ratio, "ratio_prev": prev, "change": change, "activist_flag": flag, "is_amendment": False,
            "submitted": d + " 09:00", "filer": filer, "code": code, "issuer": "Co", "purpose": purpose}


def test_meaning_thresholds():
    assert explain.meaning(item(6.0, None, None)).startswith("A first filing")
    assert "major shareholder" in explain.meaning(item(11.0, 9.0, 2.0))
    assert explain.meaning(item(34.0, 30.0, 4.0)).startswith("Now above one third")
    assert explain.meaning(item(4.0, 6.0, -2.0)).startswith("Now below 5%")
    assert explain.meaning(item(7.0, 6.5, 0.5)) is None
    assert "proposals" in explain.meaning(item(7.0, 6.5, 0.5, flag=True))


def test_developing_picks_building_and_skips_client_money():
    s = [item(5.5, None, None, flag=True, d="2026-10-01"), item(7.0, 5.5, 1.5, flag=True, d="2026-11-01"),
         item(9.0, 7.0, 2.0, flag=True, d="2026-12-10")]
    am = [dict(i, filer="Asset Mgr", code="2222", purpose="Pure investment for clients (asset manager)") for i in s]
    out = explain.developing(s + am, "2026-12-18")
    assert [d["code"] for d in out] == ["1111"]
    assert out[0]["next"][0] == 10.0 and abs(out[0]["start"] - 5.5) < 1e-9


def test_ladder_svg_escapes_names():
    svg = explain.ladder_svg([("<b>x</b>", 12.0)])
    assert "<b>x" not in svg and "&lt;b&gt;" in svg


def test_reader_questions(tmp_path):
    import questions, json
    p = tmp_path / "q.json"
    p.write_text(json.dumps([{"date": "2026-12-20", "q": "Why <b>?", "a": "See [guide](https://x.example/g)."}, {"date": "2026-12-21", "q": "No answer yet"}]))
    qs = questions.load(str(p))
    assert len(qs) == 1
    assert questions.email_md("https://s", qs, "2026-12-26")[0] == "## A reader asks"
    assert questions.email_md("https://s", qs, "2027-02-01") == []
    body = questions.page_body("https://s", qs)
    assert "Why &lt;b&gt;?" in body and "href='https://x.example/g'" in body
    assert "reader-question" in questions.ask_box("https://s", "home")


def test_japanese_meaning_and_names():
    import ja
    i = item(34.0, 30.0, 4.0)
    assert ja.meaning(i).startswith("3分の1を超えた")
    i2 = dict(item(6.0, None, None), issuer_ja="株式会社テスト", filer_ja="テスト投資", url="https://x")
    assert ja.co(i2) == "株式会社テスト" and ja.filer(i2) == "テスト投資"
    assert "新規5%超" in ja.rows("https://s", [i2])


def test_email_has_meaning_and_developing():
    import stakewatch as sw
    s = [item(5.5, None, None, flag=True, d="2026-10-01"), item(7.0, 5.5, 1.5, flag=True, d="2026-11-01"),
         item(9.0, 7.0, 2.0, flag=True, d="2026-12-10")]
    for n, i in enumerate(s):
        i.update(doc_id=f"D{n}", url="https://x", issuer_ja=None, is_amendment=False, check=None)
    dev = explain.developing(s, "2026-12-18")
    md = sw.render([s[-1]], "week ending 2026-12-12", developing=dev)
    assert "## Developing" in md and "Next mark: 10% (10.0%), 1.0 points away" in md
    assert "*The filer reserves the right" in md
