"""英語社名の解決（すべてEDINET＝公共データ利用規約PDL1.0の範囲内のデータだけを使う）。

優先順位:
  1. data/names_override.csv（人が確認した英語名。誤りの手動修正用）
  2. EDINETコードリストの「提出者名（英字）」
  3. その会社の有価証券報告書・半期報告書の表紙「英訳名」（data/names_en.json にキャッシュ）
  4. 日本語の社名から「株式会社」等を除くと英字だけになる場合はその英字（例: 株式会社GA technologies → GA technologies）
  5. 見つからなければ日本語の社名のまま

JPXの上場銘柄一覧は利用規約で商用の二次利用が禁止されているため使わない（2026-12-20確認）。
"""
from __future__ import annotations
import csv, html, io, json, os, re, sys, time, unicodedata, zipfile, datetime as dt
import urllib.parse, urllib.request

API = "https://api.edinet-fsa.go.jp/api/v2"
REPORT_TYPES = {"120", "130", "160", "170"}  # 有価証券報告書・訂正・半期報告書・訂正（表紙に英訳名がある）
CACHE = "data/names_en.json"
CACHE_BF = "data/names_en_bf.json"   # 過去データ取り込み（backfill）側が書くキャッシュ。同時実行でgitが衝突しないようファイルを分ける
INDEX_BF = "data/report_index_bf.json"
INDEX = "data/report_index.json"
OVERRIDE = "data/names_override.csv"

SUFFIXES = r"(株式会社|（株）|\(株\)|有限会社|合同会社|合資会社|合名会社|投資法人)"
IPO_TYPES = {"030", "040"}   # 有価証券届出書・訂正（上場直後で有報がまだ無い会社の英訳名はここにしか無い）
IPO_DAYS = 90


