# 系統架構與資料流文件（System Architecture & ETL Data Flow）

本文件說明「智匯電器 NovaTech Appliances」的整體軟體架構、Django 5.2 MVT 分層設計、PostgreSQL 資料庫隔離策略，以及 `scripts/data_pipeline.py` 的真實產品目錄 ETL 匯入／匯出流程。

---

## 1. 系統總覽架構圖（Django MVT + PostgreSQL + Bootstrap 5）

```mermaid
flowchart TB
    subgraph Client["使用者端（瀏覽器 / RWD 裝置）"]
        Browser["桌面／平板／手機瀏覽器<br/>Bootstrap 5.3 + Bootstrap Icons 1.11<br/>Google Fonts (Inter + Noto Sans TC)"]
    end

    subgraph DjangoApp["Django 5.2 LTS 應用層（MVT 架構）"]
        URLs["路由分發層<br/>novatech_site/urls.py<br/>appliances/urls.py"]
        Middleware["中介層<br/>Security / Session / CSRF / Auth / Messages"]
        Views["視圖控制層 (Views)<br/>appliances/views.py<br/>公開目錄 / 會員中心 / 售後 CRUD"]
        Forms["表單驗證層 (Forms)<br/>appliances/forms.py<br/>註冊 / 保養查重 / 維修表單"]
        Templates["模板渲染層 (Templates)<br/>templates/base.html + 14 個頁面<br/>django.contrib.humanize 千分位格式"]
        Models["資料模型層 (ORM Models)<br/>appliances/models.py<br/>Member / Product / Warranty / Repair / ServiceCenter"]
        Admin["管理後台<br/>appliances/admin.py<br/>Django Admin (is_staff)"]
        Email["電郵通知模組<br/>django.core.mail (Console Backend)"]
    end

    subgraph Storage["資料與靜態資產層"]
        PG[("PostgreSQL 資料庫<br/>原生 psycopg2 驅動<br/>獨立 Schema: novatech_ai")]
        Media["媒體檔案目錄 (media/)<br/>產品實拍圖 (產品相/) 與說明書 PDF"]
        Static["靜態資源 (static/)<br/>custom.css / product-placeholder.svg"]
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
    Admin <-->|"後台資料管理"| PG
```

---

## 2. 真實產品目錄 ETL 資料流（`scripts/data_pipeline.py`）

專案透過獨立 ETL 腳本 [scripts/data_pipeline.py](../scripts/data_pipeline.py) 將原始 `電器產品目錄.xls` 自動偵測、清理、歸類後匯入 PostgreSQL，並同步產出乾淨 CSV 與測試種子資料。

```mermaid
flowchart LR
    Source["原始來源檔案<br/>電器產品目錄.xls<br/>(9 個工作表 / 962 筆 SKU)"]
    Detect["1. 格式自動偵測<br/>讀取檔案 Magic Bytes<br/>PK.. → openpyxl<br/>D0CF.. → xlrd<br/>HTML → read_html"]
    Extract["2. 多工作表讀取<br/>篩選 7 張產品工作表<br/>電視／洗衣機／雪櫃／電腦／<br/>打印機／風筒／鬚刨"]
    Transform["3. 資料清理與轉換<br/>去除多餘空白與隱藏字元<br/>解析售價與建議零售價<br/>自動判定特價與新品旗標<br/>對應 3 大主分類與子分類<br/>檢查實體相片存在性"]
    LoadPG[("4. 寫入 PostgreSQL<br/>transaction.atomic()<br/>Product.objects.update_or_create()<br/>(冪等匯入 962 款產品)")]
    Seed["5. 寫入種子資料<br/>3 間香港維修中心<br/>2 個測試會員 (member_a/b)<br/>保養與維修樣本紀錄"]
    ExportCSV["6. 匯出乾淨報表<br/>scripts/output/cleaned_products.csv<br/>(UTF-8 BOM / 963 行)"]

    Source --> Detect --> Extract --> Transform --> LoadPG
    LoadPG --> Seed
    LoadPG --> ExportCSV
```

---

## 3. 環境隔離與部署設計說明

- **Ubuntu 雙層 Python 環境**：
  - 上游引擎由 `pyenv` 管理（Python `3.14.10`，位於 `/home/william/.pyenv/versions/3.14.10/bin/python`）。
  - 下游套件由 `virtualenvwrapper` 獨立隔離至 `/home/william/.virtualenvs/novatech_ai`，不影響系統 Python 及其他本機專案。
- **資料庫與機密設定隔離**：
  - 所有資料庫連線參數、`SECRET_KEY`、`EMAIL_BACKEND` 及種子帳號密碼一律透過 `python-dotenv` 從 `.env` 讀取，專案內提供 `.env.example` 作為範本，絕不硬編碼機密資訊。
  - PostgreSQL 透過 `OPTIONS: {'options': '-c search_path=novatech_ai'}` 隔離於專屬 Schema，確保與同機其他資料庫物件零衝突。
- **自動化測試隔離**：
  - 執行 `python manage.py test` 時，設定檔自動切換至記憶體資料庫（`:memory:`）並以 Django `locmem` 電郵後端驗證 `mail.outbox`，確保測試快速且不污染正式資料表。
