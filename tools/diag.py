import base64, concurrent.futures as cf, gzip, json, os, re, sys
sys.path.insert(0, "src")
import stakewatch as sw
key = os.environ["EDINET_API_KEY"]
def dump(tag, b):
    s = base64.b64encode(gzip.compress(b, 9)).decode()
    print("BEGIN-" + tag)
    for i in range(0, len(s), 4000): print("D:" + s[i:i+4000])
    print("END-" + tag)
dump("codelist", open("codelist/EdinetcodeDlInfo.csv", "rb").read())
metas, out = [], {}
for d in ("2026-12-21", "2026-12-22", "2026-12-23"):
    metas += [m for m in sw.day_documents(d, key) if m.get("docTypeCode") in ("350", "360", "240", "250", "260", "270", "280")]
def one(m):
    try:
        rows = sw.fetch_csv_rows(m["docID"], key)
        return m["docID"], [[r.get("要素ID"), r.get("項目名"), r.get("コンテキストID"), (r.get("値") or "")[:300]] for r in rows
                if re.search(r"Ratio|InEnglish|PurposeOfHolding|ActOfMaking|NameOfIssuer|SecurityCode|TotalNumberOfStocksEtcHeld|ReasonForFiling|DateWhen|TotalNumberOfHolders|JointHolders", r.get("要素ID") or "")]
    except Exception as e:
        return m["docID"], str(e)
L = [m for m in metas if m["docTypeCode"] in ("350", "360") and m.get("csvFlag") == "1" and m.get("withdrawalStatus") == "0"]
with cf.ThreadPoolExecutor(3) as ex:
    out = dict(ex.map(one, L))
print("docs", len(L), "errors", sum(isinstance(v, str) for v in out.values()))
dump("metas", json.dumps(metas, ensure_ascii=False).encode())
dump("rows", json.dumps(out, ensure_ascii=False).encode())
