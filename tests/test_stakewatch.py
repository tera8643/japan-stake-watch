import io, os, sys, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import stakewatch as sw

HEADER = "要素ID\t項目名\tコンテキストID\t相対年度\t連結・個別\t期間・時点\tユニットID\t単位\t値\n"
ROWS = [
    ("jplvh_cor:NameOfIssuer", "発行者の名称", "サンプル工業株式会社"),
    ("jplvh_cor:SecurityCodeOfIssuer", "証券コード", "99990"),
    ("jplvh_cor:HoldingRatioOfShareCertificatesEtc", "株券等保有割合", "0.0812"),
    ("jplvh_cor:HoldingRatioOfShareCertificatesEtcPerLastReport", "直前の報告書に記載された株券等保有割合", "0.0655"),
    ("jplvh_cor:PurposeOfHolding", "保有目的", "投資及び状況に応じて経営陣への助言、重要提案行為等を行うこと"),
]


def make_zip():
    body = HEADER + "".join(f"{a}\t{b}\tFilingDateInstant\t当期\t\t時点\t\t\t{c}\n" for a, b, c in ROWS)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("XBRL_TO_CSV/jplvh.csv", body.encode("utf-16"))
    return buf.getvalue()


def test_pipeline_end_to_end():
    x = sw.extract(sw.parse_csv_zip(make_zip()))
    assert x["issuer"] == "サンプル工業株式会社"
    meta = {"docID": "S100TEST", "docTypeCode": "350", "filerName": "Sample Capital", "submitDateTime": "2026-12-11 15:00"}
    item = sw.summarize(meta, x)
    assert item["code"] == "9999"
    assert abs(item["ratio"] - 8.12) < 1e-9 and item["change"] == 1.57
    assert item["activist_flag"] is True
    md = sw.render([item], "week ending 2026-12-11")
    assert "†" in md and "+1.57pt" in md and "Public Data License 1.0" in md and "may make proposals" in md


def test_purpose_mapping():
    assert sw.purpose_en("純投資") == "Pure investment"
    assert sw.purpose_en("政策投資") .startswith("Strategic")
    assert sw.purpose_en("その他") .startswith("Other")


def test_quality_guard():
    import pytest
    with pytest.raises(sw.QualityError):
        sw.quality_check(0, [])
    with pytest.raises(sw.QualityError):
        sw.quality_check(10, [{"ratio": 5.0, "issuer": "A"}])
    sw.quality_check(1, [{"ratio": 5.0, "issuer": "A"}])


def test_site_build(tmp_path):
    import json
    import sitegen
    x = sw.extract(sw.parse_csv_zip(make_zip()))
    item = sw.summarize({"docID": "S1", "docTypeCode": "350", "filerName": "F", "submitDateTime": "2026-12-11 15:00"}, x)
    d = tmp_path / "data"; d.mkdir()
    (d / "a.json").write_text(json.dumps([item, item], ensure_ascii=False))
    assert sitegen.build(str(d), str(tmp_path / "docs")) == 1
    assert "8.12%" in (tmp_path / "docs" / "company" / "9999.html").read_text()
    assert "sitemap" in (tmp_path / "docs" / "robots.txt").read_text()


def test_joint_holders_take_total_and_negative_proposal():
    rows = [{"要素ID": "jplvh_cor:HoldingRatioOfShareCertificatesEtc", "項目名": "株券等保有割合", "値": v} for v in ("0.1386", "0.0238", "0.1624")]
    rows += [{"要素ID": "jplvh_cor:ActOfMakingImportantProposalEtc", "項目名": "重要提案行為等", "値": "該当事項無"},
             {"要素ID": "jplvh_cor:FilerNameInEnglishDEI", "項目名": "氏名又は名称（英語表記）、大量保有DEI", "値": "YMC CO., LTD."},
             {"要素ID": "jplvh_cor:NameOfIssuer", "項目名": "発行者の名称", "値": "株式会社ＧＡ　ｔｅｃｈｎｏｌｏｇｉｅｓ"}]
    x = sw.extract(rows)
    item = sw.summarize({"docID": "S", "docTypeCode": "350", "filerName": "x"}, x)
    assert item["ratio"] == 16.24
    assert item["activist_flag"] is False
    assert item["filer"] == "YMC CO., LTD."
    assert item["issuer"] == "GA technologies"  # 会社の種類を除くと英字だけ → 英字名を使う
    assert item["issuer_ja"] == "株式会社GA technologies"


