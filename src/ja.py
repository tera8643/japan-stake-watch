"""日本語版（トップ・はじめての方へ・進行中の動き・読者の質問）。
英語版と同じデータ・同じ規則で、文章だけを日本語で組み立てる（機械翻訳やAIは使わない）。
会社・投資家の個別ページは英語版へリンクする。"""
from __future__ import annotations
import html

import explain
import layout
import questions as qa_mod
import timeline

PURPOSE_JA = {
    "Pure investment": "純投資",
    "Pure investment for clients (asset manager)": "顧客資産の運用（運用会社）",
    "Discretionary investment for clients": "顧客資産の運用（運用会社）",
    "Long-term stable shareholding": "長期安定保有",
    "Securities business (trading inventory / stock lending)": "証券業務（商品在庫・貸株）",
    "May make proposals to management": "経営陣への提案の可能性",
    "Purpose includes making important proposals to management (activist intent)": "経営陣への提案の可能性",
    "Strategic / business-relationship holding": "政策保有・取引関係",
    "Other (see original filing)": "その他（原本を参照）",
    "Management participation": "経営参加",
    "Engagement / dialogue with management": "経営陣との対話",
    "Capital / business alliance": "資本・業務提携",
    "Not stated": "記載なし",
    "Tender offer / taking private / making it a subsidiary": "公開買付・非公開化・子会社化",
    "Tender offer / making it a subsidiary": "公開買付・子会社化",
    "Held by company officer / founder / shareholding association": "役員・創業者・持株会",
    "Held by company officer / founder": "役員・創業者",
    "Family / asset-management holding": "一族・資産管理会社",
    "Parent / group company holding": "親会社・グループ会社",
    "Held as collateral": "担保として保有",
    "Held as trustee (trust assets)": "信託財産",
    "Foundation endowment": "財団の基本財産",
    "Acquired via warrants / third-party allotment": "新株予約権・第三者割当",
    "Retirement benefit (pension) trust": "退職給付信託",
    "Sold (no longer held)": "売却済み",
}

# (節目, 呼び名, 短い名前, 越えたとき, 下回ったとき, 次の節目として)
LADDER_JA = {
    5.0: ("5%", "開示ライン", "ここから先は、1%以上動くたびに届け出が必要になる。",
          "5%を下回ると届け出の義務がなくなり、この先の売却は記録に現れなくなる。", "届け出の義務"),
    10.0: ("10%", "主要株主", "金融商品取引法上の「主要株主」となり、会社自身もその異動を開示しなければならない。",
           "金融商品取引法上の主要株主ではなくなった。", "主要株主の地位"),
    100 / 3: ("3分の1", "拒否権", "3分の1を超える議決権があれば、合併や定款変更などの特別決議を単独で否決できる。",
              "合併などの特別決議を、単独では否決できなくなった。", "合併や定款変更を拒める力"),
    50.0: ("過半数", "支配", "過半数があれば、取締役の選任を含む普通決議を決められる。",
           "単独での過半数を失った。", "過半数、つまり取締役会を決める力"),
    200 / 3: ("3分の2", "特別決議", "3分の2あれば、合併などの特別決議を他の株主の賛成なしに可決できる。",
              "特別決議を単独では可決できなくなった。", "特別決議を単独で通す力"),
    90.0: ("90%", "スクイーズアウト", "90%に達すると、残りの株主に株式の売り渡しを請求できる（会社法の特別支配株主の売渡請求）。",
           "90%のスクイーズアウトの線を下回った。", "残りの株主から買い取る力"),
}


def co(i) -> str:
    return i.get("issuer_ja") or i["issuer"]


def filer(i) -> str:
    f = i.get("filer_ja") or ""
    return f if f and f not in ("-", "－") else i["filer"]


def purpose(i) -> str:
    return PURPOSE_JA.get(i["purpose"], i["purpose"])


