"""照合結果のページ。"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import accuracy


def test_page_states_what_the_record_says():
    d = accuracy.load(os.path.join(ROOT, "data", "accuracy.json"))
    assert len(d["rows"]) == len({r["id"] for r in d["rows"]}) == 50
    assert abs(accuracy.upper(50) - 7.1) < 0.1  # 0/50 の95%上限
    for html in (accuracy.page("https://x.test", d, {"6573": "Agile Media Network Inc."}), accuracy.page_ja("https://x.test", d, {"6573": "Agile Media Network Inc."})):
        assert html.count("WZEK0040.aspx?") == 50 and "570" in html and "31,453" in html
        assert "company/6573.html" in html and "company/7063.html" not in html  # ページのある会社にだけリンクする
    en = accuracy.page("https://x.test", d, {"6573": "Agile Media Network Inc."})
    assert "48 of 50" in en and ">Agile Media Network Inc.</a>" in en  # 英語版は会社ページと同じ英語名


def test_guide_example_takes_the_total_not_the_largest():
    """EDINET APIの解説に載せたコードで、共同保有の合計が取れるか（以前は「最大値」と書いていて、照合で見つけた誤りと同じだった）。"""
    import guides
    code = guides.API_EXAMPLE
    code = code[code.index("ratios = ["):code.index("print(")]
    e = "jplvh_cor:HoldingRatioOfShareCertificatesEtc"
    row = lambda ctx, v: {"要素ID": e, "コンテキストID": ctx, "値": v}
    joint = [row("FilingDateInstant_x-000FilerLargeVolumeHolder1Member", "0.2996"), row("FilingDateInstant_x-000JointHolder1Member", "0.01"), row("FilingDateInstant", "0.2349")]
    for rows, want in ((joint, 0.2349), ([joint[0], row("FilingDateInstant", "－")], 0.2996)):
        ns = {"rows": rows}
        exec(code, ns)
        assert ns["ratio"] == want
