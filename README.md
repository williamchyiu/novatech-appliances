# 智匯電器 NovaTech Appliances

以 **Django 5.2 LTS（MVT 架構）+ PostgreSQL + Bootstrap 5.3** 建構的香港商業旗艦級電器網店及售後服務管理系統，整合真實電器產品目錄 ETL 匯入、多維度產品搜尋篩選、電子產品保養登記與維修查詢 CRUD 追蹤。

---

## 核心亮點

- **962 款真實電器產品目錄**：完整保留 52 個國際知名品牌（Samsung、LG、Hitachi、Whirlpool、Dyson、Panasonic、Bosch 等），涵蓋三大主分類（家居電器、資訊科技產品、個人護理）與 10 個子分類。
- **高對比商業旗艦 UI**：
  - 品牌深藍公告欄（`#1E3A8A`）＋深午夜藍黑導覽列（`#0F172A`）配全站即時搜尋框與當前頁面高亮指示。
  - 首頁 3 頁自動輪播高對比重點海報（動態挑選折扣金額最高的皇牌特價型號）、7 格分色圓形快捷入口列（一眼區分「選購分類」、「特價專區」與「售後服務」）、白底 × 深色 HOT DEALS 視覺節奏，以及會員留客橫幅。
  - 全面支援響應式設計（RWD）與 `django.contrib.humanize` 千分位價錢格式（如 `HK$10,980`）。
- **網上電子保養登記**：登入會員可登記產品機身編號（`serial_no`）、購買日期、銷售商與發票號碼，內建不分大小寫的防重複驗證，避免 500 錯誤。
- **維修查詢完整 CRUD 與越權防護**：支援線上提交維修單並即時觸發電郵確認通知（Console Backend），會員可於會員中心修改或透過確認彈窗（POST only）取消「待處理」維修單；後端嚴格執行擁有權驗證（`get_object_or_404(..., member=member)`），防止跨會員越權存取。
- **港九新界 3 區維修中心**：獨立維護香港島（灣仔）、九龍（旺角）及新界（沙田）維修中心地址、電話、營業時間與地圖嵌入。
- **完整自動化測試覆蓋**：內建 7 項端對端功能與安全測試（公開頁零死 Link、匿名 302 攔截、Staff/普通會員 Admin 連結隱藏、保養防重複、維修電郵發送、跨會員越權 404 防護），100% PASS。

---

## 技術棧

| 層級 | 技術與版本 | 用途說明 |
| :--- | :--- | :--- |
| **程式語言** | Python 3.14 (`pyenv` + `virtualenvwrapper`) | 雙層隔離開發環境 |
| **後端框架** | Django 5.2 LTS (`>=5.2.8,<5.3`) | 標準 MVT 架構、Auth、ORM、Admin、CSRF 防護 |
| **資料庫** | PostgreSQL + 原生 `psycopg2` | 關聯式資料持久化（支援獨立 Schema 隔離） |
| **前端介面** | Django Templates + Bootstrap 5.3 + Bootstrap Icons 1.11 | 高對比商業旗艦 RWD 介面、Carousel 與 Modal |
| **數值格式化** | `django.contrib.humanize` | 全站價錢與數量千分位逗號顯示 |
| **資料處理 (ETL)** | `pandas`、`openpyxl`、`xlrd`、`Pillow` | Excel 格式自動偵測、資料清理、匯入與 CSV 匯出 |
| **環境設定** | `python-dotenv` | 透過 `.env` 安全管理 `SECRET_KEY` 與資料庫連線 |

---

## 專案目錄結構