def meaning(i) -> str | None:
    r = i.get("ratio")
    if r is None or i.get("is_amendment"):
        return None
    first = i.get("change") is None
    up, down = explain._crossed(0.0 if first else (i.get("ratio_prev") or 0.0), r)
    out = []
    if up and (up[0] > 5.0 or not first):
        out.append(f"{LADDER_JA[up[0]][0]}を超えた。{LADDER_JA[up[0]][2]}")
    elif first:
        out.append("初めての届け出。5%を超えたばかりで、今後は1%動くたびに届け出が必要になる。")
    elif down:
        out.append(f"{LADDER_JA[down[0]][0]}を下回った。{LADDER_JA[down[0]][3]}")
    elif i.get("change") is not None and abs(i["change"]) >= 5:
        out.append(f"1回の届け出で{abs(i['change']):.1f}ポイントの大きな動き。")
    if i.get("activist_flag") and r >= 50:
        out.append("提出者は経営陣に重要な提案を行う可能性があるとも記載している（親会社やTOBの買い手は通常こう記載する）。")
    elif i.get("activist_flag"):
        out.append("提出者は経営陣に重要な提案を行う可能性があると記載している。アクティビストの動きの多くはこの記載から始まる（親会社やTOBの買い手も記載する）。")
    return "".join(out) or None


def brief_line(site: str, i) -> str:
    c = f"<a href='{site}/company/{i['code']}.html'>{html.escape(co(i))}</a>（{i['code']}）"
    f = f"<b>{html.escape(filer(i))}</b>"
    dag = " <span class='dag'>†</span>" if i.get("activist_flag") else ""
    if i["change"] is None:
        return f"{f}が{c}の株式<b>{i['ratio']:.2f}%</b>を新たに保有。保有目的は「{html.escape(purpose(i))}」{dag}"
    if i["ratio"] == 0:
        return f"{f}が{c}の株式をすべて売却（それまで{i['ratio_prev']:.2f}%）{dag}"
    verb = "引き上げ" if i["change"] > 0 else "引き下げ"
    return f"{f}が{c}の保有を{i['ratio_prev']:.2f}%から<b>{i['ratio']:.2f}%</b>に{verb}{dag}"


def brief_ol(site: str, items, highlights, title: str, limit: int = 6, skip=()) -> str:
    picked: list = []
    highlights(items, site=site, limit=limit, picked=picked)
    picked = [i for i in picked if i["doc_id"] not in skip]  # 同じページの上で見せた報告は繰り返さない
    if not picked:
        return ""
    li = "".join(f"<li><span>{brief_line(site, i)}" + (f"<span class='why'>{html.escape(m)}</span>" if (m := meaning(i)) else "") + "</span></li>"
                 for i in picked)
    return f"<h2>{html.escape(title)}</h2><ol class='brief'>{li}</ol>"


def _chg(i) -> str:
    c = i["change"]
    if c is None:
        return "<span class='flat'>初回の届け出</span>" if i.get("is_amendment") else "<span class='badge b-new'>新規5%超</span>"
    s = "<span class='flat'>0.00pt</span>" if abs(c) < 0.005 else f"<span class='{'up' if c > 0 else 'down'}'>{'▲' if c > 0 else '▼'} {abs(c):.2f}pt</span>"
    if i["ratio"] == 0:
        s += " <span class='badge b-exit'>全売却</span>"
    elif i["ratio"] is not None and i["ratio"] < 5 and (i["ratio_prev"] or 0) >= 5:
        s += " <span class='badge b-exit'>5%未満へ</span>"
    return s


def rows(site: str, items) -> str:
    out = []
    for i in items:
        flag = " <span class='badge b-flag'>† 提案</span>" if i["activist_flag"] else ""
        amd = " <span class='badge b-amd'>訂正</span>" if i.get("is_amendment") else ""
        r = "—" if i["ratio"] is None else f"{i['ratio']:.2f}%"
        out.append(f"<tr data-d='{html.escape(i['submitted'][:10])}'><td class='date' data-label='提出日'><span>{html.escape(i['submitted'][:10])}"
                   + (f"<span class='ja'>{timeline.note_ja(i)}</span>" if timeline.note_ja(i) else "") + "</span></td>"
                   f"<td class='lead-cell' data-label='会社'><a href='{site}/company/{i['code']}.html'>{html.escape(co(i))}</a> <span class='muted'>{i['code']}</span></td>"
                   f"<td data-label='提出者'>{html.escape(filer(i))}{amd}</td><td class='num' data-label='保有割合'>{r}</td>"
                   f"<td class='num' data-label='増減'>{_chg(i)}</td><td data-label='保有目的'>{html.escape(purpose(i))}{flag}</td>"
                   f"<td class='src' data-label='原本'><a href='{html.escape(i['url'])}' rel='nofollow noopener'>EDINET ↗</a></td></tr>")
    howto = ("<details class='howto'><summary>この表の読み方</summary><p><b>保有割合</b>は提出者が届け出た持ち分（共同保有者の合計）。"
             "<b>増減</b>は前回の届け出からの変化（ポイント）で、<b>新規5%超</b>は初めての届け出。<b>保有目的</b>は届け出に書かれた目的を短く分類したもの。"
             "<span class='dag'>†</span> は経営陣に重要な提案を行う可能性があると記載した提出者。<b>EDINET ↗</b> で金融庁の原本が開きます。"
             "会社名のリンク先（会社ごとの全履歴）は英語のページです。</p>"
             f"<p>はじめての方は<a href='{site}/ja/start/'>3分でわかる読み方</a>からどうぞ。</p></details>")
    return (howto + "<div class='tbl'><table class='data'><thead><tr><th>提出日</th><th>会社</th><th>提出者</th><th class='num'>保有割合</th>"
            f"<th class='num'>増減</th><th>保有目的</th><th>原本</th></tr></thead><tbody>{''.join(out)}</tbody></table></div>")


