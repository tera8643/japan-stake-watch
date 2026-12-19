# Japan Stake Watch

Japan's large shareholding reports (the "5% rule" filings) in plain English.

- **Website:** https://tera8643.github.io/japan-stake-watch/ — a page per company and per filer, weekly archive, and a list of filers that say they may make proposals to management.
- **Free weekly email:** https://buttondown.com/japanstakewatch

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

# Japan Stake Watch（仮称）— 英語の5%ルール週報

EDINETの大量保有報告書・変更報告書を毎週自動取得し、英語の表にして配信する。
- 費用: EDINET API 無料 / GitHub Actions 無料枠 / Buttondown 100人まで無料（AI APIは不使用）
- 出典表示: PDL1.0に従い、出典と加工の旨を各号末尾に記載
- 実行: GitHub Actions
  - 土曜7:00 JST: 無料週報（MODE=weekly）
  - 平日7:00 JST: データ蓄積、PAID_ENABLED=1 なら有料読者に前日速報（email_type=premium、値は要確認）
  - 毎回: 英語サイト（会社別ページ・sitemap）を再生成して GitHub Pages に公開
- 安全装置: 対象0件・抽出成功率70%未満なら送信せず失敗終了（GitHubがオーナーへ通知）
- 設定（リポジトリ変数）: SEND_STATUS（draft→about_to_send）, PAID_ENABLED, SITE_URL, SIGNUP_URL

## 未検証（本番キーで最初に確認すること）
- CSV内の要素ID・項目名が想定どおりか（extract() は英語IDと日本語項目名の両方で探索）
- 保有割合の表記（0.0812形式か8.12形式か）
- 変更報告書の docTypeCode（350に含まれる想定）
- EDINETコードリスト（data/EdinetcodeDlInfo.csv）を置くと社名が英語表記になる

## テスト
python -m pytest -q tests