```text
Novatech/
├── appliances/                  # 核心 Django 應用程式
│   ├── migrations/              # 資料庫遷移檔
│   ├── admin.py                 # 5 個核心 Model 後台註冊與篩選設定
│   ├── forms.py                 # 會員註冊、個人資料、保養查重、維修 CRUD 表單
│   ├── models.py                # Member, Product, WarrantyRecord, RepairRecord, ServiceCenter
│   ├── tests.py                 # 自動化功能與安全測試套件（7 項測試）
│   ├── urls.py                  # 應用層路由設定（app_name = 'appliances'）
│   └── views.py                 # 首頁、目錄搜尋篩選、會員中心與售後 CRUD 視圖
├── docs/                        # UML 與系統架構技術文件（Mermaid）
│   ├── images/                  # 網站畫面截圖預留資料夾
│   ├── architecture.md          # 系統架構與 ETL 資料流
│   ├── class_diagram.md         # UML 類別圖與資料庫 ER 圖
│   ├── sequence_diagrams.md     # 3 大核心商業流程循序圖
│   └── use_case_diagram.md      # 角色權限與使用案例圖
├── media/                       # 產品實拍相片與說明書上傳目錄
├── novatech_site/               # Django 專案主設定
│   ├── settings.py              # PostgreSQL、Humanize、Email、時區與語系設定
│   └── urls.py                  # 根路由（Admin、Auth、Appliances、Media）
├── scripts/
│   ├── data_pipeline.py         # 真實產品目錄 ETL 清理、匯入、種子資料與 CSV 匯出
│   └── output/
│       └── cleaned_products.csv # 清理後匯出的乾淨產品清單
├── static/
│   ├── css/custom.css           # 高對比商業旗艦樣式與 RWD 斷點微調
│   └── images/product-placeholder.svg
├── templates/
│   ├── base.html                # 公告欄、深色商業導覽列、全站搜尋框與頁尾
│   ├── appliances/              # 首頁、產品目錄、詳情、新品、特價、說明書、維修中心、會員與售後模板
│   └── registration/            # 會員登入與註冊模板
├── .env.example                 # 環境變數設定範本
├── manage.py
├── README.md
└── requirements.txt
```

---

## 技術文件快速索引（`docs/`）

所有圖表均採用 GitHub 原生支援的 **Mermaid** 語法撰寫，可直接於 GitHub 線上預覽：

| 文件 | 說明 |
| :--- | :--- |
| [UML 類別圖與 ER 圖](docs/class_diagram.md) | 5 個核心資料表與 Django `User` 的欄位、關聯、`PROTECT`/`CASCADE` 策略與商業邏輯屬性 |
| [UML 使用案例圖](docs/use_case_diagram.md) | 訪客、註冊會員與管理員（`is_staff`）之功能範圍與安全權限矩陣 |
| [核心業務循序圖](docs/sequence_diagrams.md) | 涵蓋網上保養登記、維修查詢 CRUD 與越權防護、產品目錄搜尋篩選三大流程 |
| [系統架構與 ETL 資料流](docs/architecture.md) | Django 5.2 MVT 分層架構、PostgreSQL 隔離設計及 `data_pipeline.py` 匯入流程 |

---

## 本機快速啟動指南

### 1. 建立獨立虛擬環境並安裝套件

```bash
# 使用 pyenv Python 建立獨立虛擬環境（以 virtualenvwrapper 為例）
mkvirtualenv -p ~/.pyenv/versions/3.14.10/bin/python novatech_ai

# 或使用 venv：
# ~/.pyenv/versions/3.14.10/bin/python -m venv ~/.virtualenvs/novatech_ai
# source ~/.virtualenvs/novatech_ai/bin/activate

pip install -r requirements.txt
```

### 2. 設定環境變數（`.env`）

```bash
cp .env.example .env
```

編輯 `.env`，填入本機 PostgreSQL 連線資訊、隨機 `SECRET_KEY` 及開發種子密碼 `SEED_MEMBER_PASSWORD`。

### 3. 執行資料庫遷移與匯入產品資料

```bash
python manage.py check
python manage.py migrate

# 清理並匯入 電器產品目錄.xls（同步產生 scripts/output/cleaned_products.csv 及種子資料）
python scripts/data_pipeline.py
```

### 4. 啟動開發伺服器與執行測試

```bash
# 執行自動化功能與安全測試
python manage.py test -v 2

# 啟動本機開發伺服器
python manage.py runserver 127.0.0.1:8000
```

如需存取管理後台（`http://127.0.0.1:8000/admin/`），可建立管理員帳號：

```bash
python manage.py createsuperuser
```

---

## 網站畫面預覽

> 可將實際截圖放入 `docs/images/` 目錄（對應下列檔名）即可自動於 GitHub 顯示預覽畫面。

| 首頁高對比海報與快捷入口 | 產品目錄與多維度篩選 | 會員中心與售後服務管理 |
| :---: | :---: | :---: |
| ![首頁畫面預覽](docs/images/home.png) | ![產品目錄預覽](docs/images/products.png) | ![會員中心預覽](docs/images/dashboard.png) |
