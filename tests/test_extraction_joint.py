"""2026-12-26号の事前点検（12/23）で見つけた、実データの取り違えの再発防止。割合や文言は実際の報告の形に合わせてある。"""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import names, stakewatch as sw, tob

RATIO, PREV = "jplvh_cor:HoldingRatioOfShareCertificatesEtc", "jplvh_cor:HoldingRatioOfShareCertificatesEtcPerLastReport"
EN, PURPOSE, ACT = "jplvh_cor:FilerNameInEnglishDEI", "jplvh_cor:PurposeOfHolding", "jplvh_cor:ActOfMakingImportantProposalEtc"
ME, J1, J2 = "FilerLargeVolumeHolder1Member", "JointHolder1Member", "JointHolder2Member"


def row(eid, value, member=""):
    return {"要素ID": eid, "項目名": "x", "コンテキストID": "FilingDateInstant" + (f"_jplvh010000-lvh_E1-000{member}" if member else ""), "値": value}


def meta(desc="変更報告書", **kw):
    return {"docID": "S1", "docTypeCode": "350", "docDescription": desc, "filerName": "提出者株式会社", "edinetCode": "E1",
            "submitDateTime": "2026-12-21 10:00", **kw}


ISSUER = [row("jplvh_cor:NameOfIssuer", "対象株式会社"), row("jplvh_cor:SecurityCodeOfIssuer", "44170")]


def test_first_report_does_not_borrow_joint_holders_previous_stake():
    """買収者の初めての報告。共同保有者（既存株主）の前回値40.67%を「前回」として拾い、+53.63ptと表示していた。"""
    x = sw.extract(ISSUER + [row(RATIO, "0.3499", ME), row(PREV, "－", ME), row(RATIO, "0.3922", J1), row(PREV, "0.4067", J1),
                             row(RATIO, "0.2009", J2), row(PREV, "0.2311", J2), row(RATIO, "0.9430"), row(PREV, "－")])
    i = sw.summarize(meta("大量保有報告書"), x)
    assert i["ratio"] == 94.3 and i["ratio_prev"] is None and i["change"] is None and i["own"] == 34.99
    line = sw.highlights([i], site="https://x")[0]
    assert "new **94.30%** stake" in line and "together with joint holders (34.99% on its own)" in line


def test_increase_from_a_new_joint_holder_is_not_a_purchase():
    """本人は20.09%のまま、共同保有者が加わって合計55.08%になった報告を「買い増し」と書かない。"""
    x = sw.extract(ISSUER + [row(RATIO, "0.2009", ME), row(PREV, "0.2009", ME), row(RATIO, "0.3499", J1), row(PREV, "－", J1),
                             row(RATIO, "0.5508"), row(PREV, "0.2009")])
    i = sw.summarize(meta(), x)
    assert i["change"] == 34.99 and i["own"] == 20.09 and sw.joined_only(i)
    assert not any("raised its stake" in h for h in sw.highlights([i], site="https://x"))
    assert "+34.99pt (joint holder added)" in sw.render([i], "week ending 2026-12-26")


def test_blank_total_previous_is_the_sum_of_holders():
    x = sw.extract(ISSUER + [row(RATIO, "0.8879", ME), row(PREV, "0.8879", ME), row(RATIO, "0.0520", J1), row(PREV, "0.0520", J1),
                             row(RATIO, "0.9399"), row(PREV, "－")])
    assert sw.summarize(meta(), x)["change"] == 0.0


def test_previous_stake_of_zero_in_a_first_report_means_new():
    x = sw.extract(ISSUER + [row(RATIO, "0.3040", ME), row(PREV, "0.0000", ME)])
    assert sw.summarize(meta("大量保有報告書"), x)["change"] is None
    assert sw.summarize(meta("変更報告書"), x)["change"] == 30.4


def test_change_report_without_previous_uses_our_record_or_is_held():
    x = sw.extract(ISSUER + [row(RATIO, "0.0503", ME), row(PREV, "－", ME)])
    i = sw.summarize(meta(), x)
    assert sw.check_item(i) == "change report without a previous stake"  # 「新規5%超」として載せない
    sw.fill_previous([i], [{**i, "doc_id": "S0", "submitted": "2026-12-01 10:00", "ratio": 4.99}])
    assert i["ratio_prev"] == 4.99 and i["change"] == 0.04 and sw.check_item(i) is None


