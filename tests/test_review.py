import csv, os, sys

sys.path.insert(0, "src")
import review


def _it(day, code, ratio, prev=None, filer="Oasis Management Company Ltd.", new=False, **kw):
    d = {"doc_id": f"{day}{code}{filer}", "submitted": f"{day} 10:00", "filer": filer, "filer_ja": "", "issuer": f"Issuer {code} & Co.", "code": code,
         "ratio": ratio, "ratio_prev": prev, "change": None if new else round(ratio - (prev or 0), 2), "is_amendment": False, "url": "https://example.invalid/x"}
    d.update(kw)
    return d


ITEMS = [
    _it("2025-01-06", "1001", 6.0, new=True), _it("2025-12-10", "1001", 7.0, 6.0), _it("2025-12-29", "1005", 5.5, new=True),
    _it("2026-01-06", "1001", 9.0, 7.0),                       # 年初7% → 12%
    _it("2026-06-01", "1001", 12.0, 9.0),
    _it("2026-02-01", "1002", 5.2, new=True), _it("2026-03-01", "1002", 20.0, 5.2),   # 新規 → 20%
    _it("2026-02-02", "1002", 5.3, new=True, is_amendment=True),                      # 訂正は数えない
    _it("2026-04-01", "1003", 8.0, 9.0), _it("2026-05-01", "1003", 0.0, 8.0),         # 記録の前からの保有を売り切り
    _it("2026-05-02", "1002", 6.1, new=True, filer="Effissimo Capital Management Pte. Ltd."),
    _it("2026-07-01", "1004", 7.0, new=True, filer="City Index Eleventh Co., Ltd."),
    _it("2026-08-01", "1004", 9.0, new=True, filer="Minami Aoyama Fudosan Co., Ltd."),  # 同じグループの別名義 → 新規は1件
    _it("2026-12-25", "1009", 30.0, new=True, filer="Some Trading Co., Ltd."),          # 対象外の提出者
]


def test_counts_groups_not_filers_and_ignores_corrections():
    f = review.facts(ITEMS, "2026")
    assert (f["n"], f["cos"], f["new"]) == (9, 4, 3)
    assert f["fam"]["oasis"] == {"n": 6, "cos": 3, "new": 1}
    assert f["fam"]["murakami"] == {"n": 2, "cos": 1, "new": 1}
    pos = {(p["k"], p["code"]): p for p in f["pos"]}
    assert (pos["oasis", "1001"]["start"], pos["oasis", "1001"]["change"]) == (7.0, 5.0)
    assert (pos["oasis", "1002"]["start"], pos["oasis", "1002"]["change"]) == (None, 20.0)
    assert [(p["code"], p["peak"]) for p in f["left"]] == [("1003", 9.0)]


def test_same_date_comparison_stops_at_the_cut_off():
    assert review.facts(ITEMS, "2025", "12-25")["new"] == 1
    assert review.facts(ITEMS, "2025")["new"] == 2


def test_a_change_report_without_a_known_start_is_not_ranked():
    f = review.facts([_it("2026-03-01", "1", 9.0, None, change=1.0)], "2026")
    assert f["pos"][0]["change"] is None and f["new"] == 0


def test_years_need_january_to_december():
    late = [_it("2024-12-20", "1", 6.0, new=True)]
    assert review.years(late + ITEMS) == ["2026", "2025"]
    assert review.years([_it("2027-01-05", "1", 6.0, new=True)] + ITEMS) == ["2026", "2025"]


def test_shared_register():
    both = review.shared(ITEMS, "2026-12-25")
    assert [(c, [k for k, _ in v]) for c, v in both] == [("1002", ["oasis", "effissimo"])]


def test_pages_and_csv(tmp_path):
    out, pages = str(tmp_path), {}
    tob = [{"doc_id": "T1", "submitted": "2026-04-20 09:00", "kind": "launched", "self_tender": False, "bidder": "Bidder <A>", "bidder_ja": "", "bidder_edinet": "E1",
            "target": "Issuer 1003", "target_ja": "", "target_edinet": "E2", "code": "1003", "url": "https://example.invalid/t"}]
    tob.append({**tob[0], "doc_id": "T2", "bidder": "株式会社シティインデックスフィフス", "bidder_edinet": "E3", "target_edinet": "E4", "code": "1004"})
    urls = review.build("https://x.test", out, ITEMS, tob, lambda path, t, d, body, **kw: pages.update({path: (t, d, body)}), "2026-12-25")
    assert [u for u, _ in urls] == ["https://x.test/activists/2026.html", "https://x.test/activists/2025.html"]
    body = pages["activists/2026.html"][2]
    assert "By 25 December 2026, 3 activist investors had filed 9 reports on 4 Japanese companies" in body
    assert "By the same date in 2025 they had filed 2 reports on 1 company, with 1 new position." in body
    assert "Bidder &lt;A&gt;" in body and "Issuer 1001 &amp; Co." in body and "None" not in body
    assert "Bidder &lt;A&gt; (its own bid)" not in body and "City Index Fifth Co., Ltd. (its own bid)" in body
    past = pages["activists/2025.html"][2]
    assert "In 2025, 1 activist investor filed 3 reports on 2 Japanese companies" in past and "as the numbers still move" not in past
    rows = list(csv.DictReader(open(os.path.join(out, "downloads", "japan-activist-positions-2026.csv"), encoding="utf-8")))
    assert len(rows) == 5 and {r["tender_offer_bidder"] for r in rows if r["code"] == "1003"} == {"Bidder <A>"}
