"""サイト共通のデザイン（ヘッダー・ナビ・フッター・CSS・登録フォーム）。
海外の機関投資家・アナリスト向けに、落ち着いた配色と読みやすい表を共通化する。外部CSS/フォント/JSは使わない（費用0円・高速）。"""
from __future__ import annotations
import html, json

VERIFY = "<meta name='google-site-verification' content='N9mMq-gy4V20LB2NUa3iu9hLFDw58RwpY83ELVfB4Us'>"
BD_USER = "JapanOwnershipLedger"
# 任意のアクセス解析（Cloudflare Web Analytics、無料・Cookieなし）。Actionsの変数 CF_BEACON_TOKEN を入れた時だけ有効。
import os as _os
CF_BEACON = _os.environ.get("CF_BEACON_TOKEN", "").strip()


def analytics_tag() -> str:
    if not CF_BEACON:
        return ""
    tok = json.dumps({"token": CF_BEACON})
    return ("<script defer src='https://static.cloudflareinsights.com/beacon.min.js' "
            f"data-cf-beacon='{html.escape(tok)}'></script>")

# 印章（はんこ）をモチーフにした朱色の角印。文字は描かず図形だけ（フォントに依存しない）
LOGO_SVG = ("<svg class='seal' width='26' height='26' viewBox='0 0 26 26' aria-hidden='true'>"
            "<rect x='1' y='1' width='24' height='24' fill='none' stroke='#a8261b' stroke-width='2'/>"
            "<rect x='5' y='5' width='16' height='16' fill='#a8261b'/>"
            "<path d='M8 17.5l3.6-4.2 2.8 2.2 4-5.3' stroke='#faf7f0' stroke-width='1.8' fill='none' stroke-linecap='square'/></svg>")
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 26 26'%3E%3Crect width='26' height='26' fill='%23a8261b'/%3E"
           "%3Cpath d='M6 18.5l4.4-5.2 3.4 2.7 5-6.5' stroke='%23faf7f0' stroke-width='2.2' fill='none'/%3E%3C/svg%3E")

