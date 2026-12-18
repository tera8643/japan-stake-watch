"""Japan Stake Watch (working title)
EDINETの大量保有報告書（5%ルール）を取得し、英語のダイジェストを自動生成する。
データ出典: EDINET（金融庁）。公共データ利用規約（PDL1.0）に基づき出典と加工の旨を明記する。
AI APIは使わず、構造化データを定型文で英語化する（費用0円）。
"""
from __future__ import annotations
import csv, io, json, os, re, sys, unicodedata, zipfile, datetime as dt
import urllib.request, urllib.parse

API = "https://api.edinet-fsa.go.jp/api/v2"
LARGE_HOLDING_CODES = {"350", "360"}  # 350=大量保有報告書(変更報告書含む) 360=訂正


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "stakewatch/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def list_filings(date: str, key: str) -> list[dict]:
    q = urllib.parse.urlencode({"date": date, "type": 2, "Subscription-Key": key})
    data = json.loads(_get(f"{API}/documents.json?{q}"))
    return [d for d in data.get("results", [])
            if d.get("docTypeCode") in LARGE_HOLDING_CODES
            and d.get("withdrawalStatus") == "0" and d.get("csvFlag") == "1"]


def fetch_csv_rows(doc_id: str, key: str) -> list[dict]:
    q = urllib.parse.urlencode({"type": 5, "Subscription-Key": key})
    return parse_csv_zip(_get(f"{API}/documents/{doc_id}?{q}"))


def parse_csv_zip(blob: bytes) -> list[dict]:
    rows: list[dict] = []
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in z.namelist():
            if not name.lower().endswith(".csv"):
                continue
            raw = z.read(name)
            text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")
            rows.extend(csv.DictReader(io.StringIO(text), delimiter="\t"))
    return rows


# --- 抽出（要素IDが版で変わっても拾えるよう、IDと日本語の項目名の両方で探す） ---
FIELDS = {
    "issuer": (r"NameOfIssuer", r"発行者の名称"),
    "filer_en": (r"FilerNameInEnglishDEI", r"英語表記"),
    "sec_code": (r"SecurityCodeOfIssuer", r"証券コード"),
    "ratio": (r"HoldingRatioOfShareCertificatesEtc$", r"株券等保有割合$"),
    "ratio_prev": (r"PerLastReport", r"直前の報告書に記載された株券等保有割合"),
    "purpose": (r"PurposeOfHolding", r"保有目的"),
    "proposal": (r"ActOfMakingImportantProposal", r"重要提案行為"),
    "reason": (r"ReasonForFilingChangeReport", r"変更報告書提出事由"),
}


RATIO_KEYS = {"ratio", "ratio_prev"}


def extract(rows: list[dict]) -> dict:
    """共同保有者がいる場合、保有割合は保有者別→合計の順に複数出るため最大値（＝合計）を採る。"""
    out: dict = {}
    for k in RATIO_KEYS:
        id_pat, label_pat = FIELDS[k]
        vals = []
        for r in rows:
            if re.search(id_pat, r.get("要素ID", "")) or re.search(label_pat, r.get("項目名", "")):
                try:
                    vals.append(float((r.get("値") or "").strip()))
                except ValueError:
                    pass
        if vals:
            out[k] = str(max(vals))
    for k, (id_pat, label_pat) in FIELDS.items():
        if k in RATIO_KEYS:
            continue
        for r in rows:
            eid, label = r.get("要素ID", ""), r.get("項目名", "")
            if re.search(id_pat, eid) or re.search(label_pat, label):
                v = (r.get("値") or "").strip()
                if v and v != "－":
                    out[k] = v
                    break
    return out


# --- 英語化（定型） ---
PURPOSE_MAP = [
    (r"重要提案行為", "May make proposals to management"),
    (r"経営参加|経営への関与", "Management participation"),
    (r"政策投資|取引関係", "Strategic / business-relationship holding"),
    (r"純投資", "Pure investment"),
    (r"安定株主|長期(的に|的な|)保有|長期安定", "Long-term stable shareholding"),
    (r"資本(業務)?提携|業務提携", "Capital / business alliance"),
    (r"役員|創業者|代表取締役|経営者", "Held by company officer / founder"),
    (r"資産管理(会社)?|相続|親族", "Family / asset-management holding"),
    (r"公開買付|子会社化|完全子会社", "Tender offer / making it a subsidiary"),
    (r"投資一任|顧客.*資産", "Discretionary investment for clients"),
    (r"担保", "Held as collateral"),
]


def purpose_en(text: str) -> str:
    for pat, en in PURPOSE_MAP:
        if re.search(pat, text or ""):
            return en
    return "Other (see original filing)"


def pct(v: str | None) -> float | None:
    try:
        f = float(v)  # EDINETは0.0572形式（実データで確認済み）
        return round(f * 100 if f <= 1 else f, 2)
    except (TypeError, ValueError):
        return None


