import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import filers, names, tob


def slug(n):
    if n in filers.SLUGS:
        return filers.SLUGS[n]
    return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-") if n.isascii() else None


def item(n, ed, en, ja, code="1111", ratio=10.0):
    return {"doc_id": f"S{n}", "submitted": f"2026-01-{n:02d} 10:00", "filer_edinet": ed, "filer": en, "filer_ja": ja, "code": code, "ratio": ratio}


def test_same_filer_spelled_differently_is_one_filer():
    its = [item(1, "E1", "Trust Up Corp.", "株式会社トラストアップ"), item(2, "E1", "Trust Up Co., Ltd.", "株式会社トラストアップ"),
           item(3, "E1", "Trust Up Co., Ltd.", "株式会社トラストアップ")]
    moved = filers.unify(its, slug)
    assert {i["filer"] for i in its} == {"Trust Up Co., Ltd."}
    assert moved == {"trust-up-corp": "trust-up-co-ltd"}       # 古いページは転送する
    assert not any(i.get("filer_then") for i in its)           # 社名変更ではない


def test_renamed_filer_uses_current_name_and_keeps_the_old_one():
    its = [item(1, "E1", "GFA Co., Ltd.", "GFA株式会社"), item(2, "E1", "GFA Co., Ltd.", "GFA株式会社"), item(3, "E1", "abc Co., Ltd.", "abc株式会社")]
    filers.unify(its, slug)
    assert [i["filer"] for i in its] == ["abc Co., Ltd."] * 3
    assert [i.get("filer_then") for i in its] == ["GFA Co., Ltd.", "GFA Co., Ltd.", None]


def test_different_people_with_the_same_english_name_are_kept_apart():
    its = [item(1, "E1", "Ken Suzuki", "鈴木 健", "1111"), item(2, "E2", "Ken Suzuki", "鈴木 賢", "2222")]
    moved = filers.unify(its, slug)
    assert [i["filer"] for i in its] == ["Ken Suzuki (鈴木 健)", "Ken Suzuki (鈴木 賢)"]
    assert slug(its[0]["filer"]) == "ken-suzuki-e1" and slug(its[1]["filer"]) == "ken-suzuki-e2"
    assert moved["ken-suzuki"] in ("ken-suzuki-e1", "ken-suzuki-e2")
    # 同じ会社への報告で日本語名も同じなら、コードが2つあっても同じ提出者
    same = [item(1, "E1", "Sapporo", "サッポロビール株式会社"), item(2, "E2", "Sapporo", "サッポロビール株式会社")]
    filers.unify(same, slug)
    assert {i["filer"] for i in same} == {"Sapporo"}


def test_tidy_names():
    assert filers.tidy("nakayama yosihito", True) == "Nakayama Yosihito"
    assert filers.tidy("watanabe frozen foods") == "Watanabe Frozen Foods"
    assert filers.tidy("fundnote") == "fundnote"               # 小文字の1語は、そういう社名として残す
    assert filers.tidy("(Renault)") == "Renault"
    assert filers.tidy("ORIX Corporation") == "ORIX Corporation"


def test_mistyped_code_of_a_delisted_company():
    nm = names.Names(codelist="", cache="/nonexistent.json", override="/nonexistent.csv")
    its = [{"issuer_ja": "レジル株式会社", "code": "176A"}] * 6 + [{"issuer_ja": "レジル株式会社", "code": "A176"}]
    its += [{"issuer_ja": "株式会社アルファ", "code": "3434"}] * 6 + [{"issuer_ja": "株式会社アルファ", "code": "4760"}]
    nm.learn(its)
    assert nm.fix_code("A176", "レジル株式会社") == "176A"
    assert nm.fix_code("4760", "株式会社アルファ") == "4760"   # 同じ名前の別会社は混ぜない


def test_second_offer_by_the_same_bidder_is_a_new_deal():
    def f(n, day, kind, target="Toyota", ed="E9"):
        return {"doc_id": n, "submitted": day + " 10:00", "kind": kind, "bidder": "B", "bidder_edinet": "E1", "target": target, "target_edinet": ed,
                "code": "7203" if ed == "E9" else "", "url": "u"}
    ds = tob.deals([f("1", "2026-03-31", "launched"), f("2", "2026-04-28", "result"), f("3", "2026-11-06", "launched"), f("4", "2026-12-08", "result")])
    assert [(d["launched"], d["submitted"][:10]) for d in ds] == [("2026-11-06", "2026-12-08"), ("2026-03-31", "2026-04-28")]
    # 対象会社のコードを書き間違えた届出書は、同じ買付者の続きの案件に戻す
    ds = tob.deals([f("1", "2026-07-30", "launched", tob.UNKNOWN, "E8"), f("2", "2026-09-11", "result")])
    assert len(ds) == 1 and ds[0]["launched"] == "2026-07-30" and ds[0]["target"] == "Toyota"


def test_offer_without_news_is_not_called_open():
    d = {"kind": "amended", "submitted": "2026-01-10 10:00"}
    assert tob.status(d, "2026-02-10").startswith("Open") and tob.status(d, "2026-12-25") == "No result on record"