def test_site_seo_pages(tmp_path):
    import json, sys
    sys.path.insert(0, "src")
    import sitegen
    d = tmp_path / "data"; d.mkdir()
    items = [
        {"doc_id": "A1", "submitted": "2026-12-15 10:00", "filer": "Oasis Management Company Ltd.", "issuer": "Example Corp",
         "code": "1234", "ratio": 10.5, "ratio_prev": 9.0, "change": 1.5, "purpose": "May make proposals to management",
         "activist_flag": True, "is_amendment": False, "url": "https://example.invalid/A1"},
        {"doc_id": "A2", "submitted": "2026-12-16 10:00", "filer": "山田　太郎", "issuer": "Example Corp",
         "code": "1234", "ratio": 5.2, "ratio_prev": None, "change": None, "purpose": "Pure investment",
         "activist_flag": False, "is_amendment": False, "url": "https://example.invalid/A2"},
    ]
    (d / "2026-12-19-weekly.json").write_text(json.dumps(items, ensure_ascii=False))
    out = tmp_path / "docs"
    assert sitegen.build(str(d), str(out)) == 1
    assert (out / "filer" / "oasis-management-company-ltd.html").exists()
    assert len(list((out / "filer").iterdir())) == 1  # 日本語名はページを作らない
    assert "Oasis" in (out / "proposals.html").read_text()
    assert "2 filings from 2 filers" in (out / "company" / "1234.html").read_text()
    assert "<lastmod>2026-12-19</lastmod>" in (out / "sitemap.xml").read_text()
    assert (out / "week" / "2026-12-19.html").exists()


def test_site_uses_codelist_english_names_and_layout(tmp_path):
    import json, sys
    sys.path.insert(0, "src")
    import sitegen
    d = tmp_path / "data"; d.mkdir()
    item = {"doc_id": "B1", "submitted": "2026-12-16 10:00", "filer": "ＡＢＣ　Ｃａｐｉｔａｌ", "issuer": "株式会社ＰＲ　ＴＩＭＥＳ",
            "code": "3922", "ratio": 6.1, "ratio_prev": 5.0, "change": 1.1, "purpose": "Pure investment",
            "activist_flag": False, "is_amendment": False, "url": "https://example.invalid/B1"}
    (d / "2026-12-19-weekly.json").write_text(json.dumps([item], ensure_ascii=False))
    cl = tmp_path / "codes.csv"
    cl.write_bytes(("ダウンロード実行日,2026年12月18日\n"
                    "ＥＤＩＮＥＴコード,提出者名（英字）,証券コード\nE30000,PR TIMES Corporation,39220\n").encode("cp932"))
    out = tmp_path / "docs"
    sitegen.build(str(d), str(out), str(cl))
    page = (out / "company" / "3922.html").read_text()
    assert "PR TIMES Corporation" in page and "株式会社PR TIMES" in page  # 英語名＋日本語名を併記
    assert "ABC Capital" in page  # 全角を正規化
    assert "embed-subscribe" in page and "Not investment advice" in page
    assert "privacy.html" in page and "terms.html" in page
    assert "Not investment advice" in (out / "terms.html").read_text() or "not provide investment" in (out / "terms.html").read_text()
    assert "Buttondown" in (out / "privacy.html").read_text()
    assert "privacy.html" in (out / "check" / "index.html").read_text()
    assert (out / "about.html").exists() and (out / "companies.html").exists() and (out / "weeks.html").exists()


