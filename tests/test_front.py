import json, os, re, sys

sys.path.insert(0, "src")


def _it(n, **kw):
    d = {"doc_id": f"D{n}", "submitted": "2026-12-23 10:00", "filer": f"Holder {n} Co., Ltd.", "filer_edinet": f"E{n}", "issuer": f"Issuer {n} Corporation",
         "code": f"10{n:02d}", "ratio": 6.0, "ratio_prev": None, "change": None, "purpose": "Pure investment", "activist_flag": False,
         "is_amendment": False, "url": "https://example.invalid/x"}
    d.update(kw)
    return d


WEEK = [_it(1, ratio=7.8, activist_flag=True), _it(2, ratio=17.5, ratio_prev=15.1, change=2.4, activist_flag=True),
        _it(3, ratio=90.1, ratio_prev=29.2, change=60.9), _it(4, ratio=0.0, ratio_prev=45.9, change=-45.9), _it(5, ratio=95.0)]


def test_next_saturday_moves_on_only_after_the_edition_is_sent(tmp_path):
    import front
    root = str(tmp_path)
    assert front.next_saturday(root, "2026-12-28") == "2027-01-02"
    assert front.next_saturday(root, "2026-12-27") == "2027-01-02"
    assert front.next_saturday(root, "2027-01-02") == "2027-01-02"  # 土曜の朝、まだ送っていない
    os.makedirs(tmp_path / "sent")
    (tmp_path / "sent" / "2027-01-02-weekly.json").write_text('{"status": "sent"}')
    assert front.next_saturday(root, "2027-01-02") == "2027-01-09"


def test_sample_edition_is_the_last_one_actually_sent(tmp_path):
    import front
    os.makedirs(tmp_path / "sent")
    (tmp_path / "sent" / "2026-12-19-weekly.json").write_text('{"status": "sent"}')
    (tmp_path / "sent" / "2026-12-26-weekly.json").write_text('{"status": "stopped"}')
    weeks = {"2026-12-19": WEEK, "2026-12-26": WEEK, "2027-01-02": WEEK}
    assert front.edition(str(tmp_path), weeks, [], "2026-12-28")["wk"] == "2026-12-19"
    assert front.edition(str(tmp_path / "none"), weeks, [], "2026-12-28")["wk"] == "2026-12-26"  # 記録が無ければ終わった最新の週
    assert front.edition(str(tmp_path), {}, [], "2026-12-28") is None


def test_sample_shows_buyers_and_sellers_that_are_in_the_email(tmp_path):
    import front, stakewatch
    ed = front.edition(str(tmp_path), {"2026-12-26": WEEK}, [], "2026-12-28")
    assert [front._kind(i) for i in ed["picks"]] == ["new", "up", "crossed", "out"]
    got = []
    stakewatch.highlights(WEEK, picked=got)
    assert all(i in got for i in ed["picks"])  # メールに載る報告だけを見本に出す
    h = front.peek("https://x.invalid", ed)
    assert "Holder 1</b> discloses a stake in" in h and "Now above 90%" in h and "sells out of" in h
    assert "2 filers that may make proposals" in h and ed["moves"] == 3
    assert "0%" in front.peek("https://x.invalid", ed, "ja")


def test_short_drops_only_the_legal_suffix():
    import front
    assert front.short("YAMADA HOLDINGS CO.,LTD.") == "YAMADA HOLDINGS"
    assert front.short("3D Investment Partners Pte. Ltd.") == "3D Investment Partners"
    assert front.short("Oasis Management Company Ltd.") == "Oasis Management"
    assert front.short("Incorporated") == "Incorporated" and front.short("Ginza") == "Ginza"


def test_front_page_puts_the_form_first_and_promises_only_what_the_email_has(tmp_path):
    import sitegen
    d = tmp_path / "data"; d.mkdir()
    (d / "2026-12-26-weekly.json").write_text(json.dumps(WEEK))
    out = tmp_path / "docs"
    sitegen.build(str(d), str(out), codelist="none")
    for fn in ("index.html", "ja/index.html"):
        t = (out / fn).read_text()
        body = t[t.index("<section class='hero"):]
        assert body.index("embed-subscribe") < body.index("class='newhere'") < body.index("class='peek'")
        assert t.count("id='subscribe'") == 1 and t.count("id='followhint'") <= 1
    # 週報に載るのは †の全件と上位の動き。全件がメールで届くとは書かない
    for fn in ("index.html", "company/1001.html", "tender-offers.html"):
        for box in re.findall(r"<div class='subscribe'>.*?</form>", (out / fn).read_text(), re.S):
            assert not re.search(r"every 5% filing", box, re.I), fn
    assert "すべての届け出を英語で" not in (out / "ja/index.html").read_text()