def nfkc(t: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", html.unescape(t or ""))).strip()  # 有報の英訳名は「&amp;」のまま入っていることがある


def ja_key(t: str) -> str:
    """社名の照合用キー（全角半角・空白・会社の種類の違いを無視）。"""
    return re.sub(r"\s|・", "", re.sub(SUFFIXES + r"|投資証券$|投資口$", "", nfkc(t)))


def latin_name(ja: str) -> str | None:
    """「株式会社GA technologies」のように、会社の種類を除くと英字だけになる社名はその英字を使う。"""
    rest = nfkc(re.sub(SUFFIXES, " ", nfkc(ja))).strip()
    if rest and rest.isascii() and re.search(r"[A-Za-z]{2,}", rest):
        return rest
    return None


_GENERIC = {"co", "ltd", "inc", "corporation", "corp", "company", "limited", "llc", "kk", "k", "the", "holdings", "group", "of", "and", "japan", "gk",
            "lp", "l", "p", "g", "godo", "kaisha", "kabushiki", "management", "capital", "partners", "investment", "investments", "asset"}


def same_name(a: str, b: str) -> bool:
    """2つの英語社名が同じ会社の表記ゆれとみなせるか（共通の単語があるか、書き出しが同じか）。"""
    ta, tb = ({t for t in re.findall(r"[a-z0-9]+", nfkc(s).lower()) if t not in _GENERIC} for s in (a, b))
    ka, kb = (re.sub(r"[^a-z0-9]", "", nfkc(s).lower()) for s in (a, b))
    return not ta or not tb or bool(ta & tb) or ka[:5] == kb[:5]


def is_english(name: str | None) -> bool:
    return bool(name) and name.isascii() and bool(re.search(r"[A-Za-z]", name))


def _looks_mistyped(a: str, b: str) -> bool:
    """証券コード a は b の打ち間違いに見えるか（文字の順番違い、または1文字だけ違う）。同じ名前の別会社を混ぜないための条件。"""
    return len(a) == len(b) and (sorted(a) == sorted(b) or sum(x != y for x, y in zip(a, b)) == 1)


class Names:
    def __init__(self, codelist: str = "codelist/EdinetcodeDlInfo.csv", cache: str = CACHE, override: str = OVERRIDE,
                 extra_caches: tuple = ()):
        self.en_by_code, self.en_by_edinet, self.ja_by_code, self.code_by_ja, self.edinet_by_code = {}, {}, {}, {}, {}
        self.ja_by_edinet: dict = {}
        self._by_ja: dict = {}      # 照合キー → EDINETコードの集合（上場廃止の会社や投資法人は、コードリストに証券コードが無い）
        self.ja_hint: dict = {}     # 証券コード → 日本語社名（大量保有報告書に書かれた発行者名。learn() で入れる）
        self.code_hint: dict = {}   # 照合キー → 証券コード（同上）
        self.typo: dict = {}        # (照合キー, 打ち間違いの証券コード) → 正しい証券コード（learn() で入れる）
        self.ed_hint: dict = {}     # 証券コード → EDINETコード（書類一覧の issuerEdinetCode）
        self.cache_path = cache
        self.cache: dict = json.load(open(cache)) if os.path.exists(cache) else {}
        self.extra: dict = {}  # 読むだけのキャッシュ（もう一方の書き手のもの）
        for p in extra_caches:
            if os.path.exists(p) and os.path.abspath(p) != os.path.abspath(cache):
                for k, v in json.load(open(p)).items():
                    if v.get("en"):
                        self.extra.setdefault(k, v)
        self.override: dict = {}
        if os.path.exists(override):
            for r in csv.DictReader(open(override, encoding="utf-8")):
                if (r.get("code") or "").strip() and (r.get("english") or "").strip():
                    self.override[r["code"].strip()] = r["english"].strip()
        if os.path.exists(codelist):
            with open(codelist, encoding="cp932", errors="replace") as f:
                next(f)  # 1行目はダウンロード日等
                for r in csv.DictReader(f):
                    edinet = (r.get("ＥＤＩＮＥＴコード") or "").strip()
                    en = nfkc(r.get("提出者名（英字）") or "")
                    ja = nfkc(r.get("提出者名") or "")
                    code = (r.get("証券コード") or "").strip()[:4]
                    if en and edinet:
                        self.en_by_edinet[edinet] = en
                    if ja and edinet:
                        self.ja_by_edinet[edinet] = ja
                        self._by_ja.setdefault(ja_key(ja), set()).add(edinet)
                    if code:
                        self.edinet_by_code[code] = edinet
                        self.ja_by_code[code] = ja
                        if en:
                            self.en_by_code[code] = en
                        if ja:
                            self.code_by_ja.setdefault(ja_key(ja), code)

    def learn(self, items) -> None:
        """大量保有報告書の「発行者名と証券コード」の組を覚える。同じ名前に複数のコードがあるものは使わない。"""
        by: dict = {}
        items = list(items)
        n: dict = {}
        for i in items:
            ja, code = nfkc(i.get("issuer_ja") or i.get("issuer") or ""), i.get("code")
            if ja and code:
                n.setdefault(ja_key(ja), {}).setdefault(self.fix_code(code, ja), []).append(1)
        for k, codes in n.items():  # コードリストに無い会社（上場廃止など）の打ち間違い: A176→176A、3037→3073
            top = max(codes, key=lambda c: (len(codes[c]), c))
            self.typo.update({(k, c): top for c in codes if c != top and len(codes[top]) >= 2 * len(codes[c]) and _looks_mistyped(c, top)})
        for i in items:
            ja, code = nfkc(i.get("issuer_ja") or ""), i.get("code")
            if ja and code:
                code = self.fix_code(code, ja)
                self.ja_hint[code] = ja
                if i.get("issuer_edinet"):
                    self.ed_hint[code] = i["issuer_edinet"]
                by.setdefault(ja_key(ja), set()).add(code)
        self.code_hint.update({k: next(iter(v)) for k, v in by.items() if len(v) == 1})

    def edinet_of(self, code: str, ja: str = "") -> str | None:
        """証券コードからEDINETコード。コードリストに証券コードが無い会社は、日本語社名が1社だけに一致するときに限り名前で引く。"""
        if self.edinet_by_code.get(code) or self.ed_hint.get(code):
            return self.edinet_by_code.get(code) or self.ed_hint[code]
        eds = self._by_ja.get(ja_key(ja or self.ja_hint.get(code, "")), set())
        return next(iter(eds)) if len(eds) == 1 else None

    def issuer_en(self, code: str, ja: str = "") -> tuple[str | None, str]:
        """(英語名 or None, 出典) を返す。"""
        if code in self.override:
            return self.override[code], "override"
        if code in self.en_by_code:
            return self.en_by_code[code], "edinet-codelist"
        c = self.cache.get(code) or {}
        if not c.get("en"):
            c = self.extra.get(code) or {}
        if c.get("en"):
            return nfkc(c["en"]), "annual-report"
        if code not in self.en_by_code and self.en_by_edinet.get(self.edinet_of(code, ja) or ""):
            return self.en_by_edinet[self.edinet_of(code, ja)], "edinet-codelist-by-name"
        ln = latin_name(ja or self.ja_by_code.get(code, "") or self.ja_hint.get(code, ""))
        if ln:
            return ln, "latin-in-japanese-name"
        return None, ""

    def fix_code(self, code: str, issuer_ja: str) -> str:
        """証券コードが日本語の発行者名と食い違う場合、名前からコードを引き直す（提出者の打ち間違い 3133→3313 など。
        2026-12-19以前のデータの修復も兼ねる）。"""
        if not issuer_ja:
            return code
        if (ja_key(issuer_ja), code) in self.typo:
            return self.typo[(ja_key(issuer_ja), code)]
        if code in self.ja_by_code and ja_key(self.ja_by_code[code]) == ja_key(issuer_ja):
            return code
        return self.code_by_ja.get(ja_key(issuer_ja), code)

    def missing(self, codes) -> list[str]:
        today = dt.date.today()
        out = []
        for c in dict.fromkeys(codes):  # 渡された順（今週分が先）を保つ
            if self.issuer_en(c)[0]:
                continue
            tried = (self.cache.get(c) or {}).get("tried")
            if tried and (today - dt.date.fromisoformat(tried)).days < 30:
                continue  # 見つからなかった会社は30日は再試行しない
            out.append(c)
        return out

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.cache_path) or ".", exist_ok=True)
        json.dump(self.cache, open(self.cache_path, "w"), ensure_ascii=False, indent=1, sort_keys=True)