# 金融専門紙の紙面をイメージ: 生成り色の紙、墨色の文字、細い罫線、朱色は印章と重要な印だけに使う。
# 角丸カード・グラデーション・絵文字は使わない（いかにも自動生成に見えるため）。外部フォントも読み込まない（費用0円・高速・プライバシー）。
CSS = """
:root{--paper:#faf7f0;--paper2:#f2ede2;--ink:#151515;--ink2:#2b2b2b;--muted:#6f6a60;--rule:#d8d1c2;--rule2:#b9b09c;--red:#a8261b;--up:#1f5f3f;--down:#a8261b;
--serif:"Iowan Old Style","Palatino Linotype","Book Antiqua",Palatino,"Hiragino Mincho ProN","Yu Mincho","Noto Serif JP",Georgia,serif;
--sans:-apple-system,BlinkMacSystemFont,"Segoe UI","Helvetica Neue",Arial,"Hiragino Sans","Noto Sans JP",sans-serif}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.62 var(--serif);font-kerning:normal}
a{color:var(--ink);text-decoration:underline;text-decoration-color:var(--rule2);text-underline-offset:3px;text-decoration-thickness:1px}
a:hover{text-decoration-color:var(--red);color:var(--red)}
.wrap{max-width:1120px;margin:0 auto;padding:0 28px}
.topline{font:12px/1 var(--sans);color:var(--muted);letter-spacing:.06em;text-transform:uppercase;border-bottom:1px solid var(--rule)}
.topline .wrap{display:flex;justify-content:space-between;gap:12px;padding-top:9px;padding-bottom:9px}
header.site{border-bottom:3px double var(--ink)}
header.site .mast{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;padding-top:22px;padding-bottom:16px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--ink)}
.brand:hover{color:var(--ink)}
.brand .name{font:400 30px/1 var(--serif);letter-spacing:.01em}
.brand .tag{display:block;font:italic 14px/1.3 var(--serif);color:var(--muted);margin-top:6px}
nav.main{display:flex;gap:22px;flex-wrap:wrap;font:13px/1 var(--sans);letter-spacing:.04em;text-transform:uppercase}
nav.main a{text-decoration:none;color:var(--ink2);padding:6px 0;border-bottom:1px solid transparent}
nav.main a:hover{color:var(--red);border-bottom-color:var(--red)}
nav.main a.cta{color:var(--red);font-weight:600}
.crumbs{font:12.5px/1.4 var(--sans);color:var(--muted);margin:22px 0 0;letter-spacing:.02em}.crumbs a{color:var(--muted);text-decoration:none}
main{padding:6px 0 56px}
h1{font:400 clamp(30px,4.6vw,46px)/1.12 var(--serif);margin:18px 0 14px;letter-spacing:-.01em;max-width:900px}
h2{font:400 25px/1.25 var(--serif);margin:46px 0 14px;padding-top:10px;border-top:1px solid var(--ink)}
h3{font:600 17px/1.3 var(--serif);margin:22px 0 6px}
.kicker{font:600 11.5px/1.45 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--red);margin:26px 0 0}
.lead{font-size:20px;line-height:1.5;color:var(--ink2);max-width:760px}
.muted{color:var(--muted)}.small{font-size:13px}
p{max-width:780px}
.hero{border-bottom:1px solid var(--rule)}
.hero .wrap{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:48px;padding-top:30px;padding-bottom:36px}
.hero h1{font-size:clamp(34px,5.2vw,56px);margin-top:10px}
.hero .side{border-left:1px solid var(--rule);padding-left:32px}
.edition{font:600 11.5px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin:6px 0 10px}
.stats{display:grid;grid-template-columns:repeat(5,1fr);border-top:1px solid var(--ink);border-bottom:1px solid var(--rule);margin:18px 0 6px}
.stat{padding:12px 14px 12px 0;border-right:1px solid var(--rule);margin-right:14px}.stat:last-child{border-right:0;margin-right:0}
.stat b{display:block;font:400 34px/1.05 var(--serif);font-variant-numeric:lining-nums tabular-nums}
.stat span{font:12px/1.3 var(--sans);color:var(--muted);letter-spacing:.02em}
.side .stats{grid-template-columns:1fr 1fr;border-bottom:0}
.side .stat{border-right:0;margin-right:0;border-bottom:1px solid var(--rule);padding:12px 0}.side .stat:last-child{grid-column:1/-1}
.tbl{overflow-x:auto;margin:10px 0 8px;border-top:2px solid var(--ink)}
table.data{border-collapse:collapse;width:100%;font:14.5px/1.45 var(--sans)}
table.data th{text-align:left;font:600 11px/1.2 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);padding:10px 12px 9px 0;border-bottom:1px solid var(--ink);white-space:nowrap}
table.data td{padding:11px 12px 11px 0;border-bottom:1px solid var(--rule);vertical-align:top}
table.data tbody tr:hover{background:var(--paper2)}
table.data a{text-decoration:none}table.data a:hover{text-decoration:underline}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td.src{white-space:nowrap;font-size:13px}td.date{white-space:nowrap;color:var(--muted);font-variant-numeric:tabular-nums}
td.date .ja{white-space:normal;max-width:170px}
td.lead-cell a{font-weight:600}
.up{color:var(--up)}.down{color:var(--down)}.flat{color:var(--muted)}
.ja{display:block;font-size:12px;color:var(--muted);font-weight:400}
.badge{display:inline-block;font:600 10.5px/1.5 var(--sans);letter-spacing:.08em;text-transform:uppercase;padding:0 0 0 2px;white-space:nowrap;vertical-align:1px}
.b-new{color:var(--ink)}.b-new::before{content:"";display:inline-block;width:6px;height:6px;background:var(--ink);margin-right:5px;vertical-align:1px}
.b-flag{color:var(--red)}.b-amd{color:var(--muted)}.b-exit{color:var(--muted)}.b-note{color:#8a5a00;border-bottom:1px dotted #8a5a00}
.dag{color:var(--red);font-weight:600}
.legend{font:12.5px/1.5 var(--sans);color:var(--muted);margin:8px 0 0;max-width:none}
.box{border-top:1px solid var(--ink);border-bottom:1px solid var(--rule);padding:16px 0;margin:26px 0}
.note{font-size:15.5px;color:var(--ink2)}
.offer{border:1px solid var(--ink);background:var(--paper2);padding:16px 18px;margin:26px 0}.offer h3{margin:0 0 6px}.offer p{margin:6px 0}
a.btn{display:inline-block;background:var(--ink);color:var(--paper);padding:9px 16px;font:600 14px/1.2 var(--sans);text-decoration:none;margin:6px 12px 2px 0}a.btn:hover{background:var(--red)}
.subscribe{border-top:2px solid var(--ink);border-bottom:1px solid var(--ink);padding:22px 0 20px;margin:34px 0;background:none}
.subscribe h3{margin:0 0 6px;font:400 24px/1.2 var(--serif)}
.subscribe p{margin:0 0 14px;color:var(--ink2);font-size:16px}
.subscribe .fine{font:12px/1.5 var(--sans);color:var(--muted);margin:10px 0 0}.subscribe .fine a{color:var(--muted)}
.hero .subscribe{margin:22px 0 0}
form.sub{display:flex;gap:0;flex-wrap:wrap;max-width:520px;border:1px solid var(--ink)}
form.sub input[type=email]{flex:1 1 220px;padding:12px 14px;border:0;background:#fff;font:15px var(--sans);color:var(--ink);border-radius:0;outline-offset:-3px}
form.sub button{padding:12px 22px;border:0;background:var(--ink);color:var(--paper);font:600 13px var(--sans);letter-spacing:.08em;text-transform:uppercase;cursor:pointer;border-radius:0}
form.sub button:hover{background:var(--red)}
.cols{columns:3 240px;column-gap:36px;padding:0;list-style:none;margin:10px 0;font:14.5px/1.5 var(--sans)}.cols li{break-inside:avoid;padding:4px 0;border-bottom:1px solid var(--paper2)}
.cols a{text-decoration:none}.cols a:hover{text-decoration:underline}
.filter{width:100%;max-width:380px;padding:10px 12px;border:1px solid var(--ink);background:#fff;font:14px var(--sans);margin:6px 0 10px;border-radius:0}
.prose{max-width:740px}.prose li{margin:6px 0}
code{font:13.5px/1.45 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--paper2);padding:1px 4px}
pre.code{max-width:820px;overflow-x:auto;background:var(--paper2);border-left:3px solid var(--rule2);padding:14px 16px;margin:12px 0 22px;font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}pre.code code{background:none;padding:0;font:inherit}
.facts{display:grid;grid-template-columns:repeat(5,1fr);border-top:1px solid var(--ink);border-bottom:1px solid var(--rule);margin:18px 0}
.facts div{padding:10px 14px 12px 0;border-right:1px solid var(--rule);margin-right:14px}.facts div:last-child{border:0;margin:0}
.facts dt{font:600 10.5px/1.3 var(--sans);color:var(--muted);text-transform:uppercase;letter-spacing:.1em}
.facts dd{margin:4px 0 0;font:400 18px/1.3 var(--serif)}
ol.brief{list-style:none;counter-reset:b;padding:0;margin:6px 0 0;max-width:860px}
ol.brief li{counter-increment:b;display:grid;grid-template-columns:34px 1fr;gap:6px;padding:12px 0;border-bottom:1px solid var(--rule);font-size:17.5px;line-height:1.45}
ol.brief li::before{content:counter(b);font:400 22px/1.1 var(--serif);color:var(--red)}
ol.brief a{text-decoration-color:var(--rule2)}
.pillars{display:grid;grid-template-columns:repeat(3,1fr);gap:0;border-top:1px solid var(--ink);margin:14px 0}
.pillars div{padding:14px 22px 6px 0;margin-right:22px;border-right:1px solid var(--rule)}.pillars div:last-child{border:0;margin:0}
.pillars.two{grid-template-columns:1fr 1fr}.pillars h3{margin:0 0 6px;font:400 19px/1.3 var(--serif)}.pillars p{margin:0;font-size:15.5px;color:var(--ink2)}
figure.chart{margin:12px 0 8px;max-width:860px}figure.chart svg{width:100%;height:auto;font:11px var(--sans);fill:var(--muted)}
figure.chart figcaption{font:12.5px/1.5 var(--sans);color:var(--muted);margin-top:6px}
figure.bars>div{display:grid;grid-template-columns:minmax(150px,300px) 1fr;gap:0 14px;align-items:center;padding:4px 0}figure.bars .bl{text-align:right;font-size:15.5px;line-height:1.25}
figure.bars .bt{border-left:1px solid var(--ink);padding:1px 0}figure.bars .bt span{display:flex;align-items:center;gap:7px;font:11px/12px var(--sans);color:var(--muted)}
figure.bars .bt .now{font:600 13px/16px var(--sans);color:var(--ink)}figure.bars .bt i{display:block;height:10px;background:var(--rule2)}figure.bars .bt .now i{height:14px;background:var(--red)}
figure.bars .bt span+span{margin-top:2px}figure.bars ul.key{margin:0 0 10px}figure.bars ul.key span{height:10px;vertical-align:-1px;background:var(--red)}figure.bars ul.key .was{background:var(--rule2)}
ul.key{list-style:none;padding:0;margin:8px 0 0;display:flex;flex-wrap:wrap;gap:6px 22px;font:13.5px/1.4 var(--sans)}
ul.key span{display:inline-block;width:14px;height:3px;margin-right:7px;vertical-align:4px}
.pro-teaser{border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:12px 0;margin:26px 0 0;font-size:16px}
.pro-teaser .kicker{display:inline;margin-right:10px}
details.faq{border-bottom:1px solid var(--rule);padding:12px 0}details.faq summary{cursor:pointer;font:400 18px/1.4 var(--serif);list-style:none}
details.faq summary::-webkit-details-marker{display:none}details.faq summary::before{content:"+";display:inline-block;width:22px;color:var(--red)}
details.faq[open] summary::before{content:"–"}details.faq p{margin:8px 0 0 22px;font-size:16px;color:var(--ink2)}
footer.site{border-top:3px double var(--ink);font:13px/1.55 var(--sans);color:var(--muted);padding:28px 0 40px}
footer.site .cols3{display:grid;grid-template-columns:2fr 1fr 1fr;gap:36px}
footer.site h4{margin:0 0 8px;font:600 11px/1 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink)}
footer.site a{color:var(--muted);text-decoration:none}footer.site a:hover{color:var(--red)}footer.site ul{list-style:none;margin:0;padding:0}footer.site li{padding:2px 0}
@media(max-width:860px){
 .hero .wrap{grid-template-columns:1fr;gap:10px}.hero .side{border-left:0;padding-left:0;border-top:1px solid var(--rule)}
 .pillars,.pillars.two{grid-template-columns:1fr}.pillars div{border-right:0;margin-right:0;border-bottom:1px solid var(--rule);padding-bottom:12px}
 .facts{grid-template-columns:1fr 1fr}.facts div{border-right:0;margin-right:0;border-bottom:1px solid var(--rule)}
}
@media(max-width:700px){
 body{font-size:16.5px}.wrap{padding:0 18px}
 header.site .mast{padding-top:16px;padding-bottom:10px;gap:12px}.brand .name{font-size:25px}.brand .tag{font-size:13px}
 nav.main{flex-wrap:nowrap;overflow-x:auto;width:100%;gap:18px;-webkit-overflow-scrolling:touch;scrollbar-width:none;padding-top:4px}nav.main a{white-space:nowrap}
 .lead{font-size:18px}h2{font-size:22px}
 .stats{grid-template-columns:repeat(3,1fr)}.stat{margin-right:10px;padding-right:8px}.stat:nth-child(3){border-right:0}.stat b{font-size:27px}
 footer.site .cols3{grid-template-columns:1fr;gap:18px}
 .tbl{overflow:visible}
 table.data thead{display:none}
 table.data,table.data tbody,table.data tr,table.data td{display:block;width:100%}
 table.data tr{border-bottom:1px solid var(--rule2);padding:10px 0}
 table.data td{border:0;padding:2px 0;text-align:right;overflow:hidden}
 table.data td::before{content:attr(data-label);color:var(--muted);font:600 10.5px/1.8 var(--sans);text-transform:uppercase;letter-spacing:.08em;text-align:left;float:left;margin-right:14px}
 table.data td.date .ja{max-width:none;clear:both}
 table.data td.lead-cell{text-align:left;font-size:16px;padding-bottom:4px}
 table.data td.lead-cell::before{content:none}
 td.num{white-space:normal}
 code{overflow-wrap:anywhere}
 .topline .wide{display:none}
 figure.chart svg{font-size:19px;overflow:visible}
 ol.brief li{font-size:16.5px;grid-template-columns:28px 1fr}
 form.sub button{flex:1 1 100%}
}
ul.results{list-style:none;padding:0;margin:14px 0 30px}ul.results li{padding:9px 0;border-bottom:1px solid var(--rule)}
ul.results a{font-weight:600}
.quick{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0 6px}.quick a{border:1px solid var(--ink);padding:8px 14px;text-decoration:none;font:13px/1.2 var(--sans);letter-spacing:.03em}
.quick a:hover{background:var(--ink);color:var(--paper)}
form.hs{display:flex;gap:8px;margin:16px 0 0}form.hs input{flex:1;min-width:0;padding:10px 12px;border:1px solid var(--ink);font:15px var(--sans);background:#fff}
form.hs button{padding:10px 16px;border:0;background:var(--ink);color:var(--paper);font:13px var(--sans);cursor:pointer}

.newbar{background:var(--ink);color:var(--paper);font:14.5px/1.5 var(--sans)}
.newbar .wrap{display:flex;align-items:center;justify-content:space-between;gap:16px;padding-top:11px;padding-bottom:11px}
.newbar p{margin:0;max-width:none}.newbar a{color:var(--paper);text-decoration-color:var(--red);text-decoration-thickness:2px;font-weight:600;white-space:nowrap}
.newbar a:hover{color:#fff}.newbar button{background:none;border:1px solid #6f6a60;color:#cfc8b8;font:12px var(--sans);padding:4px 10px;cursor:pointer;flex:0 0 auto}
nav.main a:first-child{font-weight:600;color:var(--ink)}
.ask{border:1px solid var(--ink);padding:18px 20px;margin:30px 0;background:var(--paper2)}.ask h3{margin:0 0 6px;font:400 22px/1.2 var(--serif)}
.ask p{margin:0 0 12px;font-size:16px;color:var(--ink2)}.ask .fine{font:12px/1.5 var(--sans);color:var(--muted);margin:10px 0 0}
.askf textarea{width:100%;max-width:640px;display:block;border:1px solid var(--ink);background:#fff;font:15px/1.5 var(--sans);padding:10px 12px;border-radius:0;resize:vertical}
.askrow{display:flex;flex-wrap:wrap;max-width:640px;margin-top:8px;border:1px solid var(--ink)}
.askrow input{flex:1 1 220px;border:0;padding:11px 12px;font:15px var(--sans);background:#fff;border-radius:0}
.askrow button{border:0;background:var(--ink);color:var(--paper);font:600 13px var(--sans);letter-spacing:.06em;text-transform:uppercase;padding:11px 18px;cursor:pointer}
.askrow button:hover{background:var(--red)}article.qa{border-bottom:1px solid var(--rule);padding:6px 0 14px}article.qa h3{font:400 20px/1.35 var(--serif)}
.lang{display:flex;gap:0;flex:0 0 auto;text-transform:none;letter-spacing:.02em}
.lang a,.lang b{padding:0 0 0 12px;text-decoration:none;color:var(--muted)}.lang b{color:var(--ink);font-weight:600}.lang a:hover{color:var(--red)}
/* ---- 初めての読者・また来る読者のための部品（2026-12 追加） ---- */
.tip{position:relative;cursor:help;border-bottom:1px dotted var(--muted)}
.tip:hover::after,.tip:focus::after{content:attr(data-tip);position:absolute;left:0;top:calc(100% + 8px);z-index:5;width:260px;white-space:normal;
 background:var(--ink);color:var(--paper);font:400 13px/1.45 var(--sans);letter-spacing:0;text-transform:none;padding:10px 12px}
details.howto{margin:4px 0 10px;font:13px/1.55 var(--sans);color:var(--muted)}details.howto summary{cursor:pointer;color:var(--ink2);font-weight:600}
details.howto p{margin:6px 0;max-width:none}
tr.fresh td:first-child{box-shadow:inset 3px 0 0 var(--red);padding-left:10px}
tr.fresh td.date::after{content:"New since your last visit";display:block;font:600 10px/1.4 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--red)}
button.follow{font:600 11px/1 var(--sans);letter-spacing:.1em;text-transform:uppercase;background:none;color:var(--ink);border:1px solid var(--ink);padding:6px 10px;cursor:pointer;border-radius:0;vertical-align:2px}
button.follow:hover{border-color:var(--red);color:var(--red)}
button.follow[aria-pressed=true]{background:var(--ink);color:var(--paper)}button.follow[aria-pressed=true]::before{content:"✓ "}
.titlebar{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap}.titlebar h1{margin-bottom:10px}.titlebar .follow{margin-bottom:18px}
.trust{font:12.5px/1.5 var(--sans);color:var(--muted);letter-spacing:.03em;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:9px 0;max-width:none}
.trust b{color:var(--ink);font-weight:600}
.newhere{font:15px/1.5 var(--sans);margin:14px 0 0}.newhere a.btn{color:var(--paper);background:var(--red);margin:4px 0 0}.newhere a.btn:hover{background:var(--ink);color:var(--paper)}
.live{display:inline-block;width:9px;height:9px;background:var(--red);margin-right:10px;vertical-align:3px}
.story-grid{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid var(--ink)}
.story{padding:6px 22px 18px 0;margin-right:22px;border-right:1px solid var(--rule);border-bottom:1px solid var(--rule)}
.story:nth-child(3n){border-right:0;margin-right:0}
.story .kicker{margin-top:12px}.story h3{font:400 21px/1.25 var(--serif);margin:6px 0 8px}.story h3 a{text-decoration:none}.story h3 a:hover{text-decoration:underline}
svg.spark{width:100%;max-width:300px;height:auto;display:block;margin:4px 0 6px}
.facts-line{font:14px/1.45 var(--sans);margin:4px 0}.next{font-size:15px;line-height:1.45;color:var(--ink2);margin:6px 0}
.next span,.meaning span{font:600 10.5px/1 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--red);margin-right:6px}
.story-foot{font:13px/1.6 var(--sans);color:var(--muted);margin:10px 0 8px}
ol.brief .why{display:block;font-size:15px;color:var(--muted);font-style:italic;margin-top:4px}
.meaning{border-left:3px solid var(--red);padding:4px 0 4px 14px;font-size:17px;color:var(--ink2)}
figure.ladder{margin:10px 0 8px;max-width:860px}figure.ladder svg{width:100%;height:auto;font-family:var(--sans)}
figure.ladder .lm{font-size:11px;fill:var(--ink)}figure.ladder .ls{font-size:10px;fill:var(--muted);letter-spacing:.06em;text-transform:uppercase}
figure.ladder .ln{font-size:11.5px;font-weight:600}figure.ladder figcaption{font:12.5px/1.5 var(--sans);color:var(--muted);margin-top:4px}
ol.rungs{padding-left:20px;max-width:820px}ol.rungs li{margin:8px 0;font-size:16.5px}ol.rungs li span{color:var(--ink2)}
.anatomy{display:grid;grid-template-columns:1.1fr 1.2fr .8fr 1fr 1.3fr;border-top:2px solid var(--ink);border-bottom:1px solid var(--rule);margin:12px 0}
.anatomy div{padding:12px 14px 14px 0;border-right:1px solid var(--rule);margin-right:14px}.anatomy div:last-child{border:0;margin:0}
.anatomy b{font:600 10.5px/1 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.anatomy .n{display:inline-block;width:18px;font:400 18px/1 var(--serif);color:var(--red)}
.anatomy p{margin:8px 0 6px;font:600 15px/1.35 var(--sans)}.anatomy small{display:block;font:13px/1.45 var(--sans);color:var(--ink2)}
.mine:empty{display:none}.mine{margin:4px 0 18px}.mine h4{font:600 11.5px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--red);margin:0 0 8px}
.mine ul{list-style:none;padding:0;margin:0;border-top:1px solid var(--ink)}.mine li{padding:9px 0;border-bottom:1px solid var(--rule);font:14px/1.4 var(--sans)}
.mine li a{font-weight:600;text-decoration:none}.mine li small{display:block;color:var(--muted)}.mine li.new small{color:var(--red)}
.since:empty{display:none}.since{font:14px/1.5 var(--sans);border-left:3px solid var(--red);padding-left:12px;margin:4px 0 16px}

/* ---- トップの最初の画面: 左に登録欄、右に直近の号の中身 ---- */
.hero.front .wrap{grid-template-columns:minmax(0,1.32fr) minmax(0,1fr);gap:44px;padding-top:28px;padding-bottom:34px}
.hero.front h1{font-size:clamp(33px,4.3vw,50px);margin:12px 0 14px;text-wrap:balance}.hero.front .kicker{margin:0}.hero.front .lead{margin:0 0 20px;max-width:600px}
form.lead-form{max-width:600px}form.lead-form button{background:var(--red)}form.lead-form button:hover{background:var(--ink)}
.fine{font:12.5px/1.55 var(--sans);color:var(--muted);margin:10px 0 0}.fine a{color:var(--muted)}.fine .nw{white-space:nowrap}
a.btn.line,.newhere a.btn.line{background:none;color:var(--ink);border:1px solid var(--ink)}a.btn.line:hover,.newhere a.btn.line:hover{background:var(--ink);color:var(--paper)}
.hero.front .newhere{margin:18px 0 0}.hero.front .edition{line-height:1.4;margin:2px 0 10px;color:var(--ink)}
ol.peek{list-style:none;margin:0;padding:0;border-top:2px solid var(--ink)}
ol.peek li{display:grid;grid-template-columns:104px minmax(0,1fr);gap:14px;padding:12px 0 13px;border-bottom:1px solid var(--rule)}
ol.peek .fig b{display:block;font:400 28px/1 var(--serif);font-variant-numeric:lining-nums tabular-nums}
ol.peek small{display:block;font:12.5px/1.4 var(--sans);color:var(--muted);margin-top:4px}
ol.peek .k{display:block;font:600 10.5px/1.2 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--red);margin-bottom:4px}
ol.peek .tx{font-size:16.5px;line-height:1.38;overflow-wrap:anywhere}ol.peek .tx b{font-weight:600}
.also{font-size:15px;line-height:1.45;margin:12px 0 0;color:var(--ink2)}
.find{display:flex;flex-wrap:wrap;align-items:center;gap:12px 22px;margin:18px 0 0}.find form.hs{flex:1 1 380px;min-width:0;max-width:520px;margin:0}.find .quick{margin:0}
.toc{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:44px;border-top:2px solid var(--ink);border-bottom:1px solid var(--ink);margin:48px 0 0;padding:20px 0 26px}
.toc h2{border:0;margin:0 0 8px;padding:0}.toc dl{margin:0}.toc dl div{display:grid;grid-template-columns:180px minmax(0,1fr);gap:16px;padding:9px 0;border-top:1px solid var(--rule)}
.toc dt{font:600 16px/1.4 var(--serif)}.toc dd{margin:0;font-size:16px;line-height:1.45;color:var(--ink2)}
.toc-form{border-left:1px solid var(--rule);padding-left:32px}.toc-form h3{font:400 22px/1.25 var(--serif);margin:4px 0 6px}.toc-form p{font-size:15.5px;line-height:1.5;margin:0 0 14px;color:var(--ink2)}
.toc-form p.fine{font:12.5px/1.55 var(--sans);color:var(--muted);margin:10px 0 0}.toc-form form.sub button{flex:1 1 100%}
@media(max-width:860px){.hero.front .wrap{grid-template-columns:1fr;gap:26px;padding-top:20px}.hero.front .side{padding-top:20px}
 .toc{grid-template-columns:1fr;gap:20px}.toc-form{border-left:0;padding-left:0}}
@media(max-width:700px){.hero.front .lead{font-size:17.5px;line-height:1.45;margin-bottom:16px}.hero.front h1{margin:9px 0 11px;line-height:1.1}
 .toc dl div{grid-template-columns:1fr;gap:2px}ol.peek li{grid-template-columns:96px minmax(0,1fr);gap:12px}.find .quick{gap:8px}}

.top-slot{display:none}@media(max-width:860px){.top-slot{display:block}.side .mine,.side .since{display:none}.story-grid{grid-template-columns:1fr}.story{border-right:0;margin-right:0}
 .anatomy{grid-template-columns:1fr 1fr}.anatomy div{border-right:0;margin-right:0;border-bottom:1px solid var(--rule)}}
@media(max-width:700px){figure.bars>div{grid-template-columns:1fr}figure.bars .bl{text-align:left}table.data td.list{display:block;text-align:left}table.data td.list::before{display:block;margin-bottom:3px}.askrow button{flex:1 1 100%}figure.ladder svg{overflow:visible}figure.ladder .lm{font-size:19px}figure.ladder .ln{font-size:19px}figure.ladder .ls,figure.ladder .x{display:none}.tip:hover::after,.tip:focus::after{width:220px}.titlebar .follow{margin-bottom:6px}}
"""

