# Japan Ownership Ledger

Japan's large shareholding reports (the "5% rule" filings) in plain English.

- **Website:** https://tera8643.github.io/japan-stake-watch/ — a page per company and per filer, updated every business day, a weekly archive, and a list of filers that say they may make proposals to management.
- **Free weekly email:** https://buttondown.com/JapanOwnershipLedger

## On the site
- [Activist investor tracker](https://tera8643.github.io/japan-stake-watch/activists/) — holdings of Oasis, Effissimo, Elliott, the Murakami-related funds, Dalton, 3D and others, from their 5% filings
- [Activist investors in Japan in 2026: the year in 5% filings](https://tera8643.github.io/japan-stake-watch/activists/2026.html) — new positions, the largest stakes built and exits, with a CSV you can quote
- [Tender offers in Japan](https://tera8643.github.io/japan-stake-watch/tender-offers.html) — every TOB filed on EDINET, with target, bidder and status
- [Japan's 5% rule explained](https://tera8643.github.io/japan-stake-watch/guide/japan-5-percent-rule.html) · [Japan's tender offer rules and the 30% threshold](https://tera8643.github.io/japan-stake-watch/guide/japan-tender-offer-rules.html) · [How to read a large shareholding report](https://tera8643.github.io/japan-stake-watch/guide/how-to-read-a-large-shareholding-report.html)
- [EDINET API: download large shareholding reports (Python)](https://tera8643.github.io/japan-stake-watch/guide/edinet-api-large-shareholding-reports.html) — the method this repository uses, with the element IDs and the mistakes to avoid
- [All companies](https://tera8643.github.io/japan-stake-watch/companies.html) · [Annual rankings](https://tera8643.github.io/japan-stake-watch/rankings/) · [Download the data (CSV)](https://tera8643.github.io/japan-stake-watch/downloads.html)

## What it does
Anyone who comes to hold more than 5% of a Japanese listed company must file a report on EDINET, the official disclosure system, and file again when the stake moves by 1 point or more. The filings are in Japanese and hard to scan.

This repository fetches every such filing from the official EDINET API, extracts the issuer, filer, holding ratio (joint total), previous ratio, stated purpose and the "important proposals" field from the structured data, maps names to official English names, and publishes a static site and a weekly digest.

- Runs entirely on GitHub Actions and GitHub Pages; no servers and no language model.
- Automatic quality checks: inconsistent filings are held back, and the issue is not sent if too many fail.
- Facts from public filings only; not investment advice.

## Run it yourself
```
pip install pytest && pytest -q tests
EDINET_API_KEY=... MODE=weekly python src/stakewatch.py   # needs a free EDINET API key
python src/sitegen.py data/filings docs
```

Source data: EDINET, Financial Services Agency of Japan, used under the Public Data License 1.0. The output is translated, summarised and edited and is not the original government data.

---

# Japan Ownership Ledger — 運用メモ（日本語）

EDINETの大量保有報告書・変更報告書を平日毎日自動取得し、英語のサイトに載せ、土曜に週報を配信する。
- 費用: EDINET API 無料 / GitHub Actions 無料枠 / Buttondown 100人まで無料（AI APIは不使用）
- 出典表示: PDL1.0に従い、出典と加工の旨を各号末尾に記載
- 実行: GitHub Actions
  - 土曜: 無料週報（MODE=weekly）。予定は7:00 JSTだが、GitHubの定時実行は毎日3〜5時間遅れるので、実際に届くのは11時前後
  - 平日: データ蓄積（同じく11時前後）、PAID_ENABLED=1 なら有料読者に前日速報（email_type=premium、値は要確認）
  - 毎回: 英語サイト（会社別ページ・sitemap）を再生成して GitHub Pages に公開
- 安全装置: 対象0件・抽出成功率70%未満なら送信せず失敗終了（GitHubがオーナーへ通知）
- 設定（リポジトリ変数）: SEND_STATUS（draft→about_to_send）, PAID_ENABLED, SITE_URL, SIGNUP_URL

## 放置運用の仕組み（2026-12-20〜）
- 通信の再試行: EDINET・Buttondownへの接続は混雑やタイムアウト時に最大4回まで待って再試行
- 二重送信防止: 送信結果を data/sent/<日付>-weekly.json に記録。再実行時は記録とButtondown上の同じ件名を確認し、送信済みなら送らない
- 見張り役（.github/workflows/watchdog.yml, src/watchdog.py）
  - 土曜 9:30/11:30/14:00/18:00 JST と毎日 8:15 JST に自動実行
  - 週報が未送信なら同じ号を再実行（最大4回、月曜0時まで）。それでも駄目なら Issue で通知
  - 失敗した実行は1回だけ自動再実行。3回続けて失敗したら Issue で通知
  - 無料枠: Buttondown登録者80人・95人、リポジトリ容量700MB、非公開化で Issue。定期実行が停止していたら再開
  - 解消した Issue は自動で閉じる（ラベル「自動監視」）
- 安全装置: 件数0・取得失敗が多い・普段（過去26週の中央値）の3割未満 → 一時障害として送らず再実行。抽出の不具合（範囲外の値・保留過多）→ 停止を記録し、再実行せず通知
- 検索流入: sitemap.xml（lastmod付き）、RSS（feed.xml）、更新ページを毎回 IndexNow（Bing等）へ通知

## テスト
python -m pytest -q tests