# --- 有価証券報告書の表紙から英訳名を取る ---
EN_ID = re.compile(r"(^|:)(CompanyNameInEnglishCoverPage|\w*NameInEnglish\w*CoverPage|IssuerNameInEnglish\w*)$")
EN_LABEL = re.compile(r"英訳名")


def english_from_rows(rows: list[dict]) -> str | None:
    """表紙の英訳名 → DEIの英語名の順に探す（ファンド名は除外）。"""
    for pat_id, pat_label in ((EN_ID, EN_LABEL), (re.compile(r"(^|:)FilerNameInEnglishDEI$"), None)):
        for r in rows:
            eid, label = (r.get("要素ID") or "").strip(), (r.get("項目名") or "").strip()
            if "Fund" in eid:
                continue
            if (pat_id.search(eid) if eid else (pat_label and pat_label.search(label))):
                v = nfkc(r.get("値") or "")
                if is_english(v):
                    return v
    return None


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "stakewatch/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def _rows(blob: bytes) -> list[dict]:
    rows: list[dict] = []
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in z.namelist():
            if not name.lower().endswith(".csv"):
                continue
            raw = z.read(name)
            text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")
            rows.extend(csv.DictReader(io.StringIO(text), delimiter="\t"))
    return rows


def update_index(key: str, end: dt.date, index_path: str = INDEX, back_days: int = 90, max_back: int = 400,
                 deadline: float | None = None) -> dict:
    """提出書類一覧（日付ごと）から、会社ごとの最新の有報・半期報告書のdocIDを索引にする。
    前回より新しい日は毎回、古い日は1回あたり back_days 日ずつ（最大 max_back 日前まで）さかのぼる。"""
    idx = json.load(open(index_path)) if os.path.exists(index_path) else {"newest": None, "oldest": None, "docs": {}}
    end = min(end, dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date() - dt.timedelta(days=1))  # 当日と先の日付は、まだ書類が出そろっていないので「確認済み」にしない
    days = []
    newest = dt.date.fromisoformat(idx["newest"]) if idx["newest"] else None
    oldest = dt.date.fromisoformat(idx["oldest"]) if idx["oldest"] else end + dt.timedelta(days=1)
    if newest:
        d = newest + dt.timedelta(days=1)
        while d <= end:
            days.append(d); d += dt.timedelta(days=1)
    if "ipo" not in idx:  # 上場時の届出書を索引に入れ始める最初の1回だけ、直近の日付を読み直す
        idx["ipo"] = {}
        d = newest or end
        while d > end - dt.timedelta(days=IPO_DAYS):
            days.append(d); d -= dt.timedelta(days=1)
    floor, d, n = end - dt.timedelta(days=max_back), min(oldest, *days, end + dt.timedelta(days=1)) - dt.timedelta(days=1), 0
    while d >= floor and n < back_days:
        days.append(d); d -= dt.timedelta(days=1); n += 1
    for day in days:
        if deadline and time.time() > deadline:
            break
        try:
            q = urllib.parse.urlencode({"date": day.isoformat(), "type": 2, "Subscription-Key": key})
            res = json.loads(_get(f"{API}/documents.json?{q}")).get("results", [])
        except Exception as e:  # noqa: BLE001
            print(f"index skip {day}: {e}", file=sys.stderr)
            continue
        for m in res:
            if (m.get("docTypeCode") in IPO_TYPES and m.get("ordinanceCode") == "010" and m.get("csvFlag") == "1"
                    and m.get("withdrawalStatus") == "0" and m.get("edinetCode")):
                cur = idx["ipo"].get(m["edinetCode"])
                if not cur or cur[1] < day.isoformat():
                    idx["ipo"][m["edinetCode"]] = [m["docID"], day.isoformat()]
            if m.get("docTypeCode") in REPORT_TYPES and m.get("csvFlag") == "1" and m.get("withdrawalStatus") == "0" and m.get("edinetCode"):
                cur = idx["docs"].get(m["edinetCode"])
                if not cur or cur[1] < day.isoformat():
                    idx["docs"][m["edinetCode"]] = [m["docID"], day.isoformat()]
        if not idx["newest"] or day.isoformat() > idx["newest"]:
            idx["newest"] = day.isoformat()
        if not idx["oldest"] or day.isoformat() < idx["oldest"]:
            idx["oldest"] = day.isoformat()
        time.sleep(0.2)
    json.dump(idx, open(index_path, "w"), sort_keys=True)
    return idx