# フォロー（ブラウザ内保存のみ・登録不要）と「前回の訪問以降」の印。外部送信は一切しない。
JS = """<script>(function(){
var JA=document.documentElement.lang==='ja',L=window.localStorage,b=document.body,newest=b.getAttribute('data-newest')||'',site=b.getAttribute('data-site')||'';
function get(k,d){try{var v=JSON.parse(L.getItem(k));return v==null?d:v}catch(e){return d}}
function put(k,v){try{L.setItem(k,JSON.stringify(v))}catch(e){}}
var prev='';try{prev=sessionStorage.getItem('jol_prev');if(prev===null){prev=get('jol_seen','');sessionStorage.setItem('jol_prev',prev)}}catch(e){prev=''}
if(newest&&newest>get('jol_seen',''))put('jol_seen',newest);
var fol=get('jol_follow',{}),pk=b.getAttribute('data-k');
if(location.pathname.indexOf('/start/')>=0)put('jol_started',1);
var nx=document.getElementById('newbar-x');if(nx)nx.addEventListener('click',function(){put('jol_started',1);document.getElementById('newbar').style.display='none'});
if(pk&&fol[pk]&&newest){fol[pk].s=newest;put('jol_follow',fol)}
function paint(x){var on=!!fol[x.getAttribute('data-k')];x.textContent=on?(JA?'フォロー中':'Following'):(JA?'フォローする':'Follow');x.setAttribute('aria-pressed',on?'true':'false')}
var btns=document.querySelectorAll('button.follow');
for(var i=0;i<btns.length;i++){(function(x){paint(x);x.addEventListener('click',function(){var k=x.getAttribute('data-k');
 if(fol[k])delete fol[k];else fol[k]={n:x.getAttribute('data-n'),s:newest};put('jol_follow',fol);
 var all=document.querySelectorAll('button.follow');for(var j=0;j<all.length;j++)paint(all[j]);render()})})(btns[i])}
if(prev){var trs=document.querySelectorAll('tr[data-d]');for(var t=0;t<trs.length;t++)if(trs[t].getAttribute('data-d')>prev)trs[t].className+=' fresh'}
var data=null;
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function fmt(r,c){return (r==null?'':r.toFixed(2)+'%')+(c==null?(JA?'（新規5%超）':' (new 5%+)'):c>0?' (+'+c.toFixed(2)+'pt)':c<0?' ('+c.toFixed(2)+'pt)':'')}
function render(){var M=document.querySelectorAll('.mine'),S=document.querySelectorAll('.since');if(!M.length&&!S.length)return;
 var keys=Object.keys(fol),fh=document.getElementById('followhint');if(fh)fh.style.display=keys.length?'none':'';
 if(!data){if(prev&&prev<newest||keys.length){fetch(site+'/ledger.json').then(function(r){return r.json()}).then(function(j){data=j;render()}).catch(function(){})}return}
 var n=0;if(prev&&prev<newest)for(var d in data.d)if(d>prev)n+=data.d[d];
 for(var a=0;a<S.length;a++){var s=S[a];s.textContent='';if(n){s.appendChild(el('b',null,JA?'前回の訪問以降、新しい届け出が'+n+'件。':n+' new filing'+(n>1?'s':'')+' since your last visit.'));
  s.appendChild(document.createTextNode(JA?' 下の表で赤く印を付けています。':' They are marked in red below.'))}}
 keys.sort(function(a,b){var x=(data[a[0]]||{})[a.slice(2)],y=(data[b[0]]||{})[b.slice(2)];return ((y&&y[1])||'').localeCompare((x&&x[1])||'')});
 for(var q=0;q<M.length;q++){var m=M[q];m.textContent='';if(!keys.length)continue;
 m.appendChild(el('h4',null,JA?'フォロー中':'Your ledger'));var ul=el('ul');
 keys.forEach(function(k){var t=k[0],id=k.slice(2),r=(data[t]||{})[id],li=el('li');
  var a=el('a',null,r?r[0]:fol[k].n);a.href=site+(t==='c'?'/company/'+id:'/filer/'+id)+'.html';li.appendChild(a);
  if(t==='c')li.appendChild(document.createTextNode(' '+id));
  if(r){var isnew=r[1]>(fol[k].s||'');if(isnew)li.className='new';
   li.appendChild(el('small',null,(isnew?(JA?'新しい届け出 · ':'New filing · '):(JA?'最新 · ':'Latest · '))+r[1]+' · '+r[4]+' '+fmt(r[2],r[3])))}
  ul.appendChild(li)});m.appendChild(ul)}}
render()})()</script>"""