def test_purpose_comes_from_the_filer_not_the_first_holder():
    x = sw.extract(ISSUER + [row(EN, "Asset Co., Ltd."), row(EN, "Securities Co., Ltd.", ME), row(EN, "Asset Co., Ltd.", J1),
                             row(PURPOSE, "証券業務に係る商品在庫として保有している。", ME), row(PURPOSE, "信託財産の運用として保有している。", J1),
                             row(RATIO, "0.05", ME), row(RATIO, "0.06", J1), row(RATIO, "0.11")])
    i = sw.summarize(meta(), x)
    assert i["purpose"] == "Held as trustee (trust assets)" and i["filer"] == "Asset Co., Ltd." and i["own"] == 6.0


def test_person_name_on_the_cover_is_not_shown_as_the_filer():
    """表紙の英語名が代表者の個人名だった報告（会社の71.30%の保有が個人の保有として見出しに出ていた）。"""
    x = sw.extract(ISSUER + [row("jpdei_cor:FilerNameInEnglishDEI", "Taro Tanaka"), row(EN, "Fuji Sample Corporation", ME), row(RATIO, "0.713", ME)])
    assert sw.summarize(meta("大量保有報告書"), x)["filer"] == "Fuji Sample Corporation"


def test_negated_proposals_are_not_flagged():
    no = ["純投資(キャピタルゲインの獲得を目的とするものであり、重要提案行為等を行うことを目的とするものではありません。)",
          "経営の安定を図る安定株主として保有しており、重要提案行為等を行う予定はありません。",
          "投資及び助言などを行うこと。なお、法令に規定する重要提案行為等は含まれない。", "純投資"]
    yes = ["投資及び状況に応じて経営陣への助言、重要提案行為等を行うこと",
           "現時点で具体的な重要提案行為等の予定はありませんが、今後の状況に応じて、株主還元などの提案を検討する可能性があります。",
           "一般的な可能性として重要提案行為等を行う可能性もある。なお、現時点において、具体的な提案として予定しているものはない。",
           "改善を求める重要提案行為等を行う事があります現時点において、重要提案行為を行う計画は、ありません"]
    assert not any(sw.may_propose(t) for t in no) and all(sw.may_propose(t) for t in yes)
    assert sw.purpose_en(no[0]) == "Pure investment" and sw.purpose_en(no[1]) == "Long-term stable shareholding"
    assert sw.purpose_en(yes[0]) == "May make proposals to management"
    assert not any(sw.proposal_stated(t) for t in ("－", "該当事項なし", "特にありません。", "重要事項なし", ""))
    assert sw.proposal_stated("発行者に対し、増配と政策保有株式の売却を提案する。")


def test_site_repairs_stored_negated_flag():
    import sitegen
    nm = names.Names(codelist="", cache="/nonexistent.json", override="/nonexistent.csv")
    i = sitegen._localise({"issuer": "Alpha Co., Ltd.", "issuer_ja": "", "code": "1111", "filer": "Holder Ltd.", "activist_flag": True,
                           "purpose": "May make proposals to management", "purpose_ja": "純投資。重要提案行為等を行う予定はありません。"}, nm)
    assert i["activist_flag"] is False and i["purpose"] == "Pure investment"


def codelist(tmp_path):
    cl = tmp_path / "codes.csv"
    cl.write_bytes(("ダウンロード実行日,2026年12月23日\nＥＤＩＮＥＴコード,提出者名,提出者名（英字）,証券コード\n"
                    "E1,サンプルリート投資法人,,\nE2,元上場株式会社,Formerly Listed Co.,\nE3,フジ見本株式会社,Fuji Sample Corporation,\n"
                    "E4,新社名株式会社,New Name Inc.,\n").encode("cp932"))
    return names.Names(str(cl), cache=str(tmp_path / "c.json"), override=str(tmp_path / "none.csv"))


def test_tender_offer_target_is_never_an_edinet_code(tmp_path):
    """投資法人と上場廃止の会社はコードリストに証券コードが無い。以前は「E13661」のようなコードを社名として表示していた。"""
    nm = codelist(tmp_path)
    nm.learn([{"code": "8957", "issuer_ja": "サンプルリート投資法人 投資証券"}, {"code": "2222", "issuer_ja": "元上場(株)"}])
    m = {"docID": "T", "docTypeCode": "240", "edinetCode": "E9", "filerName": "Bidder Limited", "submitDateTime": "2026-12-22 16:32", "withdrawalStatus": "0"}
    a, b, c = (tob.from_meta({**m, "subjectEdinetCode": e}, nm) for e in ("E1", "E2", "E99999"))
    assert (a["code"], a["target"]) == ("8957", "サンプルリート投資法人") and (b["code"], b["target"]) == ("2222", "Formerly Listed Co.")
    assert c["target"] == tob.UNKNOWN
    nm.cache["8957"] = {"en": "Sample REIT Investment Corporation"}  # 後から英語名が分かったら、保存済みの記録にも反映される
    old = {**a, "code": "", "target": "E1", "target_ja": ""}
    assert tob.refresh([old], nm)[0]["target"] == "Sample REIT Investment Corporation"
    md = sw.render([], "week ending 2026-12-26", tob_items=tob.refresh([old], nm))
    assert "launched a tender offer for [Sample REIT Investment Corporation]" in md and not sw.edition_warnings(md)


