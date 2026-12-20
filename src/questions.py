"""読者の質問コーナー（掲示板の前段階）。
質問はButtondownの登録フォームで受け取る（タグ reader-question、メタデータ question/page）。メールアドレスと質問はButtondown内にだけ残り、
リポジトリやActionsのログには書かない（公開リポジトリのため）。回答を公開するものだけを data/questions.json に手で追加する:
[{"date": "2026-12-27", "q": "質問（英語）", "a": "回答（英語、Markdownの[リンク](URL)可）", "code": "3086"（任意）}]
"""
from __future__ import annotations
import html, json, os, re

import layout

PATH = "data/questions.json"
TAG = "reader-question"


def load(path: str = PATH) -> list[dict]:
    try:
        qs = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return sorted((q for q in qs if q.get("q") and q.get("a")), key=lambda q: q.get("date", ""), reverse=True)


def _md(t: str) -> str:
    t = html.escape(t, quote=False)
    return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", lambda m: f"<a href='{html.escape(m.group(2))}'>{m.group(1)}</a>", t)


def ask_box(site: str, page: str, about: str | None = None) -> str:
    """質問フォーム。送ると週報にも登録される（回答はメールで届く）ことを最初に明示する。"""
    lead = (f"Something in {html.escape(about)}'s filings you would like explained?" if about
            else "Something in the filings you would like explained?")
    return (f"<div class='ask' id='ask'><h3>Ask the ledger</h3><p>{lead} Send us the question. We answer the useful ones in the Saturday edition "
            f"and on the <a href='{site}/questions.html'>reader questions</a> page, without your name.</p>"
            f"<form class='askf' action='https://buttondown.com/api/emails/embed-subscribe/{layout.BD_USER}' method='post'>"
            "<textarea name='metadata__question' required maxlength='600' rows='3' aria-label='Your question' "
            "placeholder='For example: why would a fund file that it may make proposals, and then sell?'></textarea>"
            "<div class='askrow'><input type='email' name='email' placeholder='Your email, for the answer' required aria-label='Email address'>"
            f"<input type='hidden' name='tag' value='{TAG}'><input type='hidden' name='metadata__page' value='{html.escape(page)}'>"
            "<input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='ask'>"
            "<button type='submit'>Send question</button></div></form>"
            "<p class='fine'>Sending a question also subscribes you to the free Saturday edition, which is how the answer reaches you; unsubscribe at any time. "
            "We explain what filings say and how the rules work. We cannot say whether to buy or sell anything. "
            "Already a reader? Just reply to any edition.</p></div>")


def page_body(site: str, qs: list[dict]) -> str:
    intro = ("<p class='lead'>Questions sent in by readers, answered in plain English. We pick the ones that help most people understand "
             "Japan's ownership filings, and publish them without the sender's name.</p>")
    if qs:
        items = "".join(
            f"<article class='qa' id='q{n}'><p class='kicker'>{html.escape(q.get('date', ''))}"
            + (f" · <a href='{site}/company/{html.escape(q['code'])}.html'>{html.escape(q['code'])}</a>" if q.get("code") else "")
            + f"</p><h3>{html.escape(q['q'])}</h3><p>{_md(q['a'])}</p></article>" for n, q in enumerate(qs))
    else:
        items = ("<p>The first answers will appear here once readers' questions come in. Until then, the "
                 f"<a href='{site}/start/'>three-minute guide</a> and the <a href='{site}/guide/'>guides</a> cover the questions people ask most.</p>")
    return intro + ask_box(site, "questions") + "<h2>Answered</h2>" + items


def email_md(site: str, qs: list[dict], today: str, days: int = 14) -> list[str]:
    """週報に載せる「読者の質問」（直近に回答したものを1つ）。"""
    import datetime as dt
    lo = (dt.date.fromisoformat(today) - dt.timedelta(days=days)).isoformat()
    fresh = [q for q in qs if q.get("date", "") >= lo]
    if not fresh:
        return []
    q = fresh[0]
    return ["## A reader asks", "", f"**{q['q']}**", "", q["a"], "",
            f"[More answers, or ask your own →]({site}/questions.html)", ""]