def _it(**kw):
    base = {"doc_id": "X", "submitted": "2026-12-15 10:00", "filer": "Fund A", "issuer": "Example Corp", "code": "1234",
            "ratio": 6.0, "ratio_prev": 5.0, "change": 1.0, "purpose": "Pure investment", "activist_flag": False,
            "is_amendment": False, "url": "https://example.invalid/X"}
    base.update(kw)
    return base


def test_check_item_rules():
    import stakewatch as sw
    assert sw.check_item(_it()) is None
    assert sw.check_item(_it(ratio=0.0, ratio_prev=12.0, change=-12.0)) is None  # 全部売却は正常
    assert sw.check_item(_it(ratio=4.2, ratio_prev=6.0, change=-1.8)) is None    # 5%割れは正常
    assert sw.check_item(_it(ratio=0.04, ratio_prev=0.03)) == "both below 5%"
    assert sw.check_item(_it(ratio=2.3, ratio_prev=None, change=None)) == "both below 5%"
    assert sw.check_item(_it(ratio=120.0)) == "ratio out of range"
    assert sw.check_item(_it(code="")) == "missing issuer or code"


def test_held_items_not_sent_and_quality_gate():
    import pytest, stakewatch as sw
    good = [_it(doc_id=f"G{n}") for n in range(8)]
    bad = [_it(doc_id="B1", ratio=0.04, ratio_prev=0.03)]
    for i in good + bad:
        i["check"] = sw.check_item(i)
    md = sw.render(good + bad, "week ending 2026-12-19")
    assert "1 filing held back" in md and "0.04%" not in md
    sw.quality_check(9, good + bad)  # 1/9は許容
    worse = good[:2] + [dict(b, doc_id=f"B{n}") for n, b in enumerate(bad * 3)]
    with pytest.raises(sw.QualityError):
        sw.quality_check(5, worse)
    with pytest.raises(sw.QualityError):
        sw.quality_check(9, good + [dict(_it(ratio=150.0), check="ratio out of range")])


def test_exit_wording():
    import stakewatch as sw
    md = sw.render([dict(_it(ratio=0.0, ratio_prev=12.0, change=-12.0), check=None),
                    dict(_it(doc_id="Y", filer="Fund B", ratio=4.2, ratio_prev=6.0, change=-1.8), check=None)], "w")
    assert "(exited)" in md and "(fell below 5%)" in md


def test_ratio_not_confused_with_previous_report():
    # 実データ S100ZOFT の形: 共同保有者2名＋合計。直前報告の割合（前回の方が大きい）を今回の値として拾わないこと
    R = "jplvh_cor:HoldingRatioOfShareCertificatesEtc"
    P = R + "PerLastReport"
    rows = [{"要素ID": R, "項目名": "株券等保有割合", "値": "0.1386"},
            {"要素ID": P, "項目名": "直前の報告書に記載された株券等保有割合", "値": "0.1486"},
            {"要素ID": R, "項目名": "株券等保有割合", "値": "0.0238"},
            {"要素ID": P, "項目名": "直前の報告書に記載された株券等保有割合", "値": "0.0230"},
            {"要素ID": R, "項目名": "株券等保有割合", "値": "0.1624"},
            {"要素ID": P, "項目名": "直前の報告書に記載された株券等保有割合", "値": "0.1716"},
            {"要素ID": "jplvh_cor:NotesHoldingRatioOfShareCertificatesEtcTextBlock", "項目名": "欄外注記、株券等保有割合 [テキストブロック]", "値": "－"}]
    x = sw.extract(rows)
    assert float(x["ratio"]) == 0.1624 and float(x["ratio_prev"]) == 0.1716
    # 単独保有・減少（S100ZNSD）
    x = sw.extract([{"要素ID": R, "項目名": "株券等保有割合", "値": "0.0690"},
                    {"要素ID": P, "項目名": "直前の報告書に記載された株券等保有割合", "値": "0.0806"}])
    assert float(x["ratio"]) == 0.069 and float(x["ratio_prev"]) == 0.0806


