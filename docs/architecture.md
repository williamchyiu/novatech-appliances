# 系統架構與資料流文件（System Architecture & ETL Data Flow）

本文件說明「智匯電器 NovaTech Appliances」的整體軟體架構、Django 5.2 MVT 分層設計、PostgreSQL 資料庫隔離策略，以及 [scripts/data_pipeline.py](../scripts/data_pipeline.py) 與管理指令的資料匯入與同步流程。

---

## 1. 系統總覽架構圖（Django MVT + PostgreSQL + Bootstrap 5）

```mermaid
flowchart TB
    subgraph Client["使用者端（瀏覽器 / RWD 裝置）"]
        Browser["桌面／平板／手機瀏覽器<br/>Bootstrap 5.3 + Bootstrap Icons 1.11<br/>Google Fonts (Inter + Noto Sans TC)<br/>主→子分類即時聯動 JS"]
    end

    subgraph DjangoApp["Django 5.2 LTS 應用層（MVT 架構）"]
        URLs["路由分發層<br/>novatech_site/urls.py<br/>appliances/urls.py"]
        Middleware["中介層<br/>Security / Session / CSRF / Auth / Messages"]
        Views["視圖控制層 (Views)<br/>appliances/views.py<br/>首頁跨分類輪詢 / 聯動目錄 / 會員中心 / 售後 CRUD"]
        Forms["表單驗證層 (Forms)<br/>appliances/forms.py<br/>註冊自動歸組 / 保養查重 / 維修關聯表單"]
        Templates["模板渲染層 (Templates)<br/>templates/base.html + 14 個頁面<br/>V5 滿版色帶 + humanize 千分位 + * 必填標示"]
        Models["資料模型層 (ORM Models)<br/>appliances/models.py & choices.py<br/>Member / Product / Warranty / Repair / ServiceCenter"]
        Admin["管理後台與 RBAC<br/>appliances/admin.py + init_groups<br/>Customer / General Staff / Senior Staff"]
        Email["電郵通知模組<br/>django.core.mail<br/>Gmail SMTP (TLS 587) / Console 切換"]
    end

    subgraph Storage["資料與靜態資產層"]
        PG[("PostgreSQL 資料庫<br/>原生 psycopg2 驅動<br/>獨立 Schema: novatech_ai (15 張表)")]
        Media["媒體檔案目錄 (media/)<br/>產品實拍圖 (products/ 959 張)<br/>說明書 PDF (manuals/ 962 份)"]
        Static["靜態資源 (static/)<br/>custom.css / logo.svg / favicon.svg<br/>product-placeholder.svg"]
    end

    Browser <-->|"HTTP / HTTPS 請求與 HTML 回應"| Middleware
    Middleware --> URLs
    URLs --> Views
    URLs --> Admin
    Views --> Forms
    Forms --> Models
    Views --> Models
    Views --> Templates
    Views --> Email
    Templates --> Static
    Templates --> Media
    Models <-->|"SQL 查詢與交易"| PG
    Admin <-->|"RBAC 後台管理"| PG
```

---

## 2. 真實產品目錄 ETL 與媒體同步流程

專案透過 [scripts/data_pipeline.py](../scripts/data_pipeline.py) 執行 Excel 清理、NovaTech 自家 6 大系列白牌化（可透過 `BRAND_MODE=original` 還原原品牌）、相片與 PDF 說明書自動配對，並提供 `init_groups` 與 `sync_manuals` 兩個 Django 管理指令。

```mermaid
flowchart LR
    Source["原始來源檔案<br/>電器產品目錄.xls<br/>(7 張產品工作表 / 962 筆 SKU)"]
    Detect["1. 格式自動偵測<br/>讀取檔案 Magic Bytes<br/>PK.. → openpyxl<br/>D0CF.. → xlrd<br/>HTML → read_html"]
    Transform["2. 清理與白牌轉換<br/>清除多餘空白與貨幣符號<br/>BRAND_MODE=novatech 清洗第三方品牌<br/>歸類為 6 大 NovaTech 自家系列<br/>自動判定特價與新品旗標"]
    MediaMatch["3. 媒體檔案配對<br/>掃描 media/products/ (959 張相片)<br/>掃描 media/manuals/ (962 份 PDF)<br/>或單獨執行 manage.py sync_manuals"]
    LoadPG[("4. 寫入 PostgreSQL<br/>transaction.atomic()<br/>Product.objects.update_or_create()<br/>(冪等匯入 962 款產品)")]
    Seed["5. 種子資料與 RBAC<br/>3 間香港維修中心<br/>示範會員、保養與維修紀錄<br/>manage.py init_groups (3 大群組)"]
    ExportCSV["6. 匯出乾淨報表<br/>scripts/output/cleaned_products.csv<br/>(UTF-8 BOM)"]

    Source --> Detect --> Transform --> MediaMatch --> LoadPG
    LoadPG --> Seed
    LoadPG --> ExportCSV
```

---

## 3. 環境隔離與部署設計說明

- **Ubuntu 雙層 Python 環境**：
  - 上游引擎由 `pyenv` 管理（Python `3.14.10`，位於 `/home/william/.pyenv/versions/3.14.10/bin/python`）。
  - 下游套件由 `virtualenvwrapper` 獨立隔離至 `/home/william/.virtualenvs/novatech_ai`，不影響系統 Python 及其他本機專案。
- **資料庫、媒體與機密設定隔離**：
  - 所有資料庫連線參數、`SECRET_KEY`、Gmail SMTP 應用程式密碼及種子帳號密碼一律透過 `python-dotenv` 從 `.env` 讀取，專案內僅保留 `.env.example` 作為範本，絕不硬編碼機密資訊。
  - PostgreSQL 透過 `OPTIONS: {'options': '-c search_path=novatech_ai'}` 隔離於專屬 Schema（共 15 張資料表），確保與同機其他資料庫物件零衝突。
  - `.gitignore` 已排除 `.env`、`.vscode/`、`media/products/`、`media/manuals/` 及 `電器產品目錄.xls`，保持 Git 儲存庫輕量與安全。
- **自動化測試隔離**：
  - 執行 `python manage.py test` 時，設定檔自動切換至 SQLite 記憶體資料庫（`:memory:`）並以 Django `locmem` 電郵後端驗證 `mail.outbox`，確保 10 項測試快速執行且不污染正式資料表或發出真實電郵。