def test_filer_name_prefers_codelist_only_when_clearly_wrong(tmp_path, monkeypatch):
    monkeypatch.setattr(sw, "NAMES", codelist(tmp_path))
    assert sw.filer_name("Taro Tanaka", "フジ見本株式会社", "E3") == "Fuji Sample Corporation"
    assert sw.filer_name("FUJI SAMPLE CORP.", "フジ見本株式会社", "E3") == "FUJI SAMPLE CORP."
    assert sw.filer_name("Old Brand Ltd.", "旧社名株式会社", "E4") == "Old Brand Ltd."  # 社名変更前の報告は当時の名前のまま


def test_new_listing_name_from_registration_statement(tmp_path, monkeypatch):
    """上場直後の会社は有報がまだ無いので、有価証券届出書の表紙から英訳名を取る。ファンドの届出書（府令030）は使わない。"""
    docs = {"2026-12-01": [{"docTypeCode": "030", "ordinanceCode": "010", "csvFlag": "1", "withdrawalStatus": "0", "edinetCode": "E5", "docID": "IPO1"},
                           {"docTypeCode": "030", "ordinanceCode": "030", "csvFlag": "1", "withdrawalStatus": "0", "edinetCode": "E6", "docID": "FUND"}]}
    monkeypatch.setattr(names, "_get", lambda url: json.dumps({"results": docs.get(url.split("date=")[1][:10], [])}).encode())
    monkeypatch.setattr(names.time, "sleep", lambda s: None)
    p = tmp_path / "i.json"
    p.write_text(json.dumps({"newest": "2026-12-20", "oldest": "2026-01-01", "docs": {}}))  # 届出書を集める前の索引
    idx = names.update_index("k", dt.date(2026, 12, 22), index_path=str(p), back_days=0)
    assert idx["ipo"] == {"E5": ["IPO1", "2026-12-01"]} and idx["newest"] == "2026-12-22" and idx["oldest"] == "2026-01-01"


def test_big_moves_ranked_by_size_including_new():
    base = {"filer_edinet": "", "issuer_ja": "", "purpose": "Pure investment", "activist_flag": False, "is_amendment": False, "url": "u", "submitted": "2026-12-21 10:00"}
    items = [{**base, "doc_id": str(n), "filer": f"F{n}", "issuer": f"C{n}", "code": f"100{n}", "ratio": r, "ratio_prev": p, "change": None if p is None else r - p}
             for n, (r, p) in enumerate([(5.1, None), (20.0, 60.0), (30.0, None)])]
    md = sw.render(items, "week ending 2026-12-26").split("## Biggest moves")[1]
    assert md.index("C1]") < md.index("C2]") < md.index("C0]")


def test_year_end_week_is_not_stopped_for_low_volume():
    import pytest
    assert sw.edinet_open_days(dt.date(2027, 1, 2)) == 1   # 12/28（月）だけ
    assert sw.edinet_open_days(dt.date(2026, 12, 26)) == 5
    items = [{"check": None}] * 60
    sw.quality_check(60, items, baseline=270, open_days=1)
    with pytest.raises(sw.QualityError):
        sw.quality_check(60, items, baseline=270, open_days=5)


