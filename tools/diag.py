import csv, glob, json, os, re, sys, collections
sys.path.insert(0, "src")
import names as n, stakewatch as sw
key = os.environ["EDINET_API_KEY"]
rows = []
with open("codelist/EdinetcodeDlInfo.csv", encoding="cp932", errors="replace") as f:
    print(next(f).strip()); rows = list(csv.DictReader(f))
print(len(rows), list(rows[0]))
by = {r["ＥＤＩＮＥＴコード"].strip(): r for r in rows}
def show(r): return " | ".join((r.get(k) or "") for k in r)
tob = [i for f in sorted(glob.glob("data/tob/*.json")) for i in json.load(open(f))]
bare = sorted({t["target_edinet"] for t in tob if t["target"] == t["target_edinet"]})
print("== bare targets", len(bare), "in codelist", sum(b in by for b in bare))
for b in bare: print(b, show(by[b]) if b in by else "NOT IN LIST")
nocode = {t["target_edinet"] for t in tob if not t["code"]}
print("== no code", len(nocode), "in list", sum(b in by for b in nocode), "with sec code now", sum(bool((by.get(b) or {}).get("証券コード", "").strip()) for b in nocode))
N = n.Names(extra_caches=(n.CACHE_BF,))
h = {}
for f in sorted(glob.glob("data/filings/*.json")):
    for i in json.load(open(f)): h[i["doc_id"]] = i
latest = {}
for i in sorted(h.values(), key=lambda i: i["submitted"]):
    if i.get("code") and not sw.check_item(i): latest[N.fix_code(i["code"], i.get("issuer_ja") or i["issuer"])] = i
en_by_ja = collections.defaultdict(set)
for r in rows:
    if (r.get("提出者名（英字）") or "").strip(): en_by_ja[n.ja_key(r["提出者名"])].add(r["提出者名（英字）"].strip())
miss = [(c, i) for c, i in latest.items() if not N.issuer_en(c, i.get("issuer_ja") or i["issuer"])[0] and not n.is_english(i["issuer"])]
print("== companies", len(latest), "without english", len(miss))
for c, i in sorted(miss, key=lambda m: m[1]["submitted"], reverse=True):
    ja = i.get("issuer_ja") or i["issuer"]; k = n.ja_key(ja)
    rr = [r for r in rows if n.ja_key(r["提出者名"]) in (k, k.replace("投資証券", ""))]
    print(c, ja, i["submitted"][:10], "code in list" if c in N.edinet_by_code else "-", "||", "; ".join(show(r) for r in rr[:2]))
print("== 12/22 docs")
for m in sw.day_documents("2026-12-22", key):
    if m.get("docTypeCode") in ("240", "250", "260", "270") or m["docID"] in ("S100ZPPP", "S100ZPN6"): print(json.dumps(m, ensure_ascii=False))
for d in ("S100ZPF9", "S100ZPPP", "S100ZNRA", "S100ZPJV", "S100ZOS9"):
    print("==", d)
    for r in sw.fetch_csv_rows(d, key):
        e = r.get("要素ID") or ""
        if re.search(r"HoldingRatio|NameOfIssuer|FilerNameInEnglish|TotalNumberOfStocksEtcHeld|NameOfLargeShare|NameOrTradeName", e): print("  ", e, "|", r.get("コンテキストID"), "|", (r.get("値") or "")[:60])
