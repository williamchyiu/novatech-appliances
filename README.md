# 智匯電器 NovaTech Appliances

以 **Django 5.2 LTS（MVT 架構）+ PostgreSQL + Bootstrap 5** 建構的香港商業旗艦級電器網店及售後服務管理系統，整合真實電器產品目錄 ETL 清洗匯入、多維度主→子分類聯動篩選、962 份 PDF 說明書下載、電子產品保養登記、維修查詢 CRUD（附 Gmail SMTP 即時通知）及後台 RBAC 角色群組權限管理。

---

## 核心亮點

- **962 款電器產品目錄（6 大 NovaTech 自家系列）**：涵蓋三大主分類（家居電器、資訊科技產品、個人護理）與 10 個子分類，透過 ETL 腳本統一歸類為 `NovaTech Vision`、`NovaTech Wash`、`NovaTech Fresh`、`NovaTech Pro`、`NovaTech Office` 及 `NovaTech Care` 自家系列（支援環境變數 `BRAND_MODE=original` 一鍵切換還原原始品牌），已配對 959 張產品實拍相片與 **962 / 962 份 PDF 說明書**。
- **V5 商業旗艦級滿版 UI 與品牌視覺**：
  - 原創幾何 SVG 品牌標誌（`logo.svg`／`favicon.svg`），採淺灰公告欄（`#F3F4F6`）× 曜石黑導覽列（`#111827`）× 活力琥珀橙（`#F97316`）高對比配色，配全站即時搜尋框與當前頁面底線指示。
  - 首頁採 100% 滿版色帶佈局、固定高度（480px）防跳動 3 頁走馬燈重點海報、7 格分色圓形快捷入口列、跨分類多樣性輪詢的「限時特價」與「最新上架」專區，以及會員留客橫幅。
  - 全站支援響應式設計（RWD）與 `django.contrib.humanize` 千分位價錢格式（如 `HK$10,980`）。
- **全站 5 頁「主分類 → 子分類 → 產品系列」三層雙向聯動與必填標示**：產品目錄、特價專區、說明書下載、網上保養登記及網上維修查詢均支援三層正向收窄與反向自動同步（維修查詢揀選已登記保養單更會自動帶出對應產品）；全站 5 張互動表單皆標示紅色 `*` 必填提示。
- **網上電子保養登記**：登入會員可先按主分類／子分類／產品系列雙向快篩定位產品型號，再登記機身編號（`serial_no`）、購買日期、銷售商與發票號碼，內建不分大小寫的防重複驗證，避免 500 錯誤。
- **維修查詢完整 CRUD、Gmail SMTP 通知與越權防護**：提交維修單時支援三層快篩及關聯本人已登記之電子保養紀錄，並即時透過 Gmail SMTP（TLS 587）寄出確認電郵；會員可修改或透過確認彈窗（POST only）軟取消「待處理」維修單，後端嚴格執行擁有權驗證（`get_object_or_404(..., member=member)`），防止跨會員越權存取。
- **後台 RBAC 角色群組權限與管理體驗優化**：提供 `python manage.py init_groups` 指令初始化 `Customer`、`General Staff` 及 `Senior Staff` 三組角色權限，新註冊會員自動歸入 `Customer` 群組；`UserAdmin` 內嵌 `MemberInline` 一頁管理帳號與會員資料、`MemberAdmin` 過濾重複帳號並自動預填唯一 `NTxxxxxxxx` 會員編號；導覽列嚴格以 `{% if user.is_staff %}` 隱藏後台連結。
- **港九新界 3 區維修中心**：獨立維護香港島（灣仔）、九龍（旺角）及新界（沙田）維修中心地址、電話、營業時間與地圖嵌入。
- **完整自動化測試覆蓋**：內建 **10 項**端對端功能、資料完整性與安全測試（公開頁零死 Link、匿名 302 攔截、Staff/普通會員 Admin 連結隱藏、保養防重複、維修電郵發送、跨會員越權 404 防護、價格與分類驗證、保養關聯、RBAC 群組與必填標示），100% PASS。

---

## 技術棧

| 層級 | 技術與版本 | 用途說明 |
| :--- | :--- | :--- |
| **程式語言** | Python 3.14 (`pyenv` + `virtualenvwrapper`) | 雙層隔離開發環境 |
| **後端框架** | Django 5.2 LTS (`>=5.2.8,<5.3`) | 標準 MVT 架構、Auth / RBAC Groups、ORM、Admin、CSRF 防護 |
| **資料庫** | PostgreSQL + 原生 `psycopg2` | 關聯式資料持久化（獨立 `novatech_ai` Schema，共 15 張資料表） |
| **前端介面** | Django Templates + Bootstrap 5 + Bootstrap Icons 1.11 | V5 滿版商業旗艦 RWD 介面、Carousel、Modal 與聯動篩選 JS |
| **數值格式化** | `django.contrib.humanize` | 全站價錢與數量千分位逗號顯示（`\|intcomma:False`） |
| **電郵通知** | Django Email (`smtp.gmail.com:587` TLS) | 維修單提交即時寄出確認電郵（測試環境自動切換 `locmem`） |
| **資料處理 (ETL)** | `pandas`、`openpyxl`、`xlrd`、`Pillow` | Excel 格式自動偵測、白牌清洗、媒體配對匯入與 CSV 匯出 |
| **環境設定** | `python-dotenv` | 透過 `.env` 安全管理 `SECRET_KEY`、資料庫連線與 SMTP 憑證 |