def test_issuer_code_not_confused_with_filer_dei_code():
    # 実データ S100ZNO5（三井化学が森六株式を報告）: DEIの証券コードは提出者自身のもの。発行者の証券コードを採ること
    rows = [{"要素ID": "jpdei_cor:SecurityCodeDEI", "項目名": "証券コード、DEI", "値": "41830"},
            {"要素ID": "jplvh_cor:SecurityCodeDEI", "項目名": "証券コード、大量保有DEI", "値": "41830"},
            {"要素ID": "jplvh_cor:FilerNameInEnglishDEI", "項目名": "氏名又は名称（英語表記）、大量保有DEI", "値": "-"},
            {"要素ID": "jplvh_cor:NameOfIssuer", "項目名": "発行者の名称", "値": "森六株式会社"},
            {"要素ID": "jplvh_cor:SecurityCodeOfIssuer", "項目名": "発行者の証券コード", "値": "42160"}]
    x = sw.extract(rows)
    assert x["sec_code"] == "42160" and "filer_en" not in x
    item = sw.summarize({"docID": "S", "docTypeCode": "350", "filerName": "三井化学株式会社", "edinetCode": "E00897"}, x)
    assert item["code"] == "4216" and item["filer"] == "三井化学株式会社"


def test_purpose_uses_main_clause():
    assert sw.purpose_en("安定株主として長期的に保有しております。なお、（6）当該株券等に関する担保契約等重要な契約に記載のとおり") == "Long-term stable shareholding"
    assert sw.purpose_en("証券業務に係る商品在庫として保有している。").startswith("Securities business")
    assert sw.purpose_en("純投資（投資一任契約に基づく顧客の資産運用）").startswith("Pure investment for clients")
    assert sw.purpose_en("該当事項なし") == "Not stated"
    assert sw.purpose_en("純投資及び状況に応じて重要提案行為等を行うこと") == "May make proposals to management"


def test_highlights_and_notes():
    a = _it(doc_id="H1", filer="Fund A", ratio=9.0, ratio_prev=None, change=None, submitted="2026-12-16 10:00")
    b = _it(doc_id="H2", filer="Fund B", code="2222", issuer="Other Corp", ratio=0.0, ratio_prev=7.0, change=-7.0)
    hl = sw.highlights([a, b], site="https://x")
    assert any("new **9.00%** stake" in h for h in hl) and any("sold out of" in h for h in hl)
    old = _it(doc_id="P1", filer="Fund A", ratio=8.0, submitted="2026-12-01 10:00")
    new = _it(doc_id="P2", filer="Fund A", ratio=10.0, ratio_prev=6.0, change=4.0, submitted="2026-12-16 10:00")
    sw.consistency_notes([new], [old])
    assert "8.00%" in new["note"]
    ok = _it(doc_id="P3", filer="Fund A", ratio=9.0, ratio_prev=8.0, change=1.0, submitted="2026-12-16 10:00")
    sw.consistency_notes([ok], [old])
    assert "note" not in ok