def story_card(site: str, d) -> str:
    last = d["last"]
    c, f = html.escape(co(last)), html.escape(filer(last))
    kick = "アクティビストの記載あり" if d["activist"] else "節目を越えた" if d["kind"] == "crossed" else "買い増し中"
    if d["kind"] == "crossed":
        head = f"{f}、{c}の{LADDER_JA[d['crossed'][0]][0]}を超える"
    elif d["n_ups"] >= 3:
        head = f"{f}、{c}株の買い増しを続ける"
    else:
        head = f"{f}、{c}株を買い増し"
    facts = (f"<b>{d['start']:.2f}% → {last['ratio']:.2f}%</b> ｜ {d['since']}〜{last['submitted'][:10]}に{d['n_filings']}回の届け出")
    nm = d["next"]
    nxt = (f"<p class='next'><span>次の節目</span>{LADDER_JA[nm[0]][0]}（{nm[0]:.1f}%）まであと{nm[0] - last['ratio']:.1f}ポイント。"
           f"届けば{LADDER_JA[nm[0]][4]}を得る。</p>" if nm else "")
    return (f"<article class='story'><p class='kicker'>{kick}</p><h3><a href='{site}/company/{d['code']}.html'>{head}</a></h3>"
            f"{explain.spark(d['series'], d['r0'] or d['start'])}<p class='facts-line'>{facts}</p>{nxt}"
            f"<p class='story-foot'>{f} · <a href='{site}/company/{d['code']}.html'>{c} {d['code']}</a></p>"
            f"<button class='follow' type='button' data-k='c:{d['code']}' data-n='{c}'>フォローする</button></article>")


def stories(site: str, ds, more: bool = True) -> str:
    if not ds:
        return ""
    return ("<section class='stories'><h2><span class='live'></span>進行中の動き</h2>"
            "<p class='legend'>まだ動いている保有：何度も買い増している、または直近30日に法律上の節目を越えたもの。届け出から決まった規則で選んでおり、意見や推奨ではありません。"
            "運用会社の顧客資産は除いています。</p><div class='story-grid'>" + "".join(story_card(site, d) for d in ds) + "</div>"
            + (f"<p><a href='{site}/ja/developing.html'>進行中の動きをすべて見る →</a></p>" if more else "") + "</section>")


def subscribe_box(site: str, medium: str) -> str:
    return ("<div class='subscribe'><h3>土曜版（英語のメール・無料）</h3><p>毎週土曜に、その週の主な届け出を英語でまとめてお届けします。"
            "新規の大量保有、大きな買い増しと売却、公開買付、提案の可能性を記載した提出者の一覧。全件の一覧へのリンク付き。</p>"
            f"<form class='sub' action='https://buttondown.com/api/emails/embed-subscribe/{layout.BD_USER}' method='post'>"
            "<input type='email' name='email' placeholder='メールアドレス' required aria-label='メールアドレス'>"
            f"<input type='hidden' name='tag' value='lang-ja'><input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='{html.escape(medium)}'>"
            "<button type='submit'>購読する</button></form>"
            "<p class='fine'>週1通。いつでも解除できます。公開された届け出の事実をまとめたもので、投資助言ではありません。"
            f"<a href='{site}/terms.html'>利用規約</a> · <a href='{site}/privacy.html'>プライバシー</a>（英語）</p></div>")