---

## 專案目錄結構

```text
Novatech/
├── appliances/                  # 核心 Django 應用程式
│   ├── management/commands/
│   │   ├── init_groups.py       # 初始化 RBAC 3 大群組（Customer / General Staff / Senior Staff）
│   │   └── sync_manuals.py      # 自動掃描 media/manuals/ 並批次綁定 962 份 PDF 說明書
│   ├── migrations/              # 資料庫遷移檔（0001, 0002, 0003）
│   ├── admin.py                 # 5 個核心 Model + UserAdmin 內嵌 MemberInline、防重複篩選與行內快速編輯
│   ├── choices.py               # MainCategory / SubCategory / RepairStatus / ServiceRegion 枚舉
│   ├── forms.py                 # 會員註冊（自動歸入 Customer）、保養查重、維修關聯表單
│   ├── models.py                # Member, Product, WarrantyRecord, RepairRecord, ServiceCenter
│   ├── tests.py                 # 自動化功能、資料驗證與安全測試套件（10 項測試）
│   ├── urls.py                  # 應用層路由設定（app_name = 'appliances'）
│   └── views.py                 # 首頁輪詢選品、聯動目錄篩選、會員中心與售後 CRUD 視圖
├── docs/                        # UML 技術文件與網站實機截圖
│   ├── images/                  # 網站全頁實機截圖（home/products/dashboard 等）與高清 UML 圖
│   ├── architecture.md          # 系統架構與 ETL 資料流
│   ├── class_diagram.md         # UML 類別圖與資料庫 ER 圖
│   ├── sequence_diagrams.md     # 3 大核心商業流程循序圖
│   └── use_case_diagram.md      # 角色權限（RBAC）與使用案例圖
├── media/                       # 產品實拍相片 (products/) 與說明書 PDF (manuals/)（已忽略上傳）
├── novatech_site/               # Django 專案主設定
│   ├── settings.py              # PostgreSQL、Humanize、Gmail SMTP、時區與語系設定
│   └── urls.py                  # 根路由（Admin、Auth、Appliances、Media）
├── scripts/
│   ├── data_pipeline.py         # 產品目錄 ETL 白牌清洗、媒體配對、匯入、種子資料與 CSV 匯出
│   └── output/
│       └── cleaned_products.csv # 清理後匯出的乾淨產品清單
├── static/
│   ├── css/custom.css           # V5 滿版色帶、曜石黑／琥珀橙主題與 RWD 樣式
│   └── images/                  # logo.svg、favicon.svg、product-placeholder.svg
├── templates/
│   ├── base.html                # 淺灰公告欄、曜石黑導覽列、全站搜尋框與頁尾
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
| [UML 類別圖與 ER 圖](docs/class_diagram.md) | 5 個核心資料表與 Django `User`/`Group` 的欄位、`choices` 枚舉、`PROTECT`/`SET_NULL` 關聯與商業邏輯屬性 |
| [UML 使用案例圖](docs/use_case_diagram.md) | 訪客、`Customer`、`General Staff` 與 `Senior Staff` 之功能範圍與 RBAC 安全權限矩陣 |
| [核心業務循序圖](docs/sequence_diagrams.md) | 涵蓋網上保養登記（含分類快篩）、維修查詢 CRUD 與越權防護、產品目錄／說明書聯動篩選三大流程 |
| [系統架構與 ETL 資料流](docs/architecture.md) | Django 5.2 MVT 分層架構、PostgreSQL 隔離設計及 `data_pipeline.py`／`sync_manuals` 同步流程 |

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

編輯 `.env`，填入本機 PostgreSQL 連線資訊、隨機 `SECRET_KEY`、Gmail SMTP 應用程式密碼（選填，未設則預設 Console Backend）及開發種子密碼 `SEED_MEMBER_PASSWORD`。

### 3. 執行資料庫遷移、匯入產品資料與初始化群組／說明書

```bash
python manage.py check
python manage.py migrate

# 清理並匯入 電器產品目錄.xls（預設 NovaTech 自家 6 系列；加 BRAND_MODE=original 可保留原品牌）
python scripts/data_pipeline.py

# 初始化 RBAC 3 大角色群組（Customer / General Staff / Senior Staff）
python manage.py init_groups

# 若事後補放 PDF 至 media/manuals/，可單獨執行說明書自動綁定
python manage.py sync_manuals
```

### 4. 啟動開發伺服器與執行測試

```bash
# 執行自動化功能、資料驗證與安全測試（10 項測試）
python manage.py test -v 2

# 啟動本機開發伺服器
python manage.py runserver 127.0.0.1:8000
```

如需存取管理後台（`http://127.0.0.1:8000/admin/`），可建立超級管理員帳號：

```bash
python manage.py createsuperuser
```

---

## 網站畫面預覽

| 首頁滿版海報與快捷入口 | 產品目錄與三層聯動篩選 | 會員中心與售後服務管理 |
| :---: | :---: | :---: |
| ![首頁畫面預覽](docs/images/home.png) | ![產品目錄預覽](docs/images/products.png) | ![會員中心預覽](docs/images/dashboard.png) |

| 962 份 PDF 說明書下載 | 網上維修查詢與三層快篩 | Django Admin RBAC 與 MemberInline |
| :---: | :---: | :---: |
| ![說明書下載預覽](docs/images/manuals.png) | ![維修查詢預覽](docs/images/repair.png) | ![管理後台預覽](docs/images/admin_user_inline.png) |