# 日本語版があるページ（英語のパス → 日本語のパス）。それ以外のページの「日本語」は日本語版トップへ
ALT_JA = {"": "ja/", "start/": "ja/start/", "developing.html": "ja/developing.html", "questions.html": "ja/questions.html",
          "accuracy.html": "ja/accuracy.html"}


def lang_switch(site: str, cur: str, en_path: str, ja_path: str) -> str:
    en = "<b>English</b>" if cur == "en" else f"<a href='{site}/{en_path}' hreflang='en' lang='en'>English</a>"
    ja = "<b lang='ja'>日本語</b>" if cur == "ja" else f"<a href='{site}/{ja_path}' hreflang='ja' lang='ja'>日本語</a>"
    return f"<span class='lang' aria-label='Language'>{en}{ja}</span>"


NAV = [("start/", "Start here"), ("developing.html", "Developing"), ("activists/", "Activists"), ("tender-offers.html", "Tender offers"),
       ("companies.html", "Companies"), ("filers.html", "Investors"), ("weeks.html", "Archive"), ("guide/", "Guides")]
SAMPLE_URL = ""  # 最新の完了した週のページ（sitegen が設定）。登録フォームの横に「見本を見る」リンクを出して登録をためらう人を減らす


def subscribe_box(site: str, medium: str, tag: str | None = None, title: str | None = None, text: str | None = None) -> str:
    """Buttondownの埋め込みフォーム（無料プランで利用可）。ページ内で直接登録できるようにして離脱を減らす。"""
    t = title or "The Saturday edition"
    x = text or ("The week's 5% filings in English: the largest new positions, increases and exits, tender offers, "
                 "and every filer that reserves the right to make proposals to management, with a link to the full list. Sent every Saturday, Tokyo time. Free.")
    hidden = f"<input type='hidden' name='tag' value='{html.escape(tag)}'>" if tag else ""
    return (f"<div class='subscribe'><h3>{t}</h3><p>{x}</p>"
            f"<form class='sub' action='https://buttondown.com/api/emails/embed-subscribe/{BD_USER}' method='post'>"
            "<input type='email' name='email' placeholder='Your email address' required autocomplete='email' aria-label='Your email address'>"
            f"{hidden}<input type='hidden' name='utm_source' value='site'><input type='hidden' name='utm_medium' value='{html.escape(medium)}'>"
            "<button type='submit'>Subscribe free</button></form>"
            "<p class='fine'>" + (f"<a href='{html.escape(SAMPLE_URL)}'>See what last week's edition covered</a> · " if SAMPLE_URL else "")
            + "One email a week. Unsubscribe at any time. Factual summaries of public filings, not investment advice. "
            f"<a href='{site}/terms.html'>Terms</a> · <a href='{site}/privacy.html'>Privacy</a></p></div>")


