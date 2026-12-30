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
