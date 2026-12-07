# Davin Daily Briefs

**Language:** [![中文](https://img.shields.io/badge/%E4%B8%AD%E6%96%87-%E4%B8%AD%E6%96%87%E7%89%88-blue?style=flat-square)](README.md) [![English](https://img.shields.io/badge/English-English-blue?style=flat-square)](README.en.md)

每日自動彙整的技術與商業摘要，以靜態網站形式呈現，可安裝成 App、可離線閱讀。

[![Daily Briefs](https://github.com/TeWei02/Davin-daily-briefs/actions/workflows/daily-briefs.yml/badge.svg)](https://github.com/TeWei02/Davin-daily-briefs/actions/workflows/daily-briefs.yml)
[![Deploy to GitHub Pages](https://github.com/TeWei02/Davin-daily-briefs/actions/workflows/pages.yml/badge.svg)](https://github.com/TeWei02/Davin-daily-briefs/actions/workflows/pages.yml)
[![GitHub last commit](https://img.shields.io/github/last-commit/TeWei02/Davin-daily-briefs)](https://github.com/TeWei02/Davin-daily-briefs/commits/main)
[![GitHub](https://img.shields.io/github/license/TeWei02/Davin-daily-briefs)](LICENSE)

**線上閱讀：** <https://tewei02.github.io/Davin-daily-briefs/>

## 內容

摘要由 [`.github/scripts/generate_briefs.py`](.github/scripts/generate_briefs.py) 產生，依日期存放於 `YYYY/MM/YYYY-MM-DD.md`，例如 `2026/12/2026-12-07.md`。

每份摘要分為「技術」與「商業」兩個段落，內容來自下列公開 RSS 來源，單一來源失敗不影響其他來源：

| 來源 | 語言 | 歸類 |
|---|---|---|
| Hacker News | EN | 技術 |
| Ars Technica | EN | 技術 |
| The Verge | EN | 技術 |
| TechCrunch | EN | 商業 |
| INSIDE | ZH-TW | 商業 |

重複條目（相同連結）會自動去重，每個段落最多保留 8 則。

## 自動化流程

| 工作流 | 觸發 | 作用 |
|---|---|---|
| [`daily-briefs.yml`](.github/workflows/daily-briefs.yml) | 每天 09:07（UTC+8），或手動 | 抓取來源 → 產生當日摘要 → 重建 `archive.json` → 自動提交 |
| [`pages.yml`](.github/workflows/pages.yml) | push 到 `main`，或手動 | 組裝 `_site/` 並部署到 GitHub Pages |

`archive.json` 是首頁歸檔清單的資料來源，由腳本掃描所有 `YYYY/MM/*.md` 自動重建。

### 手動補摘要

若想在非排定時間補跑，或手動新增 `YYYY/MM/YYYY-MM-DD.md` 後重建首頁索引：

1. 進入 [Actions → Daily Briefs](https://github.com/TeWei02/Davin-daily-briefs/actions/workflows/daily-briefs.yml)
2. 點右上角 **Run workflow**
3. 只重建索引（不動內容）可於本地執行：`python3 .github/scripts/generate_briefs.py --index-only`

## 瀏覽

- **線上**：<https://tewei02.github.io/Davin-daily-briefs/>，可加入主畫面離線閱讀
- **閱讀單篇**：`read.html?d=YYYY-MM-DD`
- **直接讀原始檔**：目錄下的 Markdown 檔案

## 本機開發

只依賴 Python 標準庫，無需安裝任何套件：

```bash
python3 .github/scripts/generate_briefs.py              # 產生今日摘要
python3 .github/scripts/generate_briefs.py --date 2026-12-01
python3 .github/scripts/generate_briefs.py --index-only # 只重建索引
```

## 授權

[MIT](LICENSE)