def topline(data: str, often: str, place: str) -> str:
    """最上部の1行。スマホでは幅が足りず途中で切れるので、短い方（データの日付。無ければ更新の頻度）だけを出す。"""
    return f"<span class='wide'>{often} · {place} · </span>{data}" if data else f"{often}<span class='wide'> · {place}</span>"


def redirect(url: str, name: str) -> str:
    """名前をまとめたために無くなったページから、移動先へ送るだけのページ。検索結果には移動先だけを出す。"""
    u, n = html.escape(url), html.escape(name)
    return ("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{n} | Japan Ownership Ledger</title><meta name='robots' content='noindex,follow'><link rel='canonical' href='{u}'>"
            f"<meta http-equiv='refresh' content='0;url={u}'></head><body><h1>{n}</h1><p>This page has moved to <a href='{u}'>{n}</a>.</p></body></html>")


def page(site: str, path: str, title: str, desc: str, body: str, crumbs: list[tuple[str, str]] | None = None,
         hero: str = "", updated: str = "", h1: str | None = None, jsonld: list[dict] | None = None,
         og_type: str = "website", key: str = "", robots: str = "") -> str:
    """path はサイトルートからの相対パス（例 'company/1234.html'、トップは ''）。
    robots='noindex,follow' のページは閲覧はできるが検索結果には出さない（sitemap にも載せない）。"""
    t = html.escape(title)
    url = f"{site}/{path}"
    nav = "".join(f"<a href='{site}/{p}'>{label}</a>" for p, label in NAV)
    nav += f"<a href='{site}/search.html' aria-label='Search'>Search</a><a class='cta' href='{site}/#subscribe'>Subscribe</a>"
    edition = f"Data through {updated}" if updated else ""
    cr = ""
    if crumbs:
        cr = "<p class='crumbs'><a href='" + site + "/'>Home</a> / " + " / ".join(
            (f"<a href='{site}/{p}'>{html.escape(n)}</a>" if p is not None else html.escape(n)) for p, n in crumbs) + "</p>"
    head_h1 = "" if h1 == "" else f"<h1>{html.escape(h1 or title)}</h1>"
    upd = f" Data updated through {html.escape(updated)}." if updated else ""
    ld = list(jsonld or [])
    if crumbs:  # パンくずの構造化データ（検索結果にサイト内の位置が表示される）
        items = [{"@type": "ListItem", "position": 1, "name": "Home", "item": f"{site}/"}]
        for n, (p, name) in enumerate(crumbs, start=2):
            e = {"@type": "ListItem", "position": n, "name": name}
            if p is not None:
                e["item"] = f"{site}/{p}"
            elif n == len(crumbs) + 1:
                e["item"] = url
            items.append(e)
        ld.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items})
    ld_html = "".join("<script type='application/ld+json'>" + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + "</script>" for x in ld)
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"{VERIFY}<title>{t} | Japan Ownership Ledger</title><meta name='description' content='{html.escape(desc)}'>"
        + (f"<meta name='robots' content='{html.escape(robots)}'>" if robots else "") +
        f"<link rel='canonical' href='{html.escape(url)}'><link rel='icon' href=\"{FAVICON}\">"
        + (f"<link rel='alternate' hreflang='en' href='{html.escape(url)}'><link rel='alternate' hreflang='ja' href='{site}/{ALT_JA[path]}'>" if path in ALT_JA else "") +
        f"<link rel='alternate' type='application/rss+xml' title='Japan Ownership Ledger weekly' href='{site}/feed.xml'>"
        f"<meta property='og:type' content='{og_type}'><meta property='og:site_name' content='Japan Ownership Ledger'>"
        f"<meta property='og:title' content='{t}'><meta property='og:description' content='{html.escape(desc)}'><meta property='og:url' content='{html.escape(url)}'>"
        f"<meta property='og:image' content='{site}/og.png'><meta property='og:image:width' content='1200'><meta property='og:image:height' content='630'>"
        "<meta name='twitter:card' content='summary_large_image'><meta name='theme-color' content='#faf7f0'>"
        f"<style>{CSS}</style>{ld_html}{analytics_tag()}</head><body data-newest='{html.escape(updated)}' data-site='{html.escape(site)}'"
        + (f" data-k='{html.escape(key)}'" if key else "") + ">"
        + f"<div class='topline'><div class='wrap'><span>{topline(html.escape(edition), 'Updated every business day', 'Tokyo')}</span>"
        + lang_switch(site, "en", path, ALT_JA.get(path, "ja/")) + "</div></div>"
        + f"<header class='site'><div class='wrap mast'><a class='brand' href='{site}/'>{LOGO_SVG}<span><span class='name'>Japan Ownership Ledger</span>"
        "<span class='tag'>Japan's 5% shareholding filings, read in English</span></span></a>"
        f"<nav class='main' aria-label='Main'>{nav}</nav></div></header>"
        + ("" if path in ("start/", "") else  # トップはヒーロー内に入門ボタンがあるので帯は出さない
           f"<div class='newbar' id='newbar'><div class='wrap'><p><b>New to Japanese ownership filings?</b> "
           "The one rule behind every filing, how to read a line, and what a stake of a third or a half lets a holder do. "
           f"<a href='{site}/start/'>Start here, three minutes →</a></p>"
           "<button type='button' id='newbar-x' aria-label='Hide this note'>Hide</button></div></div>"
           "<script>try{if(localStorage.getItem('jol_started'))document.getElementById('newbar').style.display='none'}catch(e){}</script>")
        + f"{hero}<main><div class='wrap'>{cr}{head_h1}{body}</div></main>"
        "<footer class='site'><div class='wrap cols3'>"
        "<div><h4>Japan Ownership Ledger</h4><p>An independent English digest of large shareholding reports (the “5% rule”) filed with "
        "Japan's Financial Services Agency. Facts from public filings only. Not investment advice, and not a solicitation to buy or sell any security."
        f"{upd}</p><p>Source: EDINET (Financial Services Agency of Japan), used under the Public Data License 1.0. "
        "Translated, summarised and edited by Japan Ownership Ledger; this is not the original government data.</p></div>"
        f"<div><h4>Browse</h4><ul><li><a href='{site}/start/'>Start here: reading the ledger</a></li><li><a href='{site}/'>Latest filings</a></li>"
        f"<li><a href='{site}/developing.html'>Developing positions</a></li><li><a href='{site}/weeks.html'>Weekly archive</a></li>"
        f"<li><a href='{site}/activists/'>Activist tracker</a></li><li><a href='{site}/tender-offers.html'>Tender offers</a></li>"
        f"<li><a href='{site}/proposals.html'>Proposals to management</a></li><li><a href='{site}/companies.html'>All companies</a></li>"
        f"<li><a href='{site}/search.html'>Search</a></li>"
        f"<li><a href='{site}/filers.html'>All filers</a></li><li><a href='{site}/guide/'>Guides</a></li>"
        f"<li><a href='{site}/rankings/'>Annual rankings</a></li><li><a href='{site}/downloads.html'>Download data (CSV)</a></li></ul></div>"
        f"<div><h4>About</h4><ul><li><a href='{site}/about.html'>About &amp; methodology</a></li><li><a href='{site}/accuracy.html'>How accurate is this data?</a></li><li><a href='{site}/about.html#disclaimer'>Disclaimer</a></li>"
        f"<li><a href='{site}/terms.html'>Terms of Use</a></li><li><a href='{site}/privacy.html'>Privacy Policy</a></li>"
        f"<li><a href='{site}/check/'>Checking a Japanese company?</a></li><li><a href='{site}/questions.html'>Reader questions</a></li><li><a href='{site}/#subscribe'>Free weekly digest</a></li><li><a href='{site}/pro/'>Pro (in preparation)</a></li></ul></div>"
        "</div></footer>" + JS + "</body></html>")


