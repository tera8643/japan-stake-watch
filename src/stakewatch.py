"""Japan Ownership Ledger (working title)
EDINETの大量保有報告書（5%ルール）を取得し、英語のダイジェストを自動生成する。
データ出典: EDINET（金融庁）。公共データ利用規約（PDL1.0）に基づき出典と加工の旨を明記する。
AI APIは使わず、構造化データを定型文で英語化する（費用0円）。
"""
from __future__ import annotations
import csv, glob, html, io, json, os, re, sys, unicodedata, zipfile, datetime as dt
import time, urllib.request, urllib.parse, urllib.error
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names as names_mod
import timeline
import tob

API = "https://api.edinet-fsa.go.jp/api/v2"
LARGE_HOLDING_CODES = {"350", "360"}  # 350=大量保有報告書(変更報告書含む) 360=訂正


JST = dt.timezone(dt.timedelta(hours=9))


def today_jst() -> dt.date:
    """日付は日本時間で決める（GitHubの起動が数時間遅れても、同じ号が同じ日付になる）。"""
    return dt.datetime.now(JST).date()


def _retry(fn, tries: int = 4, wait: float = 5.0):
    """一時的な障害（混雑・タイムアウト・5xx・429）は待って再試行する。4xxの誤りはすぐ失敗させる。"""
    for n in range(tries):
        try:
            return fn()
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or n == tries - 1:
                raise
            print(f"retry after HTTP {e.code}", file=sys.stderr)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            if n == tries - 1:
                raise
            print(f"retry after {e}", file=sys.stderr)
        time.sleep(wait * (3 ** n))