def ask_box(site: str, page: str) -> str:
    return ("<div class='ask' id='ask'><h3>質問を送る</h3><p>届け出の中で分からないことがあれば、質問をお送りください。役に立つものから、名前を伏せて"
            f"<a href='{site}/ja/questions.html'>読者の質問</a>のページと土曜版でお答えします。日本語で構いません。</p>"
            f"<form class='askf' action='https://buttondown.com/api/emails/embed-subscribe/{layout.BD_USER}' method='post'>"
            "<textarea name='metadata__question' required maxlength='600' rows='3' aria-label='質問' "
            "placeholder='例：提案の可能性を記載したファンドが、そのあと売却するのはなぜですか？'></textarea>"
            "<div class='askrow'><input type='email' name='email' placeholder='回答を受け取るメールアドレス' required aria-label='メールアドレス'>"
            f"<input type='hidden' name='tag' value='{qa_mod.TAG}'><input type='hidden' name='metadata__page' value='{html.escape(page)}'>"
            "<input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='ask-ja'>"
            "<button type='submit'>質問を送る</button></div></form>"
            "<p class='fine'>質問を送ると、回答をお届けするため無料の土曜版（英語）にも登録されます。いつでも解除できます。"
            "お答えするのは届け出の内容とルールの説明までで、売買の判断についてはお答えできません。</p></div>")


def _stats(items) -> str:
    n_new, n_up, n_down, _ = timeline.moves(items)
    cells = [(len(items), "件の届け出"), (n_new, "新規の5%超"), (n_up, "買い増し"), (n_down, "売り"),
             (sum(1 for i in items if i["activist_flag"]), "提案の可能性 †")]
    return "<div class='stats'>" + "".join(f"<div class='stat'><b>{v:,}</b><span>{l}</span></div>" for v, l in cells) + "</div>"


def top(site: str, latest_wk, wk_items, ed, stories_list, latest, n_filings, n_cos, since, newest, highlights) -> tuple[str, str]:
    import front
    hero = ("<section class='hero front'><div class='wrap'><div id='subscribe'>"
            "<div class='top-slot'><div class='since'></div><div class='mine'></div></div>"
            "<p class='kicker'>日本企業の「持ち主」の公開記録</p>"
            "<h1><span>誰が日本企業の</span><span>株を</span><span>買い集め、</span><span>誰が</span><span>手放しているのか。</span></h1>"
            "<p class='lead'>上場企業の株を5%を超えて持った者は、それを公に届け出なければならない。持ち分が動けば、また届け出る。"
            "その1週間分を毎週土曜、1通の英語メールにまとめて無料で届けている。</p>"
            + front.form(site, ed, "ja-home", "ja")
            + f"<p class='newhere'><a class='btn line' href='{site}/ja/start/'>はじめての方へ：3分でわかる読み方 →</a></p></div>"
            "<aside class='side'><div class='since'></div><div class='mine'></div>" + (front.peek(site, ed, "ja") if ed and ed["picks"] else "")
            + "</aside></div></section>")
    find = (f"<div class='find'><form class='hs' action='{site}/search.html' method='get' role='search'><input type='search' name='q' "
            "placeholder='会社名・証券コード・投資家名' aria-label='会社・投資家を探す'><button type='submit'>探す</button></form></div>")
    shown = {i["doc_id"] for i in ed["picks"]} if ed else set()
    same = bool(ed) and ed["wk"] == latest_wk
    wk_block = ""
    if latest_wk:
        h = f"{latest_wk} までの1週間から" if same else f"今週ここまで（{latest_wk} まで）"
        ol = brief_ol(site, wk_items, highlights, h, limit=8 if same else 6, skip=shown if same else ())
        wk_block = (ol or f"<h2>{h}</h2>").replace("</h2>", "</h2>" + _stats(wk_items), 1)
    trust = (f"<p class='trust'>記録済み <b>{n_filings:,}</b> 件 · <b>{n_cos:,}</b> 社 · {since}〜{newest} · 出典：金融庁 EDINET · "
             f"すべての行が届け出の原本にリンク · <a href='{site}/about.html'>集計方法（英語）</a></p>")
    faq = [("大量保有報告書とは？", "上場企業の株式等を5%を超えて保有した者が、5営業日以内に提出する届け出です（金融商品取引法）。その後、保有割合が1%以上動くたびに変更報告書を出します。"
            "金融庁のEDINETで公開されています。"),
           ("EDINETを直接見るのと何が違う？", "EDINETは届け出が1件ずつ並ぶだけです。ここでは毎営業日に集め、保有割合・増減・保有目的を読み取り、会社ごと・投資家ごとに履歴として残しています。"
            "法律上の節目（3分の1・過半数など）に照らして、その届け出が何を意味するかも添えています。"),
           ("「フォローする」とは？", "会社や投資家をフォローすると、次にトップを開いたときにそれが並び、前回以降の新しい届け出に印が付きます。保存先はご自分のブラウザだけで、私たちには送られません。"),
           ("お金はかかる？", "サイトも土曜版のメールも無料です。"),
           ("投資助言？", "いいえ。公開された届け出の事実をまとめたもので、特定の銘柄の売買を勧めたり評価したりはしません。")]
    faq_html = "<h2>よくある質問</h2>" + "".join(f"<details class='faq'><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>" for q, a in faq)
    body = (trust + find + stories(site, stories_list[:6]).replace(
                "<div class='story-grid'>", "<p class='small muted' id='followhint'>気になる会社の「フォローする」を押しておくと、次に来たときこのページの上に並び、"
                "新しい届け出に印が付きます。この端末のブラウザにだけ保存されます。</p><div class='story-grid'>", 1)
            + wk_block + front.contents(site, ed, "ja-home-mid", "ja")
            + "<h2 id='latest'>最新の届け出</h2>" + rows(site, latest)
            + f"<p><a href='{site}/weeks.html'>週ごとの記録（英語）→</a> &nbsp; <a href='{site}/companies.html'>{n_cos:,}社の一覧（英語）→</a></p>"
            + faq_html + ask_box(site, "ja/") + subscribe_box(site, "ja-home-bottom"))
    return hero, body