def test_preview_never_sends(tmp_path, monkeypatch):
    """PREVIEW を指定した実行は、送信キーがあってもButtondownに触れず、送信記録もデータも残さない。"""
    monkeypatch.chdir(tmp_path)
    os.makedirs("data")
    for k, v in {"EDINET_API_KEY": "k", "BUTTONDOWN_API_KEY": "secret", "SEND_STATUS": "about_to_send", "MODE": "weekly",
                 "END_DATE": "2026-12-26", "PREVIEW": "preview.md"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(sw, "today_jst", lambda: dt.date(2026, 12, 23))
    asked = []
    monkeypatch.setattr(sw, "day_documents", lambda d, k: asked.append(d) or ([meta("大量保有報告書")] if d == "2026-12-21" else []))
    monkeypatch.setattr(sw, "list_filings", lambda d, k: sw.day_documents(d, k))
    monkeypatch.setattr(sw, "fetch_csv_rows", lambda d, k: ISSUER + [row(RATIO, "0.06", ME)])
    monkeypatch.setattr(names, "resolve", lambda *a, **k: 0)

    def boom(*a, **k):
        raise AssertionError("Buttondown must not be called")
    for f in ("post_buttondown", "_bd_get", "write_marker"):
        monkeypatch.setattr(sw, f, boom)
    assert sw.main() == 0
    assert "new **6.00%** stake" in open("preview.md").read()
    assert not os.path.exists("data/sent") and not os.listdir("data/filings") and max(asked) == "2026-12-23"


def test_backfill_refetches_reports_extracted_by_older_rules(tmp_path, monkeypatch):
    """古い版の規則で取った報告だけを取り直す。収録後に取り下げられた報告には印を付け、載せるのをやめる。"""
    import backfill
    monkeypatch.chdir(tmp_path)
    os.makedirs("data/filings")
    ok = {"doc_id": "A", "submitted": "2026-12-10 10:00", "ratio": 6.0, "ratio_prev": 5.0, "v": sw.EXTRACT_V}
    bad = {"doc_id": "B", "submitted": "2026-12-10 10:00", "ratio": 94.3, "ratio_prev": 40.67}
    gone = {**ok, "doc_id": "W", "issuer": "Co", "code": "1111"}
    json.dump([ok, bad, gone], open("data/filings/2026-12-backfill.json", "w"))
    monkeypatch.setattr(sw, "withdrawn", lambda d, k: {"W"} if d == "2026-12-10" else set())
    json.dump({"next": "2026-12-10", "days": 0, "filings": 0, "no_csv_days": 0}, open(backfill.STATE, "w"))
    metas = [meta("変更報告書", docID="A"), meta("大量保有報告書", docID="B"), meta("大量保有報告書", docID="C")]
    monkeypatch.setattr(sw, "list_filings", lambda d, k: metas if d == "2026-12-10" else [])
    got = []
    monkeypatch.setattr(sw, "fetch_csv_rows", lambda d, k: got.append(d) or ISSUER + [row(RATIO, "0.943", ME)])
    monkeypatch.setattr(backfill.time, "sleep", lambda s: None)
    st = backfill.run("k", dt.date(2026, 12, 12), 1, 3)
    saved = {i["doc_id"]: i for i in json.load(open("data/filings/2026-12-backfill.json"))}
    assert got == ["B", "C"] and st["done"] and st["rechecked"] == 1 and st["filings"] == 1
    assert saved["A"] == ok and saved["B"]["ratio_prev"] is None and saved["B"]["kind"] == "initial"
    assert sw.check_item(gone) is None and sw.check_item(saved["W"]) == "withdrawn on EDINET" and st["withdrawn"] == 1


def _hl(code, filer, ratio, prev=None, flag=False):
    return {"doc_id": code + filer, "submitted": "2026-12-21 09:00", "filer": filer, "filer_edinet": filer, "issuer": "Co" + code, "code": code,
            "ratio": ratio, "ratio_prev": prev, "change": None if prev is None else round(ratio - prev, 2), "purpose": "Pure investment",
            "activist_flag": flag, "is_amendment": False}


def test_brief_moves_on_when_the_company_is_already_mentioned():
    """買収で同じ会社の買い手と売り手が並ぶ週でも、売却の枠を空けず、次に大きい売却を載せる。† の付いた大きな新規も落とさない。"""
    week = [_hl("3133", "Buyer", 68.2), _hl("3133", "Seller", 0.0, 45.85), _hl("4347", "Fund", 0.0, 38.01), _hl("4417", "Parent", 94.3, flag=True),
            _hl("1111", "A", 6.0, flag=True), _hl("2222", "B", 7.0, flag=True)]
    text = sw.highlights(week)
    assert len(text) == 5
    assert "**B**" in text[0] and "**A**" in text[1] and "94.30%" in text[2] and "**Buyer**" in text[3]
    assert "sold out of [Co4347]" in text[4]


def test_mistyped_code_and_html_entities_are_repaired(tmp_path):
    import names
    nm = names.Names(codelist="none", cache=str(tmp_path / "c.json"), override="none")
    nm.code_by_ja[names.ja_key("株式会社海帆")] = "3133"
    assert nm.fix_code("3313", "株式会社海帆") == "3133"
    nm.cache["3249"] = {"en": "Industrial &amp; Infrastructure Fund Investment Corporation"}
    assert nm.issuer_en("3249")[0] == "Industrial & Infrastructure Fund Investment Corporation"


def test_backfill_rechecks_everything_already_mailed(tmp_path, monkeypatch):
    """週報・日次で配信した分は全件を見直し、同じ報告が入っているファイルをすべて直す。"""
    import backfill
    monkeypatch.chdir(tmp_path)
    os.makedirs("data/filings")
    old = {"doc_id": "S1", "submitted": "2026-12-11 09:00", "filer": "F", "code": "1111", "ratio": 6.0, "ratio_prev": 5.0, "change": 1.0}
    for f in ("2026-12-12-weekly.json", "2026-12-11-daily.json"):
        json.dump([old], open("data/filings/" + f, "w"))
    json.dump({"next": "2026-12-11", "days": 0, "filings": 0, "no_csv_days": 0}, open(backfill.STATE, "w"))
    meta = {"docID": "S1", "docDescription": "変更報告書", "submitDateTime": "2026-12-11 09:00"}
    monkeypatch.setattr(sw, "list_filings", lambda d, k: [meta] if d == "2026-12-11" else [])
    monkeypatch.setattr(sw, "withdrawn", lambda d, k: set())
    monkeypatch.setattr(sw, "fetch_csv_rows", lambda d, k: [row(RATIO, "0.07"), row(PREV, "0.05")])
    monkeypatch.setattr(backfill.time, "sleep", lambda s: None)
    assert backfill.run("k", dt.date(2026, 12, 12), 1, 2)["rechecked"] == 1
    for f in ("2026-12-12-weekly.json", "2026-12-11-daily.json"):
        assert json.load(open("data/filings/" + f))[0]["ratio"] == 7.0
    assert not os.path.exists("data/filings/2026-12-backfill.json")


def test_site_fills_a_blank_previous_stake_from_our_record(tmp_path):
    """「直前の割合」が空の変更報告書は、記録済みの前回の報告で補って会社ページに載せる（保留にして消さない）。"""
    import sitegen
    base = {"filer": "Holder Ltd", "filer_edinet": "E1", "issuer": "Acme Inc", "code": "1111", "purpose": "Pure investment", "activist_flag": False,
            "is_amendment": False, "url": "https://x"}
    d = tmp_path / "data" / "filings"
    d.mkdir(parents=True)
    json.dump([{**base, "doc_id": "A", "submitted": "2026-12-01 09:00", "ratio": 6.0, "ratio_prev": None, "change": None, "kind": "initial"},
               {**base, "doc_id": "B", "submitted": "2026-12-08 09:00", "ratio": 7.5, "ratio_prev": None, "change": None, "kind": "change"}],
              open(d / "2026-12-backfill.json", "w"))
    sitegen.build(str(d), str(tmp_path / "docs"), codelist="none")
    page = (tmp_path / "docs" / "company" / "1111.html").read_text()
    assert "an increase of 1.50 points" in page


def test_amendment_of_a_change_report_is_not_new():
    """変更報告書の訂正（書類名は「訂正報告書」だけ）を「新規5%超」としない。元の報告に前回割合が無ければ一緒に保留にする。"""
    def rep(doc, kind, amended, code="1111", ratio=94.0, prev=None, day="21"):
        return {"doc_id": doc, "submitted": f"2026-12-{day} 09:00", "filer": "F", "filer_edinet": "E1", "issuer": "Acme", "code": code, "kind": kind,
                "is_amendment": amended, "ratio": ratio, "ratio_prev": prev, "change": None if prev is None else round(ratio - prev, 2)}
    a, b = rep("A", "change", False), rep("B", None, True, day="22")
    c, d = rep("C", "initial", False, "2222"), rep("D", None, True, "2222", day="22")
    e, f = rep("E", "change", False, "3333", 9.0, 7.0), rep("F", None, True, "3333", 9.5, day="22")
    sw.fill_previous([b, d, f], [a, c, e])
    assert sw.check_item(a) and sw.check_item(b)
    assert sw.check_item(d) is None and d["change"] is None
    assert f["ratio_prev"] == 7.0 and f["change"] == 2.5


def test_raise_by_a_group_is_not_told_as_one_holder():
    text = sw.highlights([{**_hl("9475", "Shigeo Kuroda", 90.1, 29.2), "own": 10.34}])[0]
    assert text.startswith("**Shigeo Kuroda** and joint holders raised their combined stake in [Co9475]")