def _get(url: str) -> bytes:
    def once():
        req = urllib.request.Request(url, headers={"User-Agent": "stakewatch/0.1"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    return _retry(once)


_DOCS: dict = {}  # 日付→その日の書類一覧（大量保有と公開買付で同じ一覧を使い、API呼び出しを増やさない）


def day_documents(date: str, key: str) -> list[dict]:
    if date not in _DOCS:
        q = urllib.parse.urlencode({"date": date, "type": 2, "Subscription-Key": key})
        if len(_DOCS) > 40:
            _DOCS.clear()
        _DOCS[date] = json.loads(_get(f"{API}/documents.json?{q}")).get("results", []) or []
    return _DOCS[date]


def list_filings(date: str, key: str) -> list[dict]:
    return [d for d in day_documents(date, key)
            if d.get("docTypeCode") in LARGE_HOLDING_CODES
            and d.get("withdrawalStatus") == "0" and d.get("csvFlag") == "1"]


def withdrawn(date: str, key: str) -> set[str]:
    """その日の書類のうち、後から取り下げられたものの書類番号（取下日の一覧ではなく、元の提出日の一覧に印が付く）。"""
    return {d.get("docID") for d in day_documents(date, key) if d.get("withdrawalStatus") == "2"}


def list_tob(date: str, key: str) -> list[dict]:
    """公開買付関係の書類（同じ書類一覧から。追加の呼び出しなし）。"""
    return [d for d in day_documents(date, key) if d.get("docTypeCode") in tob.KIND]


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


# 「当該報告書を一旦取り下げた上で…」「変更報告書No.19につきましては…取下げいたします」。株主提案などの取り下げは含めない
_WITHDRAW = re.compile(r"報告書(?:(?:(?!提案|議案|申立|請求|買付|契約)[^。]){0,120}?取り?下げ|(?:No\.?\d+)?を撤回)", re.I)


def says_withdrawn(blob: bytes) -> bool:
    """訂正報告書の本文（ZIPの中のHTML）に、前の報告書を取り下げると書かれているか。"""
    seen = False
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in z.namelist():
            if not re.search(r"\.x?html?$", name, re.I):
                continue
            seen = True
            text = html.unescape(re.sub(r"<[^>]+>", "", z.read(name).decode("utf-8", "replace")))
            if _WITHDRAW.search(re.sub(r"\s+", "", text)):
                return True
    if not seen:
        raise ValueError("no HTML in the document")
    return False


_WD_FAILS = [0]  # 続けて失敗した回数。本文を取れない日に、1件ごとの再試行で週報を遅らせない


def note_withdrawal(it: dict, key: str) -> None:
    """訂正報告書が、前の報告書の「取り下げ」かどうかを記録する（withdraws）。CSVには取り下げの文が入らず、
    取り下げた報告書の割合がそのまま入っているので、本文を見ないと「今の保有」に見えてしまう。
    2026年6月にフィデリティが、提出者を書き間違えた報告書を約370件まとめて取り下げ、別の会社の名前で出し直した。"""
    if not it.get("is_amendment") or _WD_FAILS[0] >= 3:
        return
    try:
        q = urllib.parse.urlencode({"type": 1, "Subscription-Key": key})
        it["withdraws"] = says_withdrawn(_get(f"{API}/documents/{it['doc_id']}?{q}"))
        _WD_FAILS[0] = 0
    except Exception as e:  # noqa: BLE001  分からないときは記録しない（次の取り直しでもう一度見る）
        _WD_FAILS[0] += 1
        print(f"withdrawal check skipped {it.get('doc_id')}: {type(e).__name__}", file=sys.stderr)


# --- 抽出 ---
# 要素IDがある行はIDの完全一致だけで判定する。項目名の部分一致だと「証券コード、DEI」（＝提出者自身の証券コード）を
# 発行者の証券コードと取り違える（2026-12-19号で上場企業が提出した報告の約12%が提出者の社名で表示された不具合）。
# 要素IDが無い古い形式の行だけ、項目名の完全一致で判定する。
FIELDS = {
    "issuer": (r"(^|:)NameOfIssuer$", r"^発行者の名称$"),
    "filer_en": (r"(^|:)FilerNameInEnglishDEI$", r"^(氏名又は名称|提出者名)（英語表記）"),
    "sec_code": (r"(^|:)SecurityCodeOfIssuer$", r"^発行者の証券コード$"),
    "ratio": (r"(^|:)HoldingRatioOfShareCertificatesEtc$", r"^株券等保有割合$"),
    "ratio_prev": (r"(^|:)HoldingRatioOfShareCertificatesEtcPerLastReport$", r"^直前の報告書に記載された株券等保有割合$"),
    "purpose": (r"(^|:)PurposeOfHolding$", r"^保有目的$"),
    "proposal": (r"(^|:)ActOfMakingImportantProposal\w*$", r"^重要提案行為"),
    "reason": (r"(^|:)ReasonForFilingChangeReport\w*$", r"^変更報告書提出事由"),
    "event": (r"(^|:)DateWhenFilingRequirementAroseCoverPage$", r"^報告義務発生日、表紙$"),
    "title": (r"(^|:)DocumentTitleCoverPage$", r"^提出書類、表紙$"),
    "amends": (r"(^|:)IdentificationOfDocumentSubjectToAmendmentDEI$", r"^訂正対象書類の書類管理番号、DEI$"),
}

# 抽出の規則の版。値の取り方を変えたら上げる（backfill が古い版の報告を取り直す）。
#  2: 2026-12-23 合計行から割合を取る / 3: 2026-12-30 報告義務発生日・訂正の対象・表紙の書類名を記録
EXTRACT_V = 3

RATIO_KEYS = {"ratio", "ratio_prev"}
EMPTY = {"", "－", "-", "―", "ー", "—"}


def _match(r: dict, k: str) -> bool:
    id_pat, label_pat = FIELDS[k]
    eid = (r.get("要素ID") or "").strip()
    return bool(re.search(id_pat, eid)) if eid else bool(re.search(label_pat, (r.get("項目名") or "").strip()))


MEMBER = re.compile(r"(?:FilerLargeVolumeHolder|JointHolder)\d+Member")


def _member(r: dict) -> str:
    """行がどの保有者のものか（コンテキストIDの …FilerLargeVolumeHolder1Member / …JointHolder2Member）。合計や表紙の行は空文字。"""
    m = MEMBER.search(r.get("コンテキストID") or "")
    return m.group(0) if m else ""


def _num(v) -> float | None:
    try:
        return float((v or "").strip())
    except ValueError:
        return None


def name_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", html.unescape(s or "")).lower())


def _filer_member(rows: list[dict]) -> tuple[str, bool | None]:
    """提出者本人にあたる保有者と、表紙の英語名が保有者のどれかと一致するか（英語名が比べられないときは None）。
    野村アセットのように、提出者が筆頭の保有者として並んでいない報告がある。"""
    doc, by_mem = "", {}
    for r in rows:
        if _match(r, "filer_en"):
            v, m = (r.get("値") or "").strip(), _member(r)
            if m and v not in EMPTY:
                by_mem.setdefault(m, name_key(v))
            elif not m and not doc:
                doc = name_key(v)
    hit = next((m for m, k in by_mem.items() if k and k == doc), None)
    return hit or "FilerLargeVolumeHolder1Member", (bool(hit) if doc and by_mem else None)


def extract(rows: list[dict]) -> dict:
    """1件の報告から必要な項目を取り出す。

    共同保有の報告には、保有者ごとの割合と合計の割合が並ぶ。合計の行があれば合計を使い、無ければ最大値を採る。
    「直前の報告書の割合」は、合計欄も提出者本人の欄も空なら「初めての報告」とする。共同保有者の前回値を拾うと、
    初めての報告を「40.67%からの買い増し」と誤って伝えてしまう（2026-12-21 アクセンチュアの報告で確認）。"""
    out: dict = {}
    me, name_ok = _filer_member(rows)
    ratios: dict = {}
    for r in rows:
        for k in RATIO_KEYS:
            if _match(r, k):
                ratios.setdefault(_member(r), {}).setdefault(k, []).append(_num(r.get("値")))
    total = {k: next((v for v in vs if v is not None), None) for k, vs in ratios.get("", {}).items()}
    mem = {m: {k: next((v for v in vs if v is not None), None) for k, vs in d.items()} for m, d in ratios.items() if m}
    every = {k: [v for d in ratios.values() for v in d.get(k, []) if v is not None] for k in RATIO_KEYS}
    if every["ratio"]:
        out["ratio"] = str(total["ratio"] if mem and total.get("ratio") is not None else max(every["ratio"]))
    if every["ratio_prev"]:
        own_prev = mem.get(me, {}).get("ratio_prev")
        if mem and total.get("ratio_prev") is not None:
            out["ratio_prev"] = str(total["ratio_prev"])
        elif not mem or own_prev is not None:
            # 合計欄だけ空で各保有者の前回値がある報告は、足し合わせた値が前回の合計
            prevs = [d["ratio_prev"] for d in mem.values() if d.get("ratio_prev") is not None]
            out["ratio_prev"] = str(round(min(sum(prevs), 1.0), 6) if mem and total.get("ratio") is not None else max(every["ratio_prev"]))
    if len(mem) > 1:  # 共同保有: 本人だけの割合と、今回から加わった共同保有者の割合（合計の増加が本人の買い増しでないことを示すため）
        if mem.get(me, {}).get("ratio") is not None:
            out["own"] = str(mem[me]["ratio"])
        joined = sum(d.get("ratio") or 0 for m, d in mem.items() if m != me and d.get("ratio_prev") is None)
        if joined:
            out["joined"] = str(round(joined, 6))
    for k in FIELDS:
        if k in RATIO_KEYS:
            continue
        hits = [(r, (r.get("値") or "").strip()) for r in rows if _match(r, k)]
        hits = [(r, v) for r, v in hits if v not in EMPTY]
        if k in ("purpose", "proposal"):  # 共同保有では保有者ごとに書かれるので、提出者本人の欄を優先する
            hits.sort(key=lambda h: _member(h[0]) != me)
        elif k == "filer_en" and name_ok is False:  # 表紙に担当者・代表者の個人名が入っている報告がある → 保有者欄の名前を使う
            hits.sort(key=lambda h: _member(h[0]) != me)
            out["filer_en_from_holder"] = "1"
        if hits:
            out[k] = hits[0][1]
        if k == "purpose" and any(may_propose(v) for r, v in hits if _member(r) != me):
            out["joint_proposal"] = "1"  # 提出者本人ではなく共同保有者が、重要提案行為の可能性を書いている
    return out


def doc_kind(title: str, desc: str) -> str | None:
    """初めての報告（initial）か変更報告（change）か。表紙の書類名と、EDINETの書類一覧の書類名の両方を見る。

    書類一覧では「大量保有報告書」なのに表紙は「大量保有変更報告書」という報告があり、同じ日の3件がすべて「新規5%超」と表示されていた
    （2026-12-30 の照合で確認）。どちらかが変更報告書なら変更報告書として扱う。"""
    kinds = set()
    for t in (title, desc):
        t = re.sub(r"\(.*?(\)|$)", "", unicodedata.normalize("NFKC", t or ""))  # 「訂正報告書（大量保有報告書・変更報告書）」の括弧内は種類ではない
        if "変更" in t:
            kinds.add("change")
        elif "大量保有報告書" in t:
            kinds.add("initial")
    return "change" if "change" in kinds else "initial" if kinds else None


# --- 英語化（定型） ---
PURPOSE_MAP = [
    (r"重要提案行為", "May make proposals to management"),
    (r"公開買付|非公開化|子会社化|完全子会社|株式交換", "Tender offer / taking private / making it a subsidiary"),
    (r"経営参加|経営参画|経営支援|事業育成|経営に参(画|加)|経営への(関与|参加)|経営権|経営支配権|^経営関与$|^会社経営のため", "Management participation"),
    (r"退職給付信託|年金信託", "Retirement benefit (pension) trust"),
    (r"スポンサー", "REIT sponsor holding"),
    (r"財団|基本財産|基本財源|社会貢献", "Foundation endowment"),
    (r"信託財産|信託業務|受託資産|ストックオプションの受託", "Held as trustee (trust assets)"),
    (r"グループの資産運用|管理下にあるファンド|投資事業(有限責任)?組合", "Pure investment for clients (asset manager)"),
    (r"金融商品取引業|証券業務|ディーリング|短期売買|借入権|商品在庫|一時保有|一時的な保有|トレーディング|マーケットメイク|貸株|借株", "Securities business (trading inventory / stock lending)"),
    (r"投資一任|投資運用契約|消極的投資|顧客.*(資産|財産|代理)|(代理|委託).*顧客|運用財産|ファンドの運用", "Pure investment for clients (asset manager)"),
    (r"政策投資|政策保有|取引関係|グループ間取引|業務上の連携|良好な関係|関係(の)?(維持|強化|継続)|シナジー|事業連携|戦略的(な)?関係|事業上の関係|業務上の関係|事業面|協業|取引先", "Strategic / business-relationship holding"),
    (r"資本(業務)?提携|業務提携|資本面.{0,10}提携|提携", "Capital / business alliance"),
    (r"親会社|母体企業|グループ会社|関係会社|持分法", "Parent / group company holding"),
    (r"建設的(な)?対話|エンゲージメント|助言|提案|アクティビズム", "Engagement / dialogue with management"),
    (r"純投資|投資育成|投資目的|投資利益|ポートフォリオ投資|キャピタルゲイン|配当(収入|収益)", "Pure investment"),
    (r"安定株主|安定保有|長期(的に|的な|的|)保有|長期安定|経営(全般)?の安定|安定化|継続保有", "Long-term stable shareholding"),
    (r"役員|取締役として|創業者|創業家|代表取締役|経営者|従業員持株|取引先持株|持株会", "Held by company officer / founder / shareholding association"),
    (r"資産管理(会社)?|相続|親族|贈与", "Family / asset-management holding"),
    (r"新株予約権|転換社債|第三者割当", "Acquired via warrants / third-party allotment"),
    (r"担保", "Held as collateral"),
]


NEGATIVE = r"(ない|無い|なし|無し|無|ません)$"


def may_propose(text: str) -> bool:
    """保有目的の文が「重要提案行為等を行う（可能性がある）」と述べているか。

    「重要提案行為等を行うことを目的とするものではありません」のような否定の文を†にしない（2026-12-21 シンプレクスの報告で誤表示を確認）。
    「現時点で予定はないが、今後提案する可能性がある」は、可能性があると述べているので†にする。"""
    t = nfkc(text)
    for m in re.finditer(r"重要な?提案行為", t):
        sentence = re.split(r"。|(?<=.)重要な?提案行為", t[m.start():])[0]
        head, _, tail = sentence.partition("が、")
        if not re.search(NEGATIVE, re.sub(r"[\s)）」]+$", "", head)):
            return True
        if re.search(r"可能性|ことがあ|場合があ|検討", tail):
            return True
    return False


def proposal_stated(text: str) -> bool:
    """「重要提案行為等」の欄に中身が書かれているか（「該当なし」「特にありません」などは中身なし）。"""
    t = nfkc(text)
    if not t or t in {nfkc(e) for e in EMPTY}:
        return False
    first = re.split(r"。", t)[0]
    if len(first) <= 60 and re.search(r"該当|なし|無|ありません|ない|ございません", first):
        return bool(re.search(r"可能性が?あ", t))
    return True


def purpose_en(text: str) -> str:
    """最初の文（「なお」「但し」以降の補足を除く）で分類し、決まらなければ全文で分類する。
    補足には「担保契約」「公開買付」など本来の保有目的ではない語がよく出るため。"""
    t = nfkc(text)
    if not t or re.fullmatch(r"・?(該当(事項)?(は)?(なし|無し|無|ありません)|なし|-)。?", t):
        return "Not stated"
    if may_propose(t):
        return PURPOSE_MAP[0][1]
    t = re.sub(r"[^。、(（]*重要な?提案行為[^。)）]*", "", t)  # 残っているのは否定の文なので、分類に使わない
    if re.fullmatch(r"(全(て|部)を)?売却(した|しました)(ため|為)。?", t):
        return "Sold (no longer held)"
    main = re.split(r"。|なお、|但し、|ただし、", t.lstrip("・"))[0]
    for scope in (main, t):
        for pat, en in PURPOSE_MAP[1:]:  # 先頭の「重要提案行為」は上で判定済み
            if re.search(pat, scope):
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
NAMES: names_mod.Names | None = None


def nfkc(t: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", html.unescape(t or ""))).strip()


def issuer_name(code: str, ja: str) -> str:
    en = NAMES.issuer_en(code, ja)[0] if NAMES else (EN_BY_CODE.get(code) or names_mod.latin_name(ja))
    return nfkc(en or ja)


def filer_name(en: str | None, ja: str, edinet: str) -> str:
    """提出者の英語名。報告に書かれた英語名を使うが、日本語の社名が今のコードリストと同じなのに英語名がまったく別なら
    （代表者の個人名や別会社の名前の誤記）、コードリストの英語名を使う。社名変更前の報告は当時の名前のままにする。"""
    listed = (NAMES.en_by_edinet.get(edinet) if NAMES else None) or EN_BY_EDINET.get(edinet)
    en = nfkc(en or "")
    if en and listed and NAMES and names_mod.ja_key(NAMES.ja_by_edinet.get(edinet, "")) == names_mod.ja_key(ja) \
            and not names_mod.same_name(en, listed):
        return nfkc(listed)
    return nfkc(en or listed or ja)


def summarize(meta: dict, x: dict) -> dict:
    now, prev = pct(x.get("ratio")), pct(x.get("ratio_prev"))
    desc = meta.get("docDescription") or ""
    kind = doc_kind(x.get("title", ""), desc)
    if kind == "initial" and prev == 0:  # 初めての報告で「直前の割合」に0と書く提出者がいる
        prev = None
    activist = may_propose(x.get("purpose", "")) or proposal_stated(x.get("proposal", ""))
    code = (x.get("sec_code") or meta.get("secCode") or "")[:4]
    code = NAMES.fix_code(code, nfkc(x.get("issuer", ""))) if NAMES else code  # 提出者の打ち間違い（3133→3313 など）
    out = {
        "doc_id": meta["docID"],
        "submitted": meta.get("submitDateTime", ""),
        "filer": filer_name(x.get("filer_en"), meta.get("filerName", ""), meta.get("edinetCode", "")),
        "filer_ja": nfkc(meta.get("filerName", "")),
        "filer_edinet": meta.get("edinetCode", ""),
        "issuer": issuer_name(code, x.get("issuer", "")),
        "issuer_ja": nfkc(x.get("issuer", "")),
        "purpose_ja": (x.get("purpose") or "")[:120],
        "code": code,
        "ratio": now, "ratio_prev": prev,
        "change": None if (now is None or prev is None) else round(now - prev, 2),
        "purpose": purpose_en(x.get("purpose", "")),
        "activist_flag": activist,
        "is_amendment": meta.get("docTypeCode") == "360",
        "url": f"https://disclosure2.edinet-fsa.go.jp/WZEK0040.aspx?{meta['docID']}",
    }
    if kind:
        out["kind"] = kind
    if meta.get("issuerEdinetCode"):
        out["issuer_edinet"] = meta["issuerEdinetCode"]
    for k in ("own", "joined"):
        if pct(x.get(k)) is not None:
            out[k] = pct(x[k])
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.get("event", "")):
        out["event"] = x["event"]
    if out["is_amendment"] and re.fullmatch(r"S[0-9A-Z]{7}", x.get("amends", "")):
        out["amends"] = x["amends"]
    if x.get("joint_proposal") and not activist:
        out["joint_proposal"] = True
    out["v"] = EXTRACT_V
    return out


SITE = os.environ.get("SITE_URL") or "https://tera8643.github.io/japan-stake-watch"
SIGNUP = os.environ.get("SIGNUP_URL") or "https://buttondown.com/JapanOwnershipLedger"
ACTIVIST_LONG = "Purpose includes making important proposals to management (activist intent)"


def _table(items: list[dict], with_purpose: bool = True) -> list[str]:
    """スマホのメールでも読めるよう列は最小限。社名は英語サイトの会社ページへリンク（検索流入とは別に回遊を作る）。"""
    head = "| Company | Filer | Stake | Change |" + (" Purpose |" if with_purpose else "")
    out = [head, "|---|---|--:|--:|" + ("---|" if with_purpose else "")]
    for i in items:
        st = f"{i['ratio']:.2f}%" if i["ratio"] is not None else "n/a"
        c = f"{i['change']:+.2f}pt" if i["change"] is not None else "first report" if i["is_amendment"] else "**new**"
        if i["ratio"] == 0 and i["change"] is not None:
            c += " (exited)"
        elif i["ratio"] is not None and i["ratio"] < 5 and (i["ratio_prev"] or 0) >= 5:
            c += " (fell below 5%)"
        if joined_only(i):
            c += " (joint holder added)"
        if i.get("note"):
            c += " (check filing)"
        if i.get("_late"):
            c += f" (filed late, as of {i['_late']})"
        amend = f" ({timeline.note(i)})" if i["is_amendment"] else ""
        co = f"[{i['issuer']}]({SITE}/company/{i['code']}.html) {i['code']}" if i.get("code") else i["issuer"]
        purpose = "Proposals to management †" if i["purpose"] == ACTIVIST_LONG else i["purpose"]
        out.append(f"| {co} | {i['filer']}{amend} | {st} | {c} |" + (f" {purpose} |" if with_purpose else ""))
    return out


def joined_only(i: dict) -> bool:
    """合計の増加が、本人の買い増しではなく共同保有者が加わったことによるものか。"""
    return bool(i.get("change") and i["change"] >= 1 and (i.get("joined") or 0) >= 0.8 * i["change"])


def _weight(i: dict) -> float:
    """動きの大きさ。初めての報告は、0%から今の割合まで増えたものとして数える。"""
    return abs(i["change"]) if i["change"] is not None else (i["ratio"] or 0)


def _latest_pairs(items: list[dict]) -> list[dict]:
    """同じ提出者×同じ会社の報告が複数あれば最新だけ残す（ハイライトの重複を防ぐ）。"""
    out: dict = {}
    for i in sorted(items, key=timeline.seq):  # 古い報告の訂正を、新しい報告より後に置かない
        out[(i.get("filer_edinet") or i["filer"], i.get("code"))] = i
    return list(out.values())


def highlights(items: list[dict], site: str | None = None, limit: int = 8, picked: list | None = None) -> list[str]:
    """今週の注目点を事実だけの短い英文で作る（Markdown）。評価・推奨の言葉は使わない。"""
    site = site or SITE
    # 訂正と、何か月も前の保有を遅れて出した報告は「今週の動き」ではない。同じ週のうちに訂正された報告は、直した割合で載せる
    items = [timeline.current(i) for i in _latest_pairs([i for i in items if not i.get("is_amendment")])
             if not i.get("check") and i.get("ratio") is not None and not i.get("_late")]

    def co(i):
        return f"[{i['issuer']}]({site}/company/{i['code']}.html) ({i['code']})"

    out: list[str] = []
    seen: set = set()

    def add(i, text) -> bool:
        if i["code"] in seen or len(out) >= limit:  # 同じ会社の話は1つだけ（買収では買い手と売り手が同じ週に報告する）
            return False
        seen.add(i["code"])
        out.append(text)
        if picked is not None:  # サイトで「何を意味するか」を添えるため、選んだ報告も返す
            picked.append(i)
        return True

    def take(n, cands, key, tell):
        """並べた順に n 件まで載せる（同じ会社がもう載っていれば、次の候補に進む）。"""
        for i in sorted(cands, key=key):
            n -= n > 0 and tell(i)

    def new(i):
        why = "" if re.match(r"Other|Not stated", i["purpose"]) else f". Stated purpose: {i['purpose'].lower()}"
        why = " and states it may make proposals to management" if i["activist_flag"] else why
        own = f", together with joint holders ({i['own']:.2f}% on its own)" if group(i) else ""
        own += "," if own and i["activist_flag"] else ""
        return add(i, f"**{i['filer']}** disclosed a new **{i['ratio']:.2f}%** stake in {co(i)}{own}{why}" + (" †" if i["activist_flag"] else ""))

    def group(i):
        return i.get("own") is not None and i["ratio"] - i["own"] >= 1

    def who(i, verb):  # 合計のうち本人以外の分が大きいときは、本人だけの売買のように書かない
        return f"**{i['filer']}** " + (f"and joint holders {verb} their combined stake" if group(i) else f"{verb} its stake")

    def cut(i):
        if i["ratio"] == 0:
            return add(i, f"**{i['filer']}** sold out of {co(i)} (previously {i['ratio_prev']:.2f}%)")
        return add(i, f"{who(i, 'cut')} in {co(i)} from {i['ratio_prev']:.2f}% to **{i['ratio']:.2f}%**")

    # 経営への提案の可能性（†）を先に。過半数を持つ親会社や買収者より、少数株主の動きを優先する
    first = [i for i in items if i["change"] is None]
    up = [i for i in items if (i["change"] or 0) >= 1 and not joined_only(i)]  # 1ポイント未満は注目点にしない
    take(2, (i for i in first if i["activist_flag"]), lambda i: (i["ratio"] >= 50, -i["ratio"]), new)
    take(2, (i for i in up if i["activist_flag"]), lambda i: (i["ratio"] >= 50, -i["change"]), lambda i: add(
        i, f"{who(i, 'raised')} in {co(i)} to **{i['ratio']:.2f}%** (+{i['change']:.2f}pt) and {'state they' if group(i) else 'states it'} may make proposals to management †"))
    take(2, first, lambda i: -i["ratio"], new)  # 大きな新規は、† の有無にかかわらず載せる（買収の成立など）
    take(1, (i for i in up if not i["activist_flag"]), lambda i: -i["change"], lambda i: add(
        i, f"{who(i, 'raised')} in {co(i)} from {i['ratio_prev']:.2f}% to **{i['ratio']:.2f}%**"))
    take(1, (i for i in items if (i["change"] or 0) < 0), lambda i: i["change"], cut)
    return out


def fill_previous(items: list[dict], history: list[dict]) -> None:
    """変更報告書なのに「直前の割合」が空の報告は、こちらで記録している前回の報告の割合で補う（無ければ check_item が保留にする）。
    訂正報告書は、訂正の元になった報告から種類と前回の割合を引き継ぐ（変更報告書の訂正を「新規5%超」と誤らないため）。"""
    pool = {i["doc_id"]: i for i in history + items}
    timeline.mark_withdrawn(pool)
    last: dict = {}
    orig: dict = defaultdict(list)
    for i in sorted((i for i in pool.values() if not timeline.void(i)), key=lambda i: i.get("submitted", "")):
        k = timeline.group_key(i)
        if i.get("is_amendment"):
            known = bool(i.get("amends") or i.get("event"))
            o = timeline.target_of(i, pool, orig[k]) or (orig[k][-1] if orig[k] and not known else None)
            if o and i.get("ratio_prev") is None and i.get("ratio") is not None and i.get("kind") != "initial":
                i["kind"] = i.get("kind") or o.get("kind")
                if o.get("ratio_prev") is not None:
                    i["ratio_prev"], i["change"] = o["ratio_prev"], round(i["ratio"] - o["ratio_prev"], 2)
            if o and orig[k] and o is orig[k][-1] and i.get("ratio") is not None:
                last[k] = i["ratio"]  # いちばん新しい報告の訂正だけが、次の報告の「前回」になる
            continue
        if i.get("kind") == "change" and i.get("ratio_prev") is None and i.get("ratio") is not None and k in last:
            i["ratio_prev"], i["change"] = last[k], round(i["ratio"] - last[k], 2)
        orig[k].append(i)
        if i.get("ratio") is not None:
            last[k] = i["ratio"]


def consistency_notes(items: list[dict], history: list[dict] | None = None, tol: float = 0.5) -> None:
    """怪しい値の検出（保留まではしない注意喚起）。同じ提出者×会社について、今回の報告に書かれた「前回の割合」が、
    こちらで記録している前回の報告（訂正されていれば訂正後）の割合と食い違う場合に note を付ける。"""
    last: dict = {}
    pool = {i["doc_id"]: i for i in (history or []) + items if not timeline.void(i)}
    timeline.annotate(list(pool.values()))
    for i in sorted(pool.values(), key=timeline.seq):
        if i.get("is_amendment"):
            continue
        k = timeline.group_key(i)
        p = last.get(k)
        stated = i.get("ratio_prev")
        if p and stated is not None:
            seen = [r for r in (p.get("ratio"), timeline.current(p).get("ratio")) if r is not None]  # 訂正の前に出た報告は、訂正前の割合を「前回」と書いている
            if seen and all(abs(stated - r) > tol for r in seen):
                i["note"] = (f"This filing states a previous stake of {stated:.2f}%, but the filer's last report we recorded "
                             f"({p.get('submitted', '')[:10]}) showed {seen[-1]:.2f}%. Check the original filing.")
        if i.get("ratio") is not None and not i.get("check"):
            last[k] = i


def notice(today: str | None = None, path: str = "data/notice.md") -> str | None:
    """お知らせ（訂正など）を次号の冒頭に載せる。1行目は 'until: YYYY-MM-DD'（この日を過ぎたら載せない）。"""
    if not os.path.exists(path):
        return None
    lines = open(path, encoding="utf-8").read().strip().splitlines()
    if not lines:
        return None
    if lines[0].startswith("until:"):
        if (today or dt.date.today().isoformat()) > lines[0].split(":", 1)[1].strip():
            return None
        lines = lines[1:]
    return "\n".join(lines).strip() or None


def render(items: list[dict], week_label: str, top_n: int = 25, web_url: str | None = None, tob_items: list[dict] | None = None,
           developing: list[dict] | None = None) -> str:
    """メールは読み切れる長さに絞る: †の全件＋変動の大きい上位top_n件。"""
    held = sum(1 for i in items if i.get("check"))
    items = [i for i in items if not i.get("check")]
    pairs = _latest_pairs(items)  # 同じ提出者×会社の連続した報告は最新の1行にまとめる
    act = sorted((i for i in pairs if i["activist_flag"]), key=lambda i: -_weight(i))
    rest = sorted((i for i in pairs if not i["activist_flag"]), key=lambda i: -_weight(i))
    n_new, n_up, n_down, n_amend = timeline.moves(items)
    n_flat = len(items) - n_new - n_up - n_down - n_amend
    lines = ["*Japan's large shareholding reports (the 5% rule), summarised in plain English. Facts from public filings only, not investment advice.*", "",
             f"## At a glance: {week_label}", "",
             f"- **{len(items)}** filings",
             f"- **{n_new}** new 5%+ positions, **{n_up}** increases, **{n_down}** decreases"
             + (f", **{n_flat}** with no change in the stake" if n_flat else "")
             + (f", **{n_amend}** correction{'s' if n_amend != 1 else ''} to earlier reports" if n_amend else ""),
             f"- **{len(act)}** filers state that they may make proposals to management (†)"]
    if held:
        lines.append(f"- {held} filing{'s' if held != 1 else ''} held back for verification (not shown)")
    lines += ["",
             f"[Full list on the web →]({web_url or SITE}) · [All companies]({SITE}/companies.html) · [How we compile this]({SITE}/about.html)", ""]
    note = notice()
    if note:
        lines = [f"> {l}" if l else ">" for l in note.splitlines()] + [""] + lines
    import explain  # 「何を意味するか」の一文と「進行中の動き」（サイトと同じ規則）
    picked: list = []
    hl = highlights(items, picked=picked)
    bids = [d for d in tob.deals(tob_items or []) if d["kind"] == "launched" and not d.get("self_tender")]
    if hl or bids:
        lines += ["## This week in brief", ""]
        for d in bids[:3]:
            co = f"[{d['target']}]({SITE}/company/{d['code']}.html) ({d['code']})" if d.get("code") else d["target"]
            lines.append(f"- **{d['bidder']}** launched a tender offer for {co}")
        for h, i in zip(hl, picked):
            m = explain.meaning(i)
            lines.append(f"- {h}" + (f"  \n  *{m}*" if m else ""))
        lines += ["", f"*New to these filings? [Read the ledger in three minutes]({SITE}/start/): the one rule, how to read a line, and what a third or a half of a company lets a holder do.*", ""]
    if developing:
        lines += ["## Developing", "", "Positions that are still moving, chosen by fixed rules from the filings. Each shows the next legal threshold and how far away it is.", ""]
        for d in developing:
            last, nm = d["last"], d["next"]
            lines += [f"**[{explain.headline_text(d).replace('[', '(').replace(']', ')')}]({SITE}/company/{d['code']}.html)**  ",
                      f"{d['start']:.2f}% → **{last['ratio']:.2f}%** over {d['n_filings']} filings, {d['since']} to {last['submitted'][:10]}."
                      + (f" Next mark: {nm[1]} ({nm[0]:.1f}%), {nm[0] - last['ratio']:.1f} points away: {explain.AIM[nm[0]]}." if nm else ""), ""]
        lines += [f"[All developing positions, and a Follow button for each →]({SITE}/developing.html)", ""]
    if act:
        lines += ["## † Filers that may make proposals to management", "",
                  "Includes activist investors, but also parent companies and tender offer bidders.", ""] + _table(act, with_purpose=False) + [""]
    if rest:
        lines += [f"## Biggest moves (top {min(top_n, len(rest))} of {len(rest)})", "",
                  "Change = points vs. the filer's previous report. **new** = first report (crossed 5%), ranked by its full size. "
                  "Where a filer reported several times on one company this week, only the latest report is shown.", ""] + _table(rest[:top_n]) + [""]
    lines += tob.render_md(tob_items or [], SITE)
    try:  # 読者の質問への回答（直近2週間に公開したものを1つ）
        import questions as _qa
        lines += _qa.email_md(SITE, _qa.load(), today_jst().isoformat())
    except Exception as e:  # noqa: BLE001  質問欄の不具合で週報を止めない
        print(f"reader question skipped: {e}", file=sys.stderr)
    lines += ["---", "",
              f"**Forwarded this email?** [Subscribe free]({SIGNUP}) to get it every Saturday. "
              "Know someone who follows Japanese companies? Forward this to them.", "",
              "*Source: EDINET (Financial Services Agency of Japan), used under the Public Data License 1.0. "
              "Translated, summarized and edited by Japan Ownership Ledger; this is not the original government data. "
              "Names are shown in English where an official English name is available. Every reader receives the same content; "
              "nothing here is investment advice or a recommendation. Check the original filing before making decisions. "
              f"Spotted an error? Just reply to this email. [Methodology & disclaimer]({SITE}/about.html#disclaimer) · [Terms]({SITE}/terms.html) · [Privacy]({SITE}/privacy.html)*"]
    return "\n".join(lines)


def post_buttondown(subject: str, body: str, token: str, status: str = "draft",
                    email_type: str | None = None) -> None:
    payload = {"subject": subject, "body": body, "status": status}
    if email_type:  # 例: "premium"（有料読者のみ）。値はButtondown APIで要確認
        payload["email_type"] = email_type
    headers = {"Authorization": f"Token {token}", "Content-Type": "application/json"}
    if status == "about_to_send":  # Buttondownは即時送信に確認用ヘッダーを要求する（無いと400 sending_requires_confirmation）
        headers["X-Buttondown-Live-Dangerously"] = "true"
    req = urllib.request.Request("https://api.buttondown.com/v1/emails", method="POST",
                                 data=json.dumps(payload).encode(), headers=headers)
    try:
        urllib.request.urlopen(req, timeout=60).read()
    except urllib.error.HTTPError as e:  # 原因が分かるよう応答本文をログに残す（APIキーは含まれない）
        print(f"Buttondown error {e.code}: {e.read()[:500]!r}", file=sys.stderr)
        raise


def check_item(i: dict) -> str | None:
    """配信前の個別チェック。理由を返した報告はメール・サイトに載せず、原データを保存して後で検証する。"""
    r, p = i.get("ratio"), i.get("ratio_prev")
    if i.get("withdrawn"):
        return "withdrawn on EDINET"
    if i.get("withdraws"):
        return "withdraws an earlier report"
    if r is None:
        return "no ratio"
    if not (0 <= r <= 100) or (p is not None and not (0 <= p <= 100)):
        return "ratio out of range"
    if not i.get("issuer") or not re.fullmatch(r"[0-9A-Z]{4}", i.get("code") or ""):
        return "missing issuer or code"
    if r < 5 and (p is None or p < 5):
        return "both below 5%"  # 通常は5%以上か、5%未満に下がった報告のみ。共同保有の合計を取り違えた可能性
    if i.get("kind") == "change" and p is None:
        return "change report without a previous stake"  # そのまま載せると「新規5%超」と誤って表示される
    return None


def _bd_get(path: str, token: str) -> dict:
    req = urllib.request.Request(f"https://api.buttondown.com/v1/{path}", headers={"Authorization": f"Token {token}"})
    return _retry(lambda: json.loads(urllib.request.urlopen(req, timeout=60).read()), tries=3)


def already_sent(subject: str, token: str) -> bool:
    """同じ件名のメールがButtondownに既にあるか（再実行で二重送信しないため）。確認できないときは例外にして送らない。"""
    emails = _bd_get("emails", token).get("results", [])
    return any(e.get("subject") == subject and e.get("status") not in ("draft",) for e in emails)


def marker_path(end: dt.date, mode: str) -> str:
    return f"data/sent/{end.isoformat()}-{mode}.json"


def write_marker(end: dt.date, mode: str, status: str, reason: str = "") -> None:
    """配信の結果を残す（sent=送信済み / stopped=安全装置で停止）。見張り役（watchdog）が読み、再実行や通知を判断する。"""
    os.makedirs("data/sent", exist_ok=True)
    json.dump({"status": status, "reason": reason, "at": dt.datetime.now(JST).isoformat(timespec="minutes")},
              open(marker_path(end, mode), "w"), ensure_ascii=False)


def record_metrics(token: str, today: str, path: str = "data/metrics.csv") -> None:
    """週1回、登録者数と直近に送ったメールの反応を記録する（人数・件数だけ。個人情報は保存しない）。
    失敗しても配信は止めない。"""
    try:
        subs = _bd_get("subscribers?type=regular", token).get("count")
        emails = [e for e in _bd_get("emails", token).get("results", []) if e.get("status") == "sent"]
        last = max(emails, key=lambda e: e.get("publish_date") or "", default=None)
        a = _bd_get(f"emails/{last['id']}/analytics", token) if last else {}
        row = [today, subs, (last or {}).get("publish_date", "")[:10], a.get("recipients"), a.get("deliveries"),
               a.get("opens"), a.get("clicks"), a.get("unsubscriptions"), a.get("subscriptions")]
    except Exception as e:  # noqa: BLE001
        print(f"metrics skipped: {e}", file=sys.stderr)
        return
    new = not os.path.exists(path)
    with open(path, "a") as f:
        if new:
            f.write("date,subscribers,last_email_date,recipients,deliveries,opens,clicks,unsubscriptions,new_subscriptions\n")
        f.write(",".join("" if v is None else str(v) for v in row) + "\n")


def source_counts(subscribers: list[dict]) -> list[tuple]:
    """登録者を「どのページのフォームから来たか」で数える（人数だけ。メールアドレス等は残さない）。
    utm_medium = ページの種類（company / guide / week など）、page = 登録したページのパス。"""
    from urllib.parse import urlparse
    cnt: dict[tuple, int] = {}
    for s in subscribers:
        ref = urlparse(s.get("referrer_url") or "")
        page = ref.path.rstrip("/").split("/japan-stake-watch", 1)[-1] or ("/" if ref.netloc else "")
        k = (s.get("type") or "", s.get("utm_medium") or "", s.get("utm_campaign") or "",
             ref.netloc if ref.netloc and "github.io" not in ref.netloc else "", page if "github.io" in ref.netloc else "")
        cnt[k] = cnt.get(k, 0) + 1
    return sorted(((*k, n) for k, n in cnt.items()), key=lambda r: -r[-1])


def record_sources(token: str, today: str, path: str = "data/signups_by_source.csv") -> None:
    """週1回、登録の入口別の人数を上書き保存する（履歴はgitに残る）。regular=確認済み、unactivated=確認メール未クリック。"""
    try:
        subs = []
        for t in ("regular", "unactivated"):
            page = 1
            while page <= 50:
                r = _bd_get(f"subscribers?type={t}&page={page}", token)
                subs += r.get("results", [])
                if not r.get("next"):
                    break
                page += 1
        rows = source_counts(subs)
        nq = sum(1 for x in subs if "reader-question" in (x.get("tags") or []) and (x.get("metadata") or {}).get("question"))
        print(f"reader questions in Buttondown (tag reader-question): {nq}")  # 中身はButtondownの管理画面で確認（公開ログに書かない）
    except Exception as e:  # noqa: BLE001
        print(f"sources skipped: {e}", file=sys.stderr)
        return
    with open(path, "w") as f:
        f.write("as_of,type,utm_medium,utm_campaign,other_site,page,subscribers\n")
        for r in rows:
            f.write(",".join([today] + [str(x).replace(",", " ") for x in r]) + "\n")


class QualityError(RuntimeError):
    """品質基準を満たさないときに送信を止める（GitHubがオーナーに失敗メールを自動送信）。
    transient=True は一時的な障害の可能性が高いもの（時間をおいて再実行すれば直りうる）。"""
    def __init__(self, msg: str, transient: bool = False):
        super().__init__(msg)
        self.transient = transient


def weekly_baseline(history: list[dict], end: dt.date, weeks: int = 26) -> float | None:
    """過去の週ごとの提出件数の中央値（直近26週、8週以上そろったときだけ）。急減を検知する基準にする。"""
    counts: dict[str, int] = {}
    start = end - dt.timedelta(days=7 * weeks)
    seen = set()
    for i in history:
        if i.get("doc_id") in seen:  # 日次・週報・過去取り込みで同じ報告が重複して保存されている
            continue
        seen.add(i.get("doc_id"))
        d = (i.get("submitted") or "")[:10]
        try:
            day = dt.date.fromisoformat(d)
        except ValueError:
            continue
        if start < day <= end - dt.timedelta(days=7):
            wk = (day + dt.timedelta(days=(4 - day.weekday()) % 7)).isoformat()  # その週の金曜で集計
            counts[wk] = counts.get(wk, 0) + 1
    vals = sorted(counts.values())
    if len(vals) < 8:
        return None
    return float(vals[len(vals) // 2])


def edinet_open_days(end: dt.date, days: int = 7) -> int:
    """期間内にEDINETが書類を受け付ける日数。土日と年末年始（12/29〜1/3）を除く。
    祝日は数えない: 祝日が3日ある週でも普段の5割弱の提出があり（2026-05-09の週は127件）、基準の3割を下回らないため。"""
    ds = [end - dt.timedelta(days=d) for d in range(days)]
    return sum(1 for d in ds if d.weekday() < 5 and not (d.month == 12 and d.day >= 29) and not (d.month == 1 and d.day <= 3))


def quality_check(n_listed: int, items: list[dict], min_parse_rate: float = 0.7, max_held: float = 0.25,
                  baseline: float | None = None, open_days: int = 5) -> None:
    """どれか1つでも満たさなければ送信しない（実行が失敗扱いになり、GitHubがオーナーにメールで知らせる）。"""
    baseline = baseline * min(open_days, 5) / 5 if baseline else baseline  # 年末年始は受付日が少ないので、その分だけ基準を下げる
    if baseline and n_listed < 0.3 * baseline:
        raise QualityError(f"提出件数が普段より極端に少ない: {n_listed}件（過去26週の中央値 {baseline:.0f}件）", transient=True)
    if n_listed == 0:
        raise QualityError("対象期間の提出が0件（API障害の可能性）", transient=True)
    ok = [i for i in items if not i.get("check") or timeline.void(i)]  # 取り下げは抽出の失敗ではない
    if len(ok) / n_listed < min_parse_rate:
        # 取得失敗（items に入らなかった分）が多いなら一時的な障害、そうでなければ抽出の不具合
        raise QualityError(f"検証を通った報告が少ない: {len(ok)}/{n_listed}", transient=len(items) < 0.9 * n_listed)
    if any(i.get("check") == "ratio out of range" for i in items):
        raise QualityError("0〜100%の範囲外の保有割合がある（抽出の不具合）")
    held = sum(1 for i in items if i.get("check") and not timeline.void(i))
    if items and held / len(items) > max_held:
        raise QualityError(f"保留にした報告が多すぎる: {held}/{len(items)}")


def collect(end: dt.date, days: int, key: str, history: list[dict] | None = None) -> tuple[int, list[dict]]:
    n, items, debug, anomalies = 0, [], [], []
    for d in range(days):
        if end - dt.timedelta(days=d) > today_jst():  # 試し組みでは、まだ来ていない日付を含む号を指定する
            continue
        day = (end - dt.timedelta(days=d)).isoformat()
        for meta in list_filings(day, key):
            n += 1
            try:
                rows = fetch_csv_rows(meta["docID"], key)
                if len(debug) < 3:  # 抽出ロジック検証用: 要素IDと項目名の一覧（値は短く切る）
                    debug.append({"docID": meta["docID"], "docDescription": meta.get("docDescription"),
                                  "rows": [[r.get("要素ID"), r.get("項目名"), (r.get("値") or "")[:40]] for r in rows]})
                it = summarize(meta, extract(rows))
                note_withdrawal(it, key)
                it["check"] = check_item(it)
                items.append(it)
                if it["check"] and len(anomalies) < 40:  # 原因調査用（値は短く切る）
                    anomalies.append({"docID": meta["docID"], "check": it["check"],
                                      "rows": [[r.get("要素ID"), r.get("項目名"), r.get("コンテキストID"), (r.get("値") or "")[:40]]
                                               for r in rows if re.search(r"Ratio|割合|Name|氏名|名称", (r.get("要素ID") or "") + (r.get("項目名") or ""))]})
            except Exception as e:  # 1件の失敗で全体を止めない
                print(f"skip {meta.get('docID')}: {e}", file=sys.stderr)
    fill_previous(items, history or [])  # 同じ週の元の報告も見るため、集め終えてからまとめて補う
    for it in items:
        it["check"] = check_item(it)
    if debug:
        os.makedirs("data/debug", exist_ok=True)
        json.dump(debug, open(f"data/debug/{end.isoformat()}.json", "w"), ensure_ascii=False, indent=1)
    if anomalies:
        os.makedirs("data/debug", exist_ok=True)
        json.dump(anomalies, open(f"data/debug/{end.isoformat()}-held.json", "w"), ensure_ascii=False, indent=1)
    return n, items


def write_summary(items: list[dict], n: int) -> None:
    """GitHub Actionsの実行結果画面に、保留・注意の件数と内容を表示する（オーナーが開いたときに一目で分かるように）。"""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    held = [i for i in items if i.get("check")]
    noted = [i for i in items if i.get("note")]
    ja = sorted({f"{i['code']} {i['issuer']}" for i in items if i.get("code") and not names_mod.is_english(i["issuer"])})
    lines = [f"## Japan Ownership Ledger: {len(items)}/{n} filings", "",
             f"- held back: {len(held)}", f"- notes (check filing): {len(noted)}", f"- issuers without English name: {len(ja)}", ""]
    lines += [f"- HELD {i['doc_id']} {i.get('code')} {i['issuer']} / {i['filer']}: {i['check']}" for i in held[:30]]
    lines += [f"- NOTE {i['doc_id']} {i.get('code')} {i['issuer']} / {i['filer']}: {i['note']}" for i in noted[:30]]
    lines += [f"- NO-EN {x}" for x in ja[:50]]
    with open(path, "a") as f:
        f.write("\n".join(lines) + "\n")


def developing_for_email(history: list[dict], items: list[dict], limit: int = 4) -> list[dict] | None:
    """サイトの「Developing」と同じ規則・同じ名前の付け方で、週報用に上位を選ぶ。失敗しても週報は止めない。"""
    try:
        import explain, sitegen
        pool: dict = {}
        for i in history + items:  # 後から来た（新しい）データを優先
            if i.get("code") and not check_item(i):
                pool[i["doc_id"]] = i
        loc = [sitegen._localise(i, NAMES) for i in pool.values()]
        consistency_notes(loc)
        newest = max((i["submitted"][:10] for i in loc), default="")
        return explain.developing(loc, newest, limit=limit)
    except Exception as e:  # noqa: BLE001
        print(f"developing skipped: {e}", file=sys.stderr)
        return None


def site_names(items: list[dict]) -> list[dict]:
    """会社名・提出者名をサイトと同じ整え方にする（メールとリンク先のページで名前が食い違わないように）。失敗しても週報は止めない。"""
    try:
        import sitegen
        return [sitegen._localise(i, NAMES) if i.get("code") else i for i in items]
    except Exception as e:  # noqa: BLE001
        print(f"site names skipped: {e}", file=sys.stderr)
        return items


def edition_warnings(md: str) -> list[str]:
    """組み上がった号に、読者に見せたくないものが残っていないかを調べる（送信は止めず、ログに出す）。"""
    text = re.sub(r"\]\([^)]*\)", "]", md)
    out = [f"EDINET code shown as a name: {x}" for x in sorted(set(re.findall(r"\bE\d{5}\b", text)))]
    out += [f"no English name: {x}" for x in sorted(set(re.findall(r"[^\s|*\[\]:,]*[\u3040-\u30ff\u4e00-\u9fff][^|*\[\]:,]*", text)))]
    size = len(md.encode())
    if size > 60_000:
        out.append(f"long email: {size:,} bytes of Markdown (Gmail clips messages over about 102 KB of HTML)")
    return out


def main() -> int:
    global NAMES
    NAMES = names_mod.Names(extra_caches=(names_mod.CACHE_BF,))
    key = os.environ["EDINET_API_KEY"]
    mode = os.environ.get("MODE") or "weekly"  # weekly=無料版 / daily=有料速報
    # 週報は日本時間の実行日（土曜）まで7日分、日次は日本時間の前日分。再実行では END_DATE で同じ号を指定する
    end = dt.date.fromisoformat(os.environ.get("END_DATE") or (today_jst() - dt.timedelta(days=1 if mode == "daily" else 0)).isoformat())
    if os.path.exists(marker_path(end, mode)) and os.environ.get("FORCE") != "1":
        m = json.load(open(marker_path(end, mode)))
        if m.get("status") in ("sent", "draft"):
            print(f"{mode} {end} already done ({m['status']}); nothing to do"); return 0
    history = []
    for f in sorted(glob.glob("data/filings/*.json")):
        try:
            history += json.load(open(f))
        except Exception:  # noqa: BLE001
            pass
    NAMES.learn(history)
    n, items = collect(end, 1 if mode == "daily" else 7, key, history)
    am = [i for i in items if i.get("is_amendment")]
    print(f"corrections: {len(am)}, text checked: {sum('withdraws' in i for i in am)}, withdraw an earlier report: {sum(bool(i.get('withdraws')) for i in am)}")
    NAMES.learn(items)
    # 英語名の無い発行者は有価証券報告書の表紙「英訳名」を探す（時間制限つき、失敗しても続行）
    # 過去データ（backfill）の会社も含めて探す。今回分を先に並べて優先する
    codes = [i["code"] for i in items if i.get("code")] + [i["code"] for i in history if i.get("code")]
    if names_mod.resolve(NAMES, list(dict.fromkeys(codes)), key, end):
        for i in items:
            i["issuer"] = issuer_name(i["code"], i.get("issuer_ja", ""))
    consistency_notes(items, history)
    write_summary(items, n)
    days = 1 if mode == "daily" else 7
    try:  # 公開買付（書類一覧は取得済み。失敗しても週報は続ける）
        got = []
        for d in range(days):
            if end - dt.timedelta(days=d) <= today_jst():
                got += tob.collect(list_tob((end - dt.timedelta(days=d)).isoformat(), key), NAMES)
        print(f"tender offer filings: {len(got)} (new {tob.save(got)})")
    except Exception as e:  # noqa: BLE001
        print(f"tender offers skipped: {e}", file=sys.stderr)
    lo = (end - dt.timedelta(days=days - 1)).isoformat()
    tob_week = [t for t in tob.refresh(tob.load(), NAMES) if lo <= t["submitted"][:10] <= end.isoformat()]
    os.makedirs("data/filings", exist_ok=True)
    preview = os.environ.get("PREVIEW")
    if preview:
        print(f"preview only: nothing is sent or recorded; writing {preview}")
    elif items or n == 0:  # 一時的な障害で全件取得に失敗したときは、前回の保存データを空で上書きしない
        json.dump(timeline.plain(items), open(f"data/filings/{end.isoformat()}-{mode}.json", "w"), ensure_ascii=False, indent=1)
    if mode == "daily" and os.environ.get("PAID_ENABLED", "0") != "1":
        print("paid tier not enabled; data saved only"); return 0
    if mode == "daily" and n == 0:
        print("no filings (holiday?)"); return 0
    if mode == "weekly" and os.environ.get("BUTTONDOWN_API_KEY") and not preview:
        record_metrics(os.environ["BUTTONDOWN_API_KEY"], today_jst().isoformat())
        record_sources(os.environ["BUTTONDOWN_API_KEY"], today_jst().isoformat())
    try:
        quality_check(n, items, baseline=weekly_baseline(history, end) if mode == "weekly" else None, open_days=edinet_open_days(end))
    except QualityError as e:
        if not e.transient and not preview:  # 抽出の不具合など、再実行しても直らないもの → 停止を記録（見張り役が通知し、再実行しない）
            write_marker(end, mode, "stopped", str(e))
        raise
    label = f"week ending {end.isoformat()}" if mode == "weekly" else f"daily alert {end.isoformat()}"
    web = f"{SITE}/week/{end.isoformat()}.html" if mode == "weekly" else SITE
    dev = developing_for_email(history, items) if mode == "weekly" else None
    md = render(site_names(items), label, web_url=web, tob_items=tob_week, developing=dev)
    for w in edition_warnings(md):
        print(f"edition check: {w}")
    if preview:
        open(preview, "w", encoding="utf-8").write(md)
        print(f"{len(items)}/{n} filings"); return 0
    tok = os.environ.get("BUTTONDOWN_API_KEY")
    subject = f"Japan Ownership Ledger | {label}"
    if tok:
        status = os.environ.get("SEND_STATUS", "draft")
        if status != "draft" and already_sent(subject, tok):
            print("already sent (found in Buttondown); not sending again")
        else:
            post_buttondown(subject, md, tok, status, "premium" if mode == "daily" else None)
        write_marker(end, mode, "sent" if status != "draft" else "draft")
    print(f"{len(items)}/{n} filings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