def start(site: str, example, n_filings: int, n_cos: int, since: str) -> str:
    ex = ""
    if example:
        i = example
        chg = "新規" if i["change"] is None else f"{i['change']:+.2f}pt"
        m = meaning(i)
        ex = ("<h2 id='row'>1行を、ゆっくり読む</h2><p>今週の記録から実際の1行を取り出しました。台帳のどの行も、同じ5つの部分でできています。</p>"
              "<div class='anatomy'>"
              f"<div><span class='n'>1</span><b>会社</b><p><a href='{site}/company/{i['code']}.html'>{html.escape(co(i))}</a> <span class='muted'>{i['code']}</span></p>"
              "<small>株を持たれている上場企業。4桁の英数字は東京証券取引所の証券コード。</small></div>"
              f"<div><span class='n'>2</span><b>提出者</b><p>{html.escape(filer(i))}</p><small>株を持っている者。ファンドと運用会社、一族など複数で持つ場合は合算して届け出る。</small></div>"
              f"<div><span class='n'>3</span><b>保有割合</b><p>{i['ratio']:.2f}%</p><small>提出者がいま持っていると届け出た割合。</small></div>"
              f"<div><span class='n'>4</span><b>増減</b><p>{chg}</p><small>前回の届け出からの変化（ポイント）。「新規」は初めての届け出、つまり5%を超えたばかり。</small></div>"
              f"<div><span class='n'>5</span><b>保有目的</b><p>{html.escape(purpose(i))}{' †' if i.get('activist_flag') else ''}</p>"
              "<small>提出者自身が書いた目的を短く分類したもの。† は経営陣に提案を行う可能性があると記載した提出者。</small></div></div>"
              + (f"<p class='meaning'><span>意味すること</span>{html.escape(m)}</p>" if m else ""))
    rungs = "".join(f"<li><b>{v[0]}</b>{'' if '%' in v[0] else f' <span class=muted>（{k:.1f}%）</span>'} · {v[1]}。<span>{html.escape(v[2])}</span></li>"
                    for k, v in LADDER_JA.items())
    return (
        "<p class='lead'>日本では、上場企業の株を5%を超えて持った者は、5営業日以内にそれを公に届け出なければなりません。そして持ち分が1ポイント動くたびに、また届け出ます。"
        "この届け出の積み重ねこそが、「誰が日本企業を持っているのか」をいちばん新しく映す記録です。読み方は3分でわかります。</p>"
        f"<p class='trust'>記録済み {n_filings:,} 件 · {n_cos:,} 社 · {since} から · 出典：金融庁 EDINET</p>"
        "<h2>ルールはひとつ</h2><div class='pillars'>"
        "<div><h3>5%を超えたら、届け出る</h3><p>大量保有報告書。5%を超えてから5営業日以内に、保有者・割合・目的を明らかにする。</p></div>"
        "<div><h3>1ポイント動いたら、また届け出る</h3><p>変更報告書。持ち分が1ポイント以上増えても減っても提出する。こうして、ひとつの保有が物語になっていく。</p></div>"
        "<div><h3>5%を割ったら、沈黙する</h3><p>出ていくときに最後の1通。それ以降は届け出の義務がないため、売却の報告がその保有の最後の記録になることが多い。</p></div></div>"
        + ex +
        "<h2 id='ladder'>所有のはしご</h2><p>株の持ち分は、法律で決まったいくつかの節目でその意味が大きく変わります。会社ページにはこの節目を必ず示し、提出者が節目を越えるたびに台帳がそれを告げます。</p>"
        + explain.ladder_svg([], big=True, shorts={k: v[1] for k, v in LADDER_JA.items()}) + f"<ol class='rungs'>{rungs}</ol>"
        "<p class='small muted'>法律上の節目は議決権を基準とし、特別決議は株主総会に出席した議決権で数えます。届け出の割合は潜在株を含む株券等の割合なので、"
        "このはしごは「その持ち分で何ができるか」の目安であり、法的な見解ではありません。</p>"
        "<h2>見ておきたい3つのこと</h2><ol class='brief'>"
        f"<li><span><b>新しい5%超の横に † が付いたとき。</b>保有者が経営陣に迫る選択肢を残しています。日本のアクティビストの動きの多くは、ここから始まります。"
        f"<a href='{site}/activists/'>アクティビスト一覧（英語）</a></span></li>"
        f"<li><span><b>同じ名前が何度も出てくるとき。</b>1回の買い増しは売買にすぎませんが、3か月で4回なら、意図をもって保有が積み上げられています。"
        f"<a href='{site}/ja/developing.html'>進行中の動き</a>にまとめています。</span></li>"
        f"<li><span><b>持ち分が節目に近づいたとき。</b>3分の1・過半数・3分の2・90%は、それぞれ保有者にできることを変えます。公開買付（TOB）もたいていどれかを目指します。"
        f"<a href='{site}/tender-offers.html'>公開買付の一覧（英語）</a></span></li></ol>"
        "<h2>台帳を自分のものに</h2><p>会社や投資家のページで<b>「フォローする」</b>を押すと、次にサイトを開いたとき、フォローした会社がトップの最初に並び、"
        "前回の訪問以降の届け出に印が付きます。登録は要りません。この端末のブラウザにだけ保存されます。</p>"
        f"<h2>まだ分からないことがあれば</h2><p>質問をお送りください。<a href='{site}/ja/questions.html'>読者の質問</a>のページと土曜版でお答えします。</p>"
        "<h2>この台帳がしないこと</h2><p>この台帳が伝えるのは、保有者が届け出た事実です。推奨も、評価も、予想もしません。すべての行から原本の届け出を開いて、ご自身で確かめられます。</p>"
        + subscribe_box(site, "ja-start"))


