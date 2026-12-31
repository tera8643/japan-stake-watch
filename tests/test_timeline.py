"""2026-12-30 の照合（公開中の70件をEDINETの原文と突き合わせた）で見つけた誤りの再発防止。割合や日付は実際の報告の形に合わせてある。"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import stakewatch as sw, timeline

RATIO, PREV = "jplvh_cor:HoldingRatioOfShareCertificatesEtc", "jplvh_cor:HoldingRatioOfShareCertificatesEtcPerLastReport"
ME, J1 = "FilerLargeVolumeHolder1Member", "FilerLargeVolumeHolder2Member"


def row(eid, value, member=""):
    return {"要素ID": eid, "項目名": "x", "コンテキストID": "FilingDateInstant" + (f"_jplvh010000-lvh_E1-000{member}" if member else ""), "値": value}


def meta(desc="変更報告書", code="350", **kw):
    return {"docID": "S1", "docTypeCode": code, "docDescription": desc, "filerName": "提出者株式会社", "edinetCode": "E1",
            "submitDateTime": "2026-12-21 10:00", **kw}


ISSUER = [row("jplvh_cor:NameOfIssuer", "対象株式会社"), row("jplvh_cor:SecurityCodeOfIssuer", "44170")]


def rep(doc, day, ratio, prev=None, amend=False, **kw):
    return {"doc_id": doc, "submitted": f"{day} 10:00", "filer": "Holder Ltd", "filer_edinet": "E1", "issuer": "Acme Inc", "code": "1111", "ratio": ratio,
            "ratio_prev": prev, "change": None if prev is None else round(ratio - prev, 2), "purpose": "Pure investment", "activist_flag": False,
            "is_amendment": amend, "url": "https://x", **kw}


def test_total_below_one_holders_own_ratio():
    """新株予約権を持つ保有者は、本人の割合（29.96%）が共同保有の合計（23.49%）より大きく書かれることがある。合計を載せる。"""
    x = sw.extract(ISSUER + [row(RATIO, "0.2996", ME), row(PREV, "0.3087", ME), row(RATIO, "0.0000", J1), row(PREV, "0.0000", J1),
                             row(RATIO, "0.2349"), row(PREV, "0.2398")])
    i = sw.summarize(meta(), x)
    assert (i["ratio"], i["ratio_prev"], i["change"]) == (23.49, 23.98, -0.49)


def test_cover_title_says_change_report():
    """書類一覧では大量保有報告書、表紙は「大量保有変更報告書」。「新規5%超」にせず、前回の割合が分からなければ保留にする。"""
    x = sw.extract(ISSUER + [row("jplvh_cor:DocumentTitleCoverPage", "大量保有変更報告書"), row(RATIO, "0.1327", ME), row(PREV, "－", ME)])
    i = sw.summarize(meta("大量保有報告書"), x)
    assert i["kind"] == "change" and sw.check_item(i) == "change report without a previous stake"
    assert sw.doc_kind("訂正報告書（大量保有報告書・変更報告書）", "") is None
    assert sw.doc_kind("変更報告書 No.10（2026年12月24日付け訂正報告書の添付インラインXB", "訂正報告書（大量保有報告書・変更報告書）") == "change"
    assert sw.doc_kind("大量保有報告書", "大量保有報告書（特例対象株券等）") == "initial"


def test_event_date_and_corrected_document_are_recorded():
    x = sw.extract(ISSUER + [row(RATIO, "0.3329"), row("jplvh_cor:DateWhenFilingRequirementAroseCoverPage", "2026-12-17"),
                             row("jpdei_cor:IdentificationOfDocumentSubjectToAmendmentDEI", "S100ZO0X")])
    i = sw.summarize(meta("訂正報告書（大量保有報告書・変更報告書）", "360"), x)
    assert i["event"] == "2026-12-17" and i["amends"] == "S100ZO0X" and i["v"] == sw.EXTRACT_V
    assert "amends" not in sw.summarize(meta(), x)


def test_correction_of_an_old_report_is_not_the_latest_stake(tmp_path):
    """12/8に全売却と報告した提出者が、12/15に古い報告（11.41%）を訂正した。最新の保有割合は0%のまま。"""
    import sitegen
    items = [rep("A", "2026-10-05", 11.51, 9.0), rep("B", "2026-12-08", 0.0, 11.51), rep("C", "2026-12-15", 11.41, 9.0, True, amends="A")]
    d = tmp_path / "data" / "filings"
    d.mkdir(parents=True)
    json.dump(items, open(d / "2026-12-backfill.json", "w"))
    sitegen.build(str(d), str(tmp_path / "docs"), codelist="none")
    page = (tmp_path / "docs" / "company" / "1111.html").read_text()
    assert "No filer currently reports a stake of 5% or more" in page
    assert "corrects the report filed 2026-10-05" in page and "11.41%" in page  # 一覧には、何の訂正かを添えて残す


def test_correction_of_the_latest_report_replaces_its_figure():
    items = [rep("A", "2026-05-15", 50.39, 48.0), rep("C", "2026-12-28", 47.33, 48.0, True, amends="A")]
    timeline.annotate(items)
    assert max(items, key=timeline.seq)["ratio"] == 47.33
    assert timeline.current(items[0])["ratio"] == 47.33 and timeline.current(items[0])["change"] == -0.67
    json.dumps(timeline.plain(items))  # 保存できる形に戻せる
    first = [rep("A", "2026-04-30", 5.90), rep("C", "2026-05-15", 5.97, 0.0, True, amends="A")]
    timeline.annotate(first)
    assert timeline.current(first[0])["ratio"] == 5.97 and timeline.current(first[0])["change"] is None  # 新規のまま


def test_corrections_without_a_recorded_target():
    """番号を記録していない古いデータは、割合の一致する報告の訂正とみなす。一致するものが無ければ最新にしない。"""
    items = [rep("A", "2026-01-10", 6.0, 5.0), rep("B", "2026-02-10", 8.0, 6.0), rep("C", "2026-03-10", 6.0, 5.0, True), rep("D", "2026-03-11", 9.9, 3.0, True)]
    timeline.annotate(items)
    assert items[2]["_of"]["doc_id"] == "A" and "_of" not in items[3]
    assert max(items, key=timeline.seq)["doc_id"] == "B"
    first = [rep("A", "2026-02-20", 8.04), rep("B", "2026-03-14", 94.86, None, True)]  # 初めての報告の割合そのものを直した例
    timeline.annotate(first)
    assert first[1]["_of"]["doc_id"] == "A" and max(first, key=timeline.seq)["ratio"] == 94.86


def test_report_filed_years_late_is_placed_at_its_own_date():
    """2022年12月時点の保有が2026年6月に提出された例。新しい報告より前に置き、注目点にも載せない。"""
    late = rep("L", "2026-06-09", 6.77, 7.53, event="2022-12-30")
    items = [rep("A", "2026-03-23", 4.08, 5.12, event="2026-03-16"), late]
    timeline.annotate(items)
    assert max(items, key=timeline.seq)["doc_id"] == "A" and timeline.note(late) == "filed late: stake as of 2022-12-30"
    assert sw.highlights([late]) == []


def test_mistyped_year_does_not_send_a_report_to_the_past():
    items = [rep("A", "2026-08-12", 8.24, 8.46, event="2026-08-05"), rep("B", "2026-09-16", 9.30, 8.24, event="2025-09-09")]
    timeline.annotate(items)
    assert max(items, key=timeline.seq)["doc_id"] == "B" and "_late" not in items[1]


def test_corrections_are_not_counted_as_new_positions():
    items = [rep("A", "2026-12-21", 6.0), rep("B", "2026-12-22", 7.0, 6.0), rep("C", "2026-12-22", 6.1, None, True, amends="A")]
    assert timeline.moves(items) == (1, 1, 0, 1)
    md = sw.render(items, "week ending 2026-12-26")
    assert "**1** new 5%+ positions, **1** increases, **0** decreases, **1** correction to earlier reports" in md


def test_next_report_may_quote_the_figure_before_or_after_the_correction():
    base = [rep("A", "2026-03-05", 11.92, 10.79), rep("C", "2026-12-16", 12.91, 10.79, True, amends="A")]
    for quoted, noted in ((11.92, False), (12.91, False), (20.0, True)):
        b = rep("B", "2026-12-20", 13.75, quoted)
        sw.consistency_notes([b], [dict(i) for i in base])
        assert ("note" in b) is noted


def _zip(*texts, name="XBRL/PublicDoc/0000000_header_x_ixbrl.htm"):
    import io, zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("XBRL/PublicDoc/x.xsd", "報告書を取り下げ")
        for n, t in enumerate(texts):
            z.writestr(name.replace("x_", f"{n}_"), f"<html><body><p>{t}</p></body></html>")
    return b.getvalue()


def test_withdrawal_is_read_from_the_text_of_the_correction():
    """取り下げの文はCSVに入らない。本文のHTMLで見分ける。言い回しは実際の訂正報告書4件の形に合わせてある。"""
    yes = ["提出者の記載に誤りがあったため、当該<span>報告書</span>を一旦取り\n下げた上で、同日中に再提出する予定です。",
           "変更報告書No.19につきましては、提出事由に該当しないため取下げいたします。", "当該報告書を取り下げさせていただきます。", "上記の変更報告書No.3を撤回します。"]
    no = ["変更報告書No.2の保有割合を次のとおり訂正します。", "変更報告書に記載した株主提案を取り下げました。", "大量保有報告書の提出後、公開買付けの撤回がありました。",
          "報告書を訂正します。発行者への申入れは取り下げました。"]
    assert [sw.says_withdrawn(_zip("表紙", t)) for t in yes] == [True] * 4
    assert [sw.says_withdrawn(_zip("表紙", t)) for t in no] == [False] * 4


def test_withdrawal_check_failure_is_left_for_the_next_run(monkeypatch):
    import backfill
    a = rep("C", "2026-06-17", 10.0, 8.71, True, amends="A")
    monkeypatch.setattr(sw, "_get", lambda url: _zip())  # HTMLが無い
    sw.note_withdrawal(a, "k")
    assert "withdraws" not in a and backfill.needs_withdrawal_check(a)
    monkeypatch.setattr(sw, "_get", lambda url: _zip("当該報告書を取り下げます。"))
    sw.note_withdrawal(a, "k")
    assert a["withdraws"] is True and not backfill.needs_withdrawal_check(a)
    b = rep("B", "2026-06-17", 10.0, 8.71)
    sw.note_withdrawal(b, "k")
    assert "withdraws" not in b and not backfill.needs_withdrawal_check(b)
    tried = []
    monkeypatch.setattr(sw, "_get", lambda url: tried.append(url) or b"not a zip")
    monkeypatch.setattr(sw, "_WD_FAILS", [0])
    for _ in range(9):
        sw.note_withdrawal(rep("D", "2026-06-17", 10.0, 8.71, True), "k")
    assert len(tried) == 3  # 続けて失敗したら、その回は試すのをやめる


def test_withdrawn_holder_is_not_listed_next_to_the_right_one(tmp_path):
    """提出者を書き間違えた報告を取り下げ、正しい提出者で出し直した（2026年6月のフィデリティ）。同じ保有を2社分として載せない。"""
    import sitegen
    wrong = rep("A", "2026-01-10", 10.0, 8.71)
    gone = rep("B", "2026-06-17", 10.0, 8.71, True, amends="A", withdraws=True)
    right = {**rep("C", "2026-06-17", 10.0, 8.71, event="2026-01-05"), "filer": "Right Holder LLC", "filer_edinet": "E2"}
    d = tmp_path / "data" / "filings"
    d.mkdir(parents=True)
    json.dump([wrong, gone, right], open(d / "2026-06-backfill.json", "w"))
    sitegen.build(str(d), str(tmp_path / "docs"), codelist="none")
    page = (tmp_path / "docs" / "company" / "1111.html").read_text()
    assert "Right Holder LLC" in page and "Holder Ltd" not in page


def test_withdrawal_of_a_correction_reaches_the_original():
    items = {"A": rep("A", "2026-06-01", 9.0, 8.0), "B": rep("B", "2026-06-02", 9.1, 8.0, True, amends="A"),
             "C": rep("C", "2026-06-03", 9.1, 8.0, True, amends="B", withdraws=True), "D": rep("D", "2026-06-20", 7.0, 8.0)}
    sw.fill_previous(list(items.values()), [])
    assert [sw.check_item(items[k]) for k in "ABCD"] == ["withdrawn on EDINET", "withdrawn on EDINET", "withdraws an earlier report", None]
    # 取り下げが多い週（まとめて出し直した週）を、抽出の不具合と取り違えて配信を止めない
    week = [{**i, "check": sw.check_item(i)} for i in items.values()]
    sw.quality_check(4, week)


def test_backfill_goes_round_again_only_for_unchecked_corrections(tmp_path, monkeypatch):
    import backfill, datetime as dt
    monkeypatch.chdir(tmp_path)
    os.makedirs("data/filings")
    v = {"v": sw.EXTRACT_V}
    json.dump([rep("A", "2026-12-10", 6.0, 5.0, **v), rep("B", "2026-12-11", 6.1, 5.0, True, amends="A", **v)], open("data/filings/2026-12-backfill.json", "w"))
    json.dump({"next": "2026-12-09", "days": 0, "filings": 0, "no_csv_days": 0}, open(backfill.STATE, "w"))
    monkeypatch.setattr(sw, "withdrawn", lambda d, k: set())
    metas = {"2026-12-10": [{"docID": "A"}], "2026-12-11": [{"docID": "B"}]}
    monkeypatch.setattr(sw, "list_filings", lambda d, k: metas.get(d, []))
    monkeypatch.setattr(sw, "fetch_csv_rows", lambda d, k: (_ for _ in ()).throw(AssertionError("no need to fetch the CSV again")))
    monkeypatch.setattr(sw, "_get", lambda url: _zip("当該報告書を取り下げます。"))
    monkeypatch.setattr(backfill.time, "sleep", lambda s: None)
    st = backfill.run("k", dt.date(2026, 12, 12), 1, 3)
    assert st["next"] == "2026-12-11" and st["pass"] == 2 and "done" not in st
    st = backfill.run("k", dt.date(2026, 12, 12), 1, 3)
    assert st["done"] and st["amendments_checked"] == 1
    assert {i["doc_id"]: i.get("withdraws") for i in json.load(open("data/filings/2026-12-backfill.json"))} == {"A": None, "B": True}


def test_purposes_that_were_left_as_other():
    """2回目の照合（2026-12-31）で「Other」のままだった保有目的。文は実際の報告の形に合わせてある。"""
    asset = "Pure investment for clients (asset manager)"
    assert sw.purpose_en("顧客の財産を信託証書および契約等に基づき運用するために保有。しかしながら、当該保有証券の名義人は弊社ではなく") == asset
    assert sw.purpose_en("投資運用契約に基づく、運用の目的での保有。") == asset
    assert sw.purpose_en("経営支配権の取得(未公開時より保有)") == "Management participation"
    assert sw.purpose_en("安定保有を目的としております。") == "Long-term stable shareholding"
    assert sw.purpose_en("提出者は、従前は、経営関与を保有目的としておりました。") == "Other (see original filing)"


def test_correction_shows_the_date_it_states():
    """3回目の照合（2026-12-31）: 訂正報告書の「いつの時点か」が、訂正を出した日や、訂正前の日付になっていた。"""
    # 元の報告を記録していない訂正（収録期間より前の報告の訂正）
    old = rep("A", "2026-03-31", 54.5, 57.07, True, amends="GONE", event="2023-12-05")
    # 報告義務発生日を書き直した訂正。元の報告の行は、提出されたときの日付のまま
    first, fixed = rep("B", "2025-01-31", 14.66, 15.81, event="2025-01-30"), rep("C", "2025-02-06", 15.81, 15.81, True, amends="B", event="2024-11-28")
    timeline.annotate([old])
    assert timeline.as_of(old) == "2023-12-05"
    timeline.annotate([first, fixed])
    assert (timeline.as_of(first), timeline.as_of(fixed)) == ("2025-01-30", "2024-11-28")
    assert timeline.note(fixed) == "corrects the report filed 2025-01-31 (stake as of 2024-11-28)"


def test_year_typo_fixed_by_a_correction_keeps_the_report_in_order():
    """報告義務発生日の年を書き間違え、訂正で直した報告は、遅れて出た昔の報告として扱わない。"""
    before = rep("A", "2026-02-01", 8.0, 7.0, event="2026-01-28")
    typo = rep("B", "2026-05-11", 0.0, 5.47, event="2025-04-18")
    fix = rep("C", "2026-06-17", 3.85, 5.47, True, amends="B", event="2026-04-15")
    timeline.annotate([before, typo, fix])
    assert timeline.seq(typo) > timeline.seq(before) and not timeline.note(typo)
    assert max([before, typo, fix], key=timeline.seq) is fix and timeline.as_of(fix) == "2026-04-15"