# ---- 日本語版（主要ページのみ）。英語版と同じ紙面デザイン・同じJS（フォロー等）を使う ----
NAV_JA = [("ja/start/", "はじめての方へ"), ("ja/developing.html", "進行中の動き"), ("ja/#latest", "最新の届け出"),
          ("ja/questions.html", "読者の質問"), ("search.html", "会社・投資家を探す")]
EN_OF_JA = {v: k for k, v in ALT_JA.items()}


def page_ja(site: str, path: str, title: str, desc: str, body: str, hero: str = "", updated: str = "",
            h1: str | None = None, crumbs: list[tuple[str, str]] | None = None) -> str:
    t = html.escape(title)
    url = f"{site}/{path}"
    en = EN_OF_JA.get(path, "")
    nav = "".join(f"<a href='{site}/{p}'>{label}</a>" for p, label in NAV_JA) + f"<a class='cta' href='{site}/ja/#subscribe'>無料で購読</a>"
    cr = ""
    if crumbs:
        cr = f"<p class='crumbs'><a href='{site}/ja/'>トップ</a> / " + " / ".join(
            (f"<a href='{site}/{p}'>{html.escape(n)}</a>" if p is not None else html.escape(n)) for p, n in crumbs) + "</p>"
    head_h1 = "" if h1 == "" else f"<h1>{html.escape(h1 or title)}</h1>"
    return (
        "<!DOCTYPE html><html lang='ja'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"{VERIFY}<title>{t} | Japan Ownership Ledger</title><meta name='description' content='{html.escape(desc)}'>"
        f"<link rel='canonical' href='{html.escape(url)}'><link rel='icon' href=\"{FAVICON}\">"
        f"<link rel='alternate' hreflang='ja' href='{html.escape(url)}'><link rel='alternate' hreflang='en' href='{site}/{en}'>"
        f"<meta property='og:type' content='website'><meta property='og:site_name' content='Japan Ownership Ledger'><meta property='og:locale' content='ja_JP'>"
        f"<meta property='og:title' content='{t}'><meta property='og:description' content='{html.escape(desc)}'><meta property='og:url' content='{html.escape(url)}'>"
        f"<meta property='og:image' content='{site}/og.png'><meta name='twitter:card' content='summary_large_image'><meta name='theme-color' content='#faf7f0'>"
        f"<style>{CSS}{CSS_JA}</style>{analytics_tag()}</head><body class='ja' data-newest='{html.escape(updated)}' data-site='{html.escape(site)}'>"
        f"<div class='topline'><div class='wrap'><span>{topline(html.escape(updated) + ' までのデータ' if updated else '', '毎営業日更新', '東京')}</span>"
        + lang_switch(site, "ja", en, path) + "</div></div>"
        f"<header class='site'><div class='wrap mast'><a class='brand' href='{site}/ja/'>{LOGO_SVG}<span><span class='name'>Japan Ownership Ledger</span>"
        "<span class='tag'>日本の大株主の届け出を、毎日読み解く台帳</span></span></a>"
        f"<nav class='main' aria-label='メイン'>{nav}</nav></div></header>"
        + ("" if path in ("ja/start/", "ja/") else
           f"<div class='newbar' id='newbar'><div class='wrap'><p><b>はじめての方へ。</b>すべての届け出に共通するルール、1行の読み方、"
           f"「3分の1」「過半数」の株が持つ力を、3分で。 <a href='{site}/ja/start/'>読み方を見る →</a></p>"
           "<button type='button' id='newbar-x' aria-label='この案内を閉じる'>閉じる</button></div></div>"
           "<script>try{if(localStorage.getItem('jol_started'))document.getElementById('newbar').style.display='none'}catch(e){}</script>")
        + f"{hero}<main><div class='wrap'>{cr}{head_h1}{body}</div></main>"
        "<footer class='site'><div class='wrap cols3'>"
        "<div><h4>Japan Ownership Ledger</h4><p>金融庁のEDINETに提出された大量保有報告書（いわゆる5%ルール）を、毎営業日に読み取って整理する独立した台帳です。"
        "公開された届け出の事実のみを扱い、投資助言や特定の銘柄の売買の勧誘ではありません。</p>"
        "<p>出典：EDINET（金融庁）、公共データ利用規約（第1.0版）に基づき利用。Japan Ownership Ledger が加工・編集したもので、元の行政データそのものではありません。</p></div>"
        f"<div><h4>日本語で読む</h4><ul><li><a href='{site}/ja/start/'>はじめての方へ（3分でわかる読み方）</a></li><li><a href='{site}/ja/'>トップ</a></li>"
        f"<li><a href='{site}/ja/developing.html'>進行中の動き</a></li><li><a href='{site}/ja/questions.html'>読者の質問</a></li><li><a href='{site}/ja/accuracy.html'>データの正確さ</a></li></ul></div>"
        f"<div><h4>英語版（全ページ）</h4><ul><li><a href='{site}/companies.html'>会社一覧</a></li><li><a href='{site}/activists/'>アクティビスト一覧</a></li>"
        f"<li><a href='{site}/tender-offers.html'>公開買付（TOB）</a></li><li><a href='{site}/weeks.html'>週ごとの記録</a></li>"
        f"<li><a href='{site}/about.html'>集計方法・免責事項</a></li><li><a href='{site}/terms.html'>利用規約</a></li><li><a href='{site}/privacy.html'>プライバシーポリシー</a></li></ul></div>"
        "</div></footer>" + JS + "</body></html>")


CSS_JA = """
body.ja tr.fresh td.date::after{content:"前回の訪問以降";letter-spacing:.02em}body.ja button.follow{letter-spacing:.04em}
body.ja{font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Hiragino Kaku Gothic ProN","Yu Gothic UI","Yu Gothic","Meiryo","Noto Sans JP",sans-serif;
 font-size:16px;line-break:strict;overflow-wrap:anywhere;color:var(--ink)}
body.ja h1,body.ja h2,body.ja h3,body.ja .story h3,body.ja .subscribe h3,body.ja .ask h3,body.ja ol.brief li::before,body.ja .stat b{
 font-family:"Hiragino Mincho ProN","Yu Mincho","YuMincho","Noto Serif JP",var(--serif);font-weight:600}
body.ja h1{font-weight:700}body.ja .lead{font-size:18px}body.ja ol.brief li{font-size:16.5px}body.ja ol.brief .why{font-style:normal}
body.ja .hero.front h1 span{display:inline-block}body.ja .lead{line-height:1.75}body.ja p,body.ja li{line-height:1.85}body.ja h1{line-height:1.3;letter-spacing:.01em}
body.ja .kicker,body.ja nav.main{letter-spacing:.06em}body.ja ol.brief li{line-height:1.7}
"""