def resolve(names: Names, codes, key: str, end: dt.date, budget_sec: int = 480, index_path: str = INDEX) -> int:
    """英語名の無い会社について、有報の表紙の英訳名を探してキャッシュする。失敗しても例外を出さない（配信を止めない）。"""
    try:
        miss = names.missing(codes)
        if not miss:
            return 0
        deadline = time.time() + budget_sec
        idx = update_index(key, end, index_path=index_path, deadline=deadline)
        found = 0
        for code in miss:
            if time.time() > deadline:
                break
            ed = names.edinet_of(code) or ""
            doc = idx["docs"].get(ed) or idx.get("ipo", {}).get(ed)
            if not doc:
                if idx.get("oldest") and idx["oldest"] <= (end - dt.timedelta(days=390)).isoformat():
                    names.cache[code] = {"tried": dt.date.today().isoformat()}  # 1年以上さかのぼっても無い
                continue
            try:
                q = urllib.parse.urlencode({"type": 5, "Subscription-Key": key})
                en = english_from_rows(_rows(_get(f"{API}/documents/{doc[0]}?{q}")))
                if en and re.search(r"asset management", en, re.I) and "投資法人" in names.ja_hint.get(code, ""):
                    en = None  # 投資法人の表紙に、資産運用会社の英訳名だけが書かれていることがある
            except Exception as e:  # noqa: BLE001
                print(f"name skip {code}: {e}", file=sys.stderr)
                continue
            names.cache[code] = {"en": en, "doc": doc[0], "date": doc[1]} if en else {"tried": dt.date.today().isoformat(), "doc": doc[0]}
            found += bool(en)
            time.sleep(0.2)
        names.save()
        return found
    except Exception as e:  # noqa: BLE001
        print(f"name resolution skipped: {e}", file=sys.stderr)
        return 0
