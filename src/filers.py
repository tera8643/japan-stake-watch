"""提出者（投資家）の名寄せ。サイト生成時に、記録済みの全報告へまとめて当てる。

英語名は提出者が報告のたびに自分で書くので、同じ提出者でも表記が揺れる（"Trust Up Co., Ltd." と "Trust Up Corp."）。
名前だけで集計すると、会社ページに同じ株主が2人として並び（2026-12-28 時点で217社）、投資家ページも分かれてしまう。
逆に、英語にすると同じ綴りになる別人（鈴木 健 と 鈴木 賢）は1つのページに混ざる。

規則:
  1. 同じEDINETコード＝同じ提出者。今の日本語名での報告に最も多く使われた英語名に揃える。
     社名を変えた提出者は今の名前にし、当時の名前を i["filer_then"] に残す（表に添える）。
  2. EDINETコードが違うのに英語名が同じとき、同じ提出者とみなせなければ日本語名を添えて区別する。
"""
from __future__ import annotations
import re
from collections import Counter, defaultdict

import names as names_mod

EMPTY = "Filer name not provided"
SLUGS: dict = {}  # 日本語名を添えて区別した名前 → ページ名（元の名前のページ名＋EDINETコード）
_ASSOC = re.compile(r"association|ownership|kai$", re.I)  # 持株会・取引先会。代表者が替わるとEDINETコードと日本語名が変わる


def _norm(s: str | None) -> str:
    return re.sub(r"[^0-9a-z]", "", names_mod.nfkc(s or "").lower())


def _ja(i: dict) -> str:
    """日本語名の照合キー（会社の種類・空白・記号・大文字小文字の違いを無視）。"""
    return re.sub(r"[\W_]", "", names_mod.ja_key(i.get("filer_ja") or "")).lower()


def tidy(name: str, person: bool = False) -> str:
    """名前の見た目だけを整える: 名前全体を包む括弧を外し、すべて小文字の名前は語頭を大文字にする。
    1語だけの小文字の社名（fundnote など）は、そういう表記の会社があるので変えない。"""
    m = re.fullmatch(r"\((.+)\)", name)
    if m and "(" not in m.group(1):
        name = m.group(1).strip()
    w = name.split()
    if name.isascii() and name == name.lower() and re.search(r"[a-z]", name) and (person or len(w) > 1):
        name = " ".join(x[:1].upper() + x[1:] for x in w)
    return name


def _canonical(its: list[dict]) -> str:
    """its は同じEDINETコードの報告（古い順）。今の日本語名での英語名のうち最も多いもの（同数なら新しいもの）。"""
    now = _ja(its[-1])
    cur = [i["filer"] for i in its if _ja(i) == now and i["filer"] != EMPTY] or [its[-1]["filer"]]
    cur = [n for n in cur if n.isascii()] or cur
    groups: dict = defaultdict(list)
    for n in cur:  # 句読点や大文字小文字だけの違いは同じ名前として数える
        groups[_norm(n) or n].append(n)
    order = {k: n for n, k in enumerate(_norm(n) or n for n in cur)}
    best = max(groups, key=lambda k: (len(groups[k]), order[k]))
    cnt = Counter(groups[best])
    return max(cnt, key=lambda n: (cnt[n], cur[::-1].index(n) * -1))


def _same_entity(a: list[dict], b: list[dict]) -> bool:
    """EDINETコードが違い、英語名が同じ2つの提出者を、同じ提出者とみなせるか。"""
    if not ({i["code"] for i in a} & {i["code"] for i in b}):
        return False  # 報告した会社が重ならなければ、同姓同名の別人かもしれない
    ja, jb = _ja(a[-1]), _ja(b[-1])
    return ja == jb or (len(ja) >= 5 and ja[:5] == jb[:5] and not (ja.startswith(jb) or jb.startswith(ja))) or bool(_ASSOC.search(a[-1]["filer"]))


def unify(items: list[dict], slug) -> dict:
    """items の filer を書き換える。戻り値は {無くなった投資家ページのslug: 移動先のslug}。slug は名前→ページ名の関数。"""
    SLUGS.clear()
    before = defaultdict(set)
    by_id: dict = defaultdict(list)
    for i in sorted(items, key=lambda i: i["submitted"]):
        k = i.get("filer_edinet") or i["filer"]
        by_id[k].append(i)
        before[slug(i["filer"])].add(k)
    for its in by_id.values():
        name, now = _canonical(its), _ja(its[-1])
        for i in its:
            if i["filer"] != name and _ja(i) != now and _norm(i["filer"]) != _norm(name) and i["filer"] != EMPTY:
                i["filer_then"] = i["filer"]
            i["filer"] = name
    # 英語名が同じ別の提出者
    shared: dict = defaultdict(list)
    for k, its in by_id.items():
        if slug(its[-1]["filer"]) and its[-1]["filer"] != EMPTY:
            shared[slug(its[-1]["filer"])].append(k)
    for ks in shared.values():
        if len(ks) < 2:
            continue
        ks.sort(key=lambda k: (-len(by_id[k]), k))
        groups: list[list[str]] = []
        for k in ks:
            g = next((g for g in groups if any(_same_entity(by_id[x], by_id[k]) for x in g)), None)
            g.append(k) if g else groups.append([k])
        size = [sum(len(by_id[k]) for k in g) for g in groups]
        for n, g in enumerate(groups):
            name = by_id[g[0]][-1]["filer"]
            if len(groups) > 1 and not (n == 0 and size[0] >= 5 and size[0] >= 3 * size[1]):  # 報告の多い方が明らかなら、そちらは元の名前のまま
                ja = names_mod.nfkc(by_id[g[0]][-1].get("filer_ja") or "")
                twin = any(_ja(by_id[o[0]][-1]) == _ja(by_id[g[0]][-1]) for o in groups if o is not g)
                extra = ", ".join(x for x in ((ja if _norm(ja) != _norm(name) else ""), (g[0] if twin or _norm(ja) == _norm(name) else "")) if x)
                if extra:
                    SLUGS[f"{name} ({extra})"] = f"{slug(name)}-{g[0].lower()}"
                    name = f"{name} ({extra})"
            for k in g:
                for i in by_id[k]:
                    i["filer"] = name
    after = {}
    for k, its in by_id.items():
        after[k] = slug(its[-1]["filer"])
    live = set(after.values())
    moved = {}
    for s, ks in before.items():
        if s and s not in live:
            to = Counter(after[k] for k in ks if after[k])
            if to:
                moved[s] = max(to, key=lambda t: (to[t], t))
    return moved