def developing(site: str, ds) -> str:
    return ("<p class='lead'>物語がまだ終わっていない届け出です。投資家が届け出のたびに買い増している保有、あるいは法律上の節目を越えたばかりの保有。"
            "どのカードにも、次の節目とそこまでの距離を示しています。</p>"
            + (stories(site, ds, more=False) if ds else "<p>今週は条件に合う保有がありません。</p>")
            + "<p class='small muted'>規則：直近150日に2回以上の増加（初回の届け出と増加を含む）で合計2ポイント以上、または直近30日に5%以外の節目を越えたもの。"
            "最新の届け出が45日以内のもの。運用会社の顧客資産と証券会社の商品在庫は除外。"
            f"<a href='{site}/ja/start/#ladder'>節目について</a></p>" + subscribe_box(site, "ja-developing"))


def questions_page(site: str, qs) -> str:
    intro = "<p class='lead'>読者から届いた質問に、わかりやすくお答えします。多くの方の役に立つものを選び、送り主の名前は伏せて掲載します。</p>"
    if qs:
        items = "".join(f"<article class='qa'><p class='kicker'>{html.escape(q.get('date', ''))}</p><h3>{html.escape(q.get('q_ja') or q['q'])}</h3>"
                        f"<p>{qa_mod._md(q.get('a_ja') or q['a'])}</p></article>" for q in qs)
    else:
        items = (f"<p>質問が届きしだい、ここに回答を載せていきます。それまでは<a href='{site}/ja/start/'>3分でわかる読み方</a>が、"
                 "よくある疑問の多くに答えています。</p>")
    return intro + ask_box(site, "ja/questions") + "<h2>これまでの回答</h2>" + items