def load_en_names(path: str = "codelist/EdinetcodeDlInfo.csv") -> tuple[dict, dict]:
    """EDINETコードリスト（EDINETサイトで配布、cp932）から英語名を引く。無ければ空。"""
    by_code, by_edinet = {}, {}
    if not os.path.exists(path):
        return by_code, by_edinet
    with open(path, encoding="cp932", errors="replace") as f:
        next(f)  # 1行目はダウンロード日等
        for r in csv.DictReader(f):
            en = (r.get("提出者名（英字）") or "").strip()
            if not en:
                continue
            by_edinet[r.get("ＥＤＩＮＥＴコード", "").strip()] = en
            code = (r.get("証券コード") or "").strip()[:4]
            if code:
                by_code[code] = en
    return by_code, by_edinet


EN_BY_CODE, EN_BY_EDINET = {}, {}


def nfkc(t: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", t or "")).strip()


def summarize(meta: dict, x: dict) -> dict:
    now, prev = pct(x.get("ratio")), pct(x.get("ratio_prev"))
    prop = x.get("proposal", "")
    activist = bool(re.search(r"重要提案行為", x.get("purpose", ""))) or bool(
        prop and not re.search(r"該当|なし|無|ありません|ない|^－$|^-$", prop))
    return {
        "doc_id": meta["docID"],
        "submitted": meta.get("submitDateTime", ""),
        "filer": nfkc(x.get("filer_en") or EN_BY_EDINET.get(meta.get("edinetCode", ""), meta.get("filerName", ""))),
        "issuer": nfkc(EN_BY_CODE.get((x.get("sec_code") or "")[:4], x.get("issuer", ""))),
        "issuer_ja": nfkc(x.get("issuer", "")),
        "purpose_ja": (x.get("purpose") or "")[:120],
        "code": (x.get("sec_code") or meta.get("secCode") or "")[:4],
        "ratio": now, "ratio_prev": prev,
        "change": None if (now is None or prev is None) else round(now - prev, 2),
        "purpose": purpose_en(x.get("purpose", "")),
        "activist_flag": activist,
        "is_amendment": meta.get("docTypeCode") == "360",
        "url": f"https://disclosure2.edinet-fsa.go.jp/WZEK0040.aspx?{meta['docID']}",
    }


SITE = os.environ.get("SITE_URL") or "https://tera8643.github.io/japan-stake-watch"
ACTIVIST_LONG = "Purpose includes making important proposals to management (activist intent)"


def _table(items: list[dict], with_purpose: bool = True) -> list[str]:
    """スマホのメールでも読めるよう列は最小限。社名は英語サイトの会社ページへリンク（検索流入とは別に回遊を作る）。"""
    head = "| Company | Filer | Stake | Change |" + (" Purpose |" if with_purpose else "")
    out = [head, "|---|---|--:|--:|" + ("---|" if with_purpose else "")]
    for i in items:
        st = f"{i['ratio']:.2f}%" if i["ratio"] is not None else "n/a"
        c = f"{i['change']:+.2f}pt" if i["change"] is not None else "**new**"
        amend = " (amended)" if i["is_amendment"] else ""
        co = f"[{i['issuer']}]({SITE}/company/{i['code']}.html) {i['code']}" if i.get("code") else i["issuer"]
        purpose = "Proposals to management ⚑" if i["purpose"] == ACTIVIST_LONG else i["purpose"]
        out.append(f"| {co} | {i['filer']}{amend} | {st} | {c} |" + (f" {purpose} |" if with_purpose else ""))
    return out


def render(items: list[dict], week_label: str, top_n: int = 25, web_url: str | None = None) -> str:
    """メールは読み切れる長さに絞る: ⚑の全件＋変動の大きい上位top_n件。"""
    act = [i for i in items if i["activist_flag"]]
    rest = sorted((i for i in items if not i["activist_flag"]), key=lambda i: -(abs(i["change"]) if i["change"] is not None else 100))
    n_new = sum(1 for i in items if i["change"] is None)
    n_up = sum(1 for i in items if (i["change"] or 0) > 0)
    n_down = sum(1 for i in items if (i["change"] or 0) < 0)
    lines = ["*Japan's large shareholding reports (the 5% rule), summarised in plain English. Facts from public filings only, not investment advice.*", "",
             f"## At a glance: {week_label}", "",
             f"- **{len(items)}** filings",
             f"- **{n_new}** new 5%+ positions, **{n_up}** increases, **{n_down}** decreases",
             f"- **{len(act)}** filers state that they may make proposals to management (⚑)", "",
             f"[Full list on the web →]({web_url or SITE}) · [All companies]({SITE}/companies.html) · [How we compile this]({SITE}/about.html)", ""]
    if act:
        lines += ["## ⚑ Filers that may make proposals to management", "",
                  "Includes activist investors, but also parent companies and tender offer bidders.", ""] + _table(act, with_purpose=False) + [""]
    if rest:
        lines += [f"## Biggest moves (top {min(top_n, len(rest))} of {len(rest)})", "",
                  "Change = points vs. the filer's previous report. **new** = first report (crossed 5%).", ""] + _table(rest[:top_n]) + [""]
    lines += ["---", "",
              "*Source: EDINET (Financial Services Agency of Japan), used under the Public Data License 1.0. "
              "Translated, summarized and edited by Japan Stake Watch; this is not the original government data. "
              "Names are shown in English where an official English name is available. Every reader receives the same content; "
              "nothing here is investment advice or a recommendation. Check the original filing before making decisions. "
              f"Spotted an error? Just reply to this email. [Methodology & disclaimer]({SITE}/about.html#disclaimer) · [Terms]({SITE}/terms.html) · [Privacy]({SITE}/privacy.html)*"]
    return "\n".join(lines)


def post_buttondown(subject: str, body: str, token: str, status: str = "draft",
                    email_type: str | None = None) -> None:
    payload = {"subject": subject, "body": body, "status": status}
    if email_type:  # 例: "premium"（有料読者のみ）。値はButtondown APIで要確認
        payload["email_type"] = email_type
    req = urllib.request.Request("https://api.buttondown.com/v1/emails", method="POST",
                                 data=json.dumps(payload).encode(),
                                 headers={"Authorization": f"Token {token}", "Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=60).read()


class QualityError(RuntimeError):
    """品質基準を満たさないときに送信を止める（GitHubがオーナーに失敗メールを自動送信）。"""


def quality_check(n_listed: int, items: list[dict], min_parse_rate: float = 0.7) -> None:
    if n_listed == 0:
        raise QualityError("対象期間の提出が0件（API障害の可能性）")
    ok = [i for i in items if i["ratio"] is not None and i["issuer"]]
    if len(ok) / n_listed < min_parse_rate:
        raise QualityError(f"抽出成功率が低い: {len(ok)}/{n_listed}")


def collect(end: dt.date, days: int, key: str) -> tuple[int, list[dict]]:
    n, items, debug = 0, [], []
    for d in range(days):
        day = (end - dt.timedelta(days=d)).isoformat()
        for meta in list_filings(day, key):
            n += 1
            try:
                rows = fetch_csv_rows(meta["docID"], key)
                if len(debug) < 3:  # 抽出ロジック検証用: 要素IDと項目名の一覧（値は短く切る）
                    debug.append({"docID": meta["docID"], "docDescription": meta.get("docDescription"),
                                  "rows": [[r.get("要素ID"), r.get("項目名"), (r.get("値") or "")[:40]] for r in rows]})
                items.append(summarize(meta, extract(rows)))
            except Exception as e:  # 1件の失敗で全体を止めない
                print(f"skip {meta.get('docID')}: {e}", file=sys.stderr)
    if debug:
        os.makedirs("data/debug", exist_ok=True)
        json.dump(debug, open(f"data/debug/{end.isoformat()}.json", "w"), ensure_ascii=False, indent=1)
    return n, items


def main() -> int:
    global EN_BY_CODE, EN_BY_EDINET
    EN_BY_CODE, EN_BY_EDINET = load_en_names()
    key = os.environ["EDINET_API_KEY"]
    mode = os.environ.get("MODE") or "weekly"  # weekly=無料版 / daily=有料速報
    end = dt.date.fromisoformat(os.environ.get("END_DATE", (dt.date.today() - dt.timedelta(days=1 if mode == "daily" else 0)).isoformat()))
    n, items = collect(end, 1 if mode == "daily" else 7, key)
    os.makedirs("data/filings", exist_ok=True)
    json.dump(items, open(f"data/filings/{end.isoformat()}-{mode}.json", "w"), ensure_ascii=False, indent=1)
    if mode == "daily" and os.environ.get("PAID_ENABLED", "0") != "1":
        print("paid tier not enabled; data saved only"); return 0
    if mode == "daily" and n == 0:
        print("no filings (holiday?)"); return 0
    quality_check(n, items)
    label = f"week ending {end.isoformat()}" if mode == "weekly" else f"daily alert {end.isoformat()}"
    web = f"{SITE}/week/{end.isoformat()}.html" if mode == "weekly" else SITE
    md = render(items, label, web_url=web)
    tok = os.environ.get("BUTTONDOWN_API_KEY")
    if tok:
        post_buttondown(f"Japan Stake Watch — {label}", md, tok, os.environ.get("SEND_STATUS", "draft"),
                        "premium" if mode == "daily" else None)
    print(f"{len(items)}/{n} filings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