def test_notice(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("until: 2026-12-27\nCorrection: test")
    assert sw.notice("2026-12-26", str(p)) == "Correction: test"
    assert sw.notice("2026-12-28", str(p)) is None


def test_names_resolution(tmp_path):
    import names
    cl = tmp_path / "codes.csv"
    cl.write_bytes(("ダウンロード実行日,2026年12月18日\n"
                    "ＥＤＩＮＥＴコード,提出者名,提出者名（英字）,証券コード\n"
                    "E1,森六株式会社,MORIROKU HOLDINGS,42160\nE2,三井化学株式会社,\"Mitsui Chemicals, Inc.\",41830\n"
                    "E3,株式会社フーディソン,,71140\n").encode("cp932"))
    n = names.Names(str(cl), cache=str(tmp_path / "c.json"), override=str(tmp_path / "none.csv"))
    assert n.fix_code("4183", "森六株式会社") == "4216"   # 古いデータの取り違えを修復
    assert n.fix_code("4183", "三井化学株式会社") == "4183"
    assert n.issuer_en("7114", "株式会社フーディソン") == (None, "")
    assert n.missing(["7114", "4216"]) == ["7114"]
    rows = [{"要素ID": "jpdei_cor:FilerNameInEnglishDEI", "項目名": "x", "値": "－"},
            {"要素ID": "jpcrp_cor:CompanyNameInEnglishCoverPage", "項目名": "英訳名、表紙", "値": "Foodison,Inc."}]
    assert names.english_from_rows(rows) == "Foodison,Inc."
    n.cache["7114"] = {"en": "Foodison,Inc."}
    assert n.issuer_en("7114") == ("Foodison,Inc.", "annual-report")
    assert names.latin_name("ＮＯＴＡ株式会社") == "NOTA" and names.latin_name("株式会社海帆") is None


def test_week_month_chart_and_backfill(tmp_path, monkeypatch):
    import json, sitegen, backfill, stakewatch
    assert sitegen.week_of("2026-12-13") == "2026-12-19" and sitegen.week_of("2026-12-19") == "2026-12-19"
    a = _it(doc_id="W1", submitted="2025-06-02 10:00", ratio=6.0, ratio_prev=None, change=None, v=stakewatch.EXTRACT_V)
    b = _it(doc_id="W2", submitted="2026-12-15 10:00", ratio=8.0, ratio_prev=6.0, change=2.0, activist_flag=True, v=stakewatch.EXTRACT_V)
    d = tmp_path / "data" / "filings"; d.mkdir(parents=True)
    (d / "2025-06-backfill.json").write_text(json.dumps([a]))
    (d / "2026-12-19-weekly.json").write_text(json.dumps([b]))
    out = tmp_path / "docs"
    sitegen.build(str(d), str(out))
    co = (out / "company" / "1234.html").read_text()
    assert "Ownership over time" in co and "<svg" in co
    assert (out / "month" / "2025-06.html").exists() and (out / "week" / "2025-06-07.html").exists()
    assert "By filer" in (out / "proposals.html").read_text()
    # backfill: 1日ずつ古い方へ進み、月ごとのファイルに保存し、状態を残す
    monkeypatch.chdir(tmp_path)
    import stakewatch as sw
    monkeypatch.setattr(sw, "withdrawn", lambda day, key: set())
    monkeypatch.setattr(sw, "list_filings", lambda day, key: [{"docID": "D" + day, "docTypeCode": "350", "submitDateTime": day + " 09:00", "filerName": "F"}] if day == "2025-05-30" else [])
    monkeypatch.setattr(sw, "fetch_csv_rows", lambda doc, key: [
        {"要素ID": "jplvh_cor:NameOfIssuer", "値": "サンプル株式会社"}, {"要素ID": "jplvh_cor:SecurityCodeOfIssuer", "値": "12340"},
        {"要素ID": "jplvh_cor:HoldingRatioOfShareCertificatesEtc", "値": "0.07"}])
    monkeypatch.setattr(backfill.time, "sleep", lambda s: None)
    import datetime as dt
    st = backfill.run("k", dt.date(2025, 6, 3), budget_min=1, target_days=5)
    assert st["done"] and st["filings"] == 1
    saved = json.load(open(d / "2025-05-backfill.json"))
    assert saved[0]["ratio"] == 7.0 and saved[0]["code"] == "1234"


def test_company_check_demand_test_pages(tmp_path):
    """需要テスト: 会社ページのボタン→/report/（事前登録）、サンプル、ガイド。お金を受け取る仕組みは無い。"""
    import sitegen, layout, legal
    test_site_build(tmp_path)
    docs = tmp_path / "docs"
    co = (docs / "company" / "9999.html").read_text()
    assert "/report/?c=9999" in co and "Get the English report" in co
    rep = (docs / "report" / "index.html").read_text()
    assert "company-check-waitlist" in rep and "embed-subscribe" in rep and "No payment is taken now" in rep
    assert "stripe" not in rep.lower() and "checkout" not in rep.lower()
    assert "4010801012908" in (docs / "check" / "sample-watami.html").read_text()
    sm = (docs / "sitemap.xml").read_text()
    assert "/report/" in sm and "sample-watami.html" in sm
    # 解析タグは変数を設定した時だけ。プライバシーポリシーの記述も切り替わる
    assert "cloudflareinsights" not in co
    assert "Cloudflare Web Analytics" in legal.privacy(True) and "Cloudflare" not in legal.privacy(False)


def test_guides_rankings_downloads(tmp_path):
    import json
    import sitegen
    x = sw.extract(sw.parse_csv_zip(make_zip()))
    item = sw.summarize({"docID": "S9", "docTypeCode": "350", "filerName": "Sample Capital", "submitDateTime": "2026-12-11 15:00"}, x)
    d = tmp_path / "data"; d.mkdir()
    (d / "a.json").write_text(json.dumps([item], ensure_ascii=False))
    out = tmp_path / "docs"
    sitegen.build(str(d), str(out))
    g = (out / "guide" / "japan-5-percent-rule.html").read_text()
    assert "five business days" in g and "FAQPage" in g and "embed-subscribe" in g
    assert (out / "guide" / "index.html").exists() and "/guide/'" in (out / "guide" / "index.html").read_text()  # canonical は末尾スラッシュ
    assert "Sample Capital" in (out / "guide" / "activist-investors-in-japan.html").read_text()
    assert "8.12%" in (out / "rankings" / "2026.html").read_text()
    csv_text = (out / "downloads" / "japan-5pct-filings.csv").read_text()
    assert csv_text.splitlines()[0].startswith("submitted,code") and "S9" in csv_text
    sm = (out / "sitemap.xml").read_text()
    assert "guide/japan-5-percent-rule.html" in sm and "rankings/2026.html" in sm and "downloads.html" in sm


def test_source_counts_no_personal_data():
    subs = [{"email_address": "a@x.com", "type": "regular", "utm_medium": "company", "referrer_url": "https://tera8643.github.io/japan-stake-watch/company/1234.html"},
            {"email_address": "b@x.com", "type": "regular", "utm_medium": "company", "referrer_url": "https://tera8643.github.io/japan-stake-watch/company/1234.html?x=1"},
            {"email_address": "c@x.com", "type": "unactivated", "utm_medium": "", "referrer_url": "https://news.ycombinator.com/item?id=1"}]
    rows = sw.source_counts(subs)
    assert rows[0] == ("regular", "company", "", "", "/company/1234.html", 2)
    assert ("unactivated", "", "", "news.ycombinator.com", "", 1) in rows
    assert "a@x.com" not in repr(rows)


def test_cross_shareholding_and_indexnow_new_urls():
    import guides, indexnow
    it = {"submitted": "2026-12-10 10:00", "purpose": "Strategic / business-relationship holding", "is_amendment": False, "ratio": 4.5, "ratio_prev": 6.0,
          "change": -1.5, "code": "1234", "filer": "A Bank, Ltd.", "issuer": "Co", "activist_flag": False, "url": "u", "doc_id": "d"}
    body, qas = guides.guide_cross("S", [it], lambda v, **k: f"ROWS{len(v)}")
    assert "fell below 5%" in body and "ROWS1" in body and len(qas) == 3
    old = "<url><loc>https://x/a.html</loc></url>"
    new = old + "<url><loc>https://x/b.html</loc><lastmod>2020-01-01</lastmod></url>"
    assert indexnow.new_urls(new, old) == ["https://x/b.html"]
    assert indexnow.new_urls(new, "") == []  # 以前のsitemapが取れない時は全件送らない


def test_person_case_and_more_purposes():
    import sitegen
    assert sitegen.person_case("YOSHIKAWA MOTOHIRO") == "Yoshikawa Motohiro"
    assert sitegen.person_case("SEISEI CO.,LTD.") == "SEISEI CO.,LTD." and sitegen.person_case("QUETTA GK") == "QUETTA GK"
    assert sw.purpose_en("政策保有目的のため").startswith("Strategic")
    assert sw.purpose_en("・ディーリング(短期売買)目的で保有するもの").startswith("Securities business")
    assert sw.purpose_en("該当なし") == "Not stated"
    assert sw.purpose_en("提出者と発行者との間で締結済みのスポンサーサポート契約に基づく投資口保有") == "REIT sponsor holding"


def _item(doc, filer, filer_ja, code, issuer, ratio=6.0, when="2026-12-11 15:00"):
    return {"doc_id": doc, "submitted": when, "filer": filer, "filer_ja": filer_ja, "filer_edinet": "", "issuer": issuer,
            "issuer_ja": None, "purpose_ja": "純投資", "code": code, "ratio": ratio, "ratio_prev": None, "change": None,
            "purpose": "Pure investment", "activist_flag": False, "is_amendment": False,
            "url": f"https://disclosure2.edinet-fsa.go.jp/WZEK0040.aspx?{doc}", "check": None}


def test_search_entry_points(tmp_path):
    """検索流入: 1社だけの個人のページは noindex（sitemap外）、新しい解説2本、データセットの構造化データ、年付きタイトル。"""
    import json, re
    import sitegen
    assert sitegen.is_person({"filer": "Tanaka Taro", "filer_ja": "田中 太郎"})
    assert not sitegen.is_person({"filer": "Sample Capital Co., Ltd.", "filer_ja": "サンプルキャピタル株式会社"})
    assert not sitegen.is_person({"filer": "Akatsuki Shoji", "filer_ja": "暁商事"})
    assert not sitegen.is_person({"filer": "John Smith", "filer_ja": ""})  # 日本語名が無い時は判断しない（検索対象のまま）
    items = [_item("S1", "Tanaka Taro", "田中 太郎", "1111", "Alpha Co., Ltd."),
             _item("S2", "Suzuki Hanako", "鈴木 花子", "1111", "Alpha Co., Ltd."),
             _item("S3", "Suzuki Hanako", "鈴木 花子", "2222", "Beta Corporation"),
             _item("S4", "Sample Capital Co., Ltd.", "サンプルキャピタル株式会社", "2222", "Beta Corporation", ratio=7.5),
             _item("S5", "Elliott Investment Management L.P.", "エリオット", "2222", "Beta Corporation", ratio=5.2)]
    root = tmp_path / "data"; d = root / "filings"; d.mkdir(parents=True)  # 本番と同じ data/filings と data/tob
    (d / "a.json").write_text(json.dumps(items, ensure_ascii=False))
    (root / "tob").mkdir()
    (root / "tob" / "2026-12.json").write_text(json.dumps([
        {"doc_id": "T1", "submitted": "2026-12-10 15:00", "kind": "launched", "self_tender": False, "bidder": "Bidder K.K.", "bidder_ja": "ビッダー株式会社",
         "bidder_edinet": "E1", "target": "Beta Corporation", "target_ja": "ベータ株式会社", "target_edinet": "E2", "code": "2222",
         "url": "https://disclosure2.edinet-fsa.go.jp/WZEK0040.aspx?T1"}], ensure_ascii=False))
    out = tmp_path / "docs"
    sitegen.build(str(d), str(out))
    sm = (out / "sitemap.xml").read_text()
    tanaka = (out / "filer" / "tanaka-taro.html").read_text()
    assert "<meta name='robots' content='noindex,follow'>" in tanaka and "filer/tanaka-taro.html" not in sm
    assert "noindex" not in (out / "filer" / "suzuki-hanako.html").read_text() and "filer/suzuki-hanako.html" in sm  # 2社＝対象のまま
    assert "noindex" not in (out / "filer" / "sample-capital-co-ltd.html").read_text() and "filer/sample-capital-co-ltd.html" in sm
    assert "noindex" not in (out / "company" / "1111.html").read_text()
    tob_g = (out / "guide" / "japan-tender-offer-rules.html").read_text()
    assert "30%" in tob_g and "Beta Corporation" in tob_g and "Bidder K.K." in tob_g and "guide/japan-tender-offer-rules.html" in sm
    api = (out / "guide" / "edinet-api-large-shareholding-reports.html").read_text()
    assert "docTypeCode" in api and "jplvh_cor:SecurityCodeOfIssuer" in api and "delimiter=&quot;\\t&quot;" in api  # タブ文字ではなく \\t と表示
    assert "guide/edinet-api-large-shareholding-reports.html" in sm
    dl = (out / "downloads.html").read_text()
    lds = [json.loads(m.replace("<\\/", "</")) for m in re.findall(r"<script type='application/ld\+json'>(.*?)</script>", dl, re.S)]
    ds = [x for x in lds if x["@type"] == "Dataset"][0]
    assert ds["distribution"][0]["contentUrl"].endswith("/downloads/japan-5pct-filings.csv") and ds["license"] and len(ds["description"]) >= 50
    assert None not in ds.values()
    assert "Tender offers in Japan 2026" in (out / "tender-offers.html").read_text()
    assert "Elliott Management Japan holdings" in (out / "activists" / "elliott.html").read_text()


def test_signup_links_use_the_current_buttondown_name(tmp_path):
    """Buttondownのユーザー名を変えたのに、フォームやリンクが古い名前のまま残るのを防ぐ。"""
    import re, sitegen, layout, stakewatch
    d = tmp_path / "data" / "filings"; d.mkdir(parents=True)
    (d / "a.json").write_text("[]")
    out = tmp_path / "docs"
    sitegen.build(str(d), str(out))
    pages = "".join(p.read_text() for p in out.rglob("*.html"))
    names = set(re.findall(r"buttondown\.com/api/emails/embed-subscribe/([^'\"]+)", pages))
    assert names == {layout.BD_USER}
    assert stakewatch.SIGNUP.endswith("/" + layout.BD_USER) and sitegen.SIGNUP == stakewatch.SIGNUP


def test_sitemap_index_and_old_url_redirects(tmp_path):
    """種類別サイトマップと索引、以前に公開した会社URL（コードの取り違え）からの転送。"""
    import json, xml.etree.ElementTree as ET
    import sitegen
    items = [_item("S1", "Sample Capital Co., Ltd.", "サンプルキャピタル株式会社", "3561", "Chikaranomoto Holdings Co.,Ltd."),
             _item("S2", "Sample Capital Co., Ltd.", "サンプルキャピタル株式会社", "2222", "Beta Corporation", when="2026-12-18 15:00")]
    root = tmp_path / "data"; d = root / "filings"; d.mkdir(parents=True)
    (d / "a.json").write_text(json.dumps(items, ensure_ascii=False))
    (root / "redirects.csv").write_text("old,new\ncompany/0356.html,company/3561.html\ncompany/1111.html,company/9999.html\n")
    out = tmp_path / "docs"
    sitegen.build(str(d), str(out))
    stub = (out / "company" / "0356.html").read_text()
    assert "http-equiv='refresh'" in stub and "/company/3561.html" in stub and "noindex" in stub and "Chikaranomoto" in stub
    assert not (out / "company" / "1111.html").exists()  # 転送先が無いものは作らない
    full = (out / "sitemap.xml").read_text()
    assert "company/0356.html" not in full and "company/3561.html" in full
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    idx = ET.fromstring((out / "sitemap-index.xml").read_text())
    parts = [e.find("s:loc", ns).text.rsplit("/", 1)[-1] for e in idx.findall("s:sitemap", ns)]
    assert "sitemap-companies.xml" in parts and "sitemap-pages.xml" in parts
    locs = set()
    for p in parts:
        locs |= {e.find("s:loc", ns).text for e in ET.fromstring((out / p).read_text()).findall("s:url", ns)}
    assert locs == {e.find("s:loc", ns).text for e in ET.fromstring(full).findall("s:url", ns)}  # 索引の中身＝全件
    assert all("/company/" in u for u in {e.find("s:loc", ns).text for e in ET.fromstring((out / "sitemap-companies.xml").read_text()).findall("s:url", ns)})
    assert "sitemap-index.xml" in (out / "robots.txt").read_text()
