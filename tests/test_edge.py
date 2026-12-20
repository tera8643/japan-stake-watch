import datetime as dt, json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import names, tob, edge, stakewatch as sw


class FakeNames(names.Names):
    def __init__(self):
        super().__init__(codelist="", cache="/nonexistent.json", override="/nonexistent.csv")
        self.edinet_by_code = {"9999": "E99999", "8888": "E88888"}
        self.ja_by_code = {"9999": "サンプル工業株式会社", "8888": "テスト商事株式会社"}
        self.en_by_code = {"9999": "Sample Industries Co., Ltd."}
        self.en_by_edinet = {"E11111": "Bidder Holdings K.K."}


def meta(doc, typ, filer_ed, subj, when="2026-12-15 15:00", name="株式会社ビッダー"):
    return {"docID": doc, "docTypeCode": typ, "edinetCode": filer_ed, "subjectEdinetCode": subj, "filerName": name,
            "submitDateTime": when, "withdrawalStatus": "0"}


def test_tob_from_meta_and_deals():
    nm = FakeNames()
    launch = tob.from_meta(meta("S1", "240", "E11111", "E99999", "2026-12-01 15:00"), nm)
    assert launch["code"] == "9999" and launch["target"] == "Sample Industries Co., Ltd." and launch["bidder"] == "Bidder Holdings K.K."
    assert launch["kind"] == "launched" and not launch["self_tender"]
    result = tob.from_meta(meta("S2", "270", "E11111", "E99999", "2026-12-20 15:00"), nm)
    self_t = tob.from_meta(meta("S3", "240", "E88888", "E88888", name="テスト商事株式会社"), nm)
    assert self_t["self_tender"] and self_t["target"] == "テスト商事株式会社"
    assert tob.from_meta(meta("S4", "350", "E11111", "E99999"), nm) is None  # 大量保有は対象外
    assert tob.from_meta(meta("S5", "240", "E11111", ""), nm) is None        # 対象不明は記録しない
    ds = tob.deals([launch, result, self_t])
    d = [x for x in ds if x["code"] == "9999"][0]
    assert d["launched"] == "2026-12-01" and tob.status(d).startswith("Completed")
    md = "\n".join(tob.render_md([launch, result, self_t], "https://x"))
    assert "Result reported" in md and "self-tender" in md


def test_tob_save_load_dedup():
    nm = FakeNames()
    with tempfile.TemporaryDirectory() as d:
        a = tob.from_meta(meta("S1", "240", "E11111", "E99999"), nm)
        assert tob.save([a], d) == 1 and tob.save([a], d) == 0
        assert tob.save([a], d, suffix="-bf") == 1  # 別ファイルにも書けるが、読み込み時に重複は除く
        assert len(tob.load(d)) == 1


def test_tob_backfill_walks_back_and_stops():
    nm = FakeNames()
    calls = []

    def fake_list(day, key):
        calls.append(day)
        return [meta("T" + day, "240", "E11111", "E99999", day + " 10:00")]
    with tempfile.TemporaryDirectory() as d:
        cwd = os.getcwd(); os.chdir(d)
        try:
            st = tob.backfill("k", dt.date(2026, 12, 20), fake_list, nm, budget_sec=60, target_days=5, state_path="s.json")
            assert st["done"] and len(calls) == 5 and len(tob.load()) == 5
            st = tob.backfill("k", dt.date(2026, 12, 20), fake_list, nm, state_path="s.json")
            assert len(calls) == 5  # 完了後は呼ばない
        finally:
            os.chdir(cwd)


def test_render_includes_tob_section():
    nm = FakeNames()
    t = tob.from_meta(meta("S1", "240", "E11111", "E99999"), nm)
    md = sw.render([], "week ending 2026-12-19", tob_items=[t])
    assert "Tender offers filed this week" in md
    assert "Tender offers" not in sw.render([], "week ending 2026-12-19")


def test_activist_families():
    assert edge.family_of({"filer": "City Index Eleventh Co., Ltd.", "filer_ja": "株式会社シティインデックスイレブンス"}) == "murakami"
    assert edge.family_of({"filer": "Reno, Inc.", "filer_ja": "株式会社レノ"}) == "murakami"
    assert edge.family_of({"filer": "RENOVA, Inc.", "filer_ja": "株式会社レノバ"}) is None  # 似た名前を誤って含めない
    assert edge.family_of({"filer": "Oasis Management Company Ltd."}) == "oasis"
    assert edge.family_of({"filer": "NIPPON ACTIVE VALUE FUND PLC"}) == "dalton-navf"
    assert edge.family_of({"filer": "Nomura Securities Co., Ltd.", "filer_ja": "野村證券株式会社"}) is None
    assert edge.family_of({"filer": "Murakami Kaihatsu", "filer_ja": "村上開発株式会社"}) is None
