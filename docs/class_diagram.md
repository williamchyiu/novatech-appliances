# 類別圖與資料模型設計（Class Diagram & ER Diagram）

本文件根據 [appliances/models.py](../appliances/models.py) 及 [appliances/choices.py](../appliances/choices.py) 繪製「智匯電器 NovaTech Appliances」之 UML 類別圖與實體關聯圖（ER Diagram），完整呈現 5 個核心資料表與 Django 內建 `User`／`Group` 模型之間的關聯、欄位型別、枚舉約束及商業邏輯屬性。

---

## 1. UML 類別圖（Class Diagram）

```mermaid
classDiagram
    direction TB

    class User {
        <<Django Auth>>
        +BigAutoField id
        +CharField username
        +CharField first_name
        +CharField last_name
        +EmailField email
        +BooleanField is_staff
        +BooleanField is_active
        +ManyToManyField groups
        +get_full_name() str
    }

    class Group {
        <<Django Auth RBAC>>
        +AutoField id
        +CharField name "Customer / General Staff / Senior Staff"
        +ManyToManyField permissions
    }

    class Member {
        +BigAutoField id
        +OneToOneField user
        +CharField member_id "unique, default=generate_member_id()"
        +TextField address
        +CharField tel
        +DateTimeField created_at
        +__str__() str
    }

    class Product {
        +BigAutoField id
        +CharField main_category "MainCategory choices, db_index"
        +CharField sub_category "SubCategory choices, db_index"
        +CharField model_no "unique"
        +CharField name
        +CharField brand "NovaTech 6 大系列, db_index"
        +DecimalField price "MinValueValidator(0)"
        +DecimalField sale_price "nullable, MinValueValidator(0)"
        +BooleanField is_new "db_index"
        +BooleanField is_special_sale "db_index"
        +FileField manual "nullable, upload_to=manuals/"
        +ImageField photo "nullable, upload_to=products/"
        +CharField color
        +PositiveIntegerField warranty_months "nullable"
        +CharField origin
        +BooleanField in_stock
        +TextField features
        +DateTimeField created_at "db_index"
        +clean() void
        +display_price() Decimal
        +discount_percent() int
        +savings_amount() Decimal
        +has_photo() bool
        +has_manual() bool
        +feature_list() list~str~
        +__str__() str
    }

    class WarrantyRecord {
        +BigAutoField id
        +ForeignKey member
        +ForeignKey product
        +DateField purchase_date
        +CharField serial_no "unique"
        +CharField dealer_name
        +CharField invoice_no "db_index"
        +DateTimeField registered_at
        +__str__() str
    }

    class RepairRecord {
        +BigAutoField id
        +ForeignKey member
        +ForeignKey product
        +ForeignKey warranty "nullable, SET_NULL"
        +CharField contact_tel
        +CharField invoice_no "db_index"
        +TextField defect_description
        +CharField status "RepairStatus choices"
        +DateTimeField created_at
        +DateTimeField updated_at
        +is_pending() bool
        +__str__() str
    }

    class ServiceCenter {
        <<Standalone Table>>
        +BigAutoField id
        +CharField region "ServiceRegion: HK / Kowloon / NT"
        +CharField center_name
        +TextField address
        +CharField tel
        +EmailField email
        +CharField office_hour
        +URLField map_embed_url
        +__str__() str
    }

    User "0..*" -- "0..*" Group : RBAC 角色群組
    User "1" -- "1" Member : 系統帳號綁定 (CASCADE)
    Member "1" -- "0..*" WarrantyRecord : 登記保養 (CASCADE)
    Product "1" -- "0..*" WarrantyRecord : 被保養產品 (PROTECT)
    Member "1" -- "0..*" RepairRecord : 提交維修 (CASCADE)
    Product "1" -- "0..*" RepairRecord : 維修產品 (PROTECT)
    WarrantyRecord "0..1" -- "0..*" RepairRecord : 關聯保養紀錄 (SET_NULL)
```

---

## 2. 資料庫實體關聯圖（ER Diagram）

```mermaid
erDiagram
    AUTH_USER ||--|| APPLIANCES_MEMBER : "OneToOne (CASCADE)"
    APPLIANCES_MEMBER ||--o{ APPLIANCES_WARRANTYRECORD : "1 對多 (CASCADE)"
    APPLIANCES_PRODUCT ||--o{ APPLIANCES_WARRANTYRECORD : "1 對多 (PROTECT)"
    APPLIANCES_MEMBER ||--o{ APPLIANCES_REPAIRRECORD : "1 對多 (CASCADE)"
    APPLIANCES_PRODUCT ||--o{ APPLIANCES_REPAIRRECORD : "1 對多 (PROTECT)"
    APPLIANCES_WARRANTYRECORD |o--o{ APPLIANCES_REPAIRRECORD : "可選關聯 (SET_NULL)"

    AUTH_USER {
        bigint id PK
        varchar username UK
        varchar email
        boolean is_staff
    }

    APPLIANCES_MEMBER {
        bigint id PK
        bigint user_id FK, UK
        varchar member_id UK
        varchar tel
        text address
        timestamptz created_at
    }

    APPLIANCES_PRODUCT {
        bigint id PK
        varchar main_category
        varchar sub_category
        varchar model_no UK
        varchar name
        varchar brand
        decimal price
        decimal sale_price
        boolean is_new
        boolean is_special_sale
        varchar photo
        varchar manual
        boolean in_stock
        timestamptz created_at
    }

    APPLIANCES_WARRANTYRECORD {
        bigint id PK
        bigint member_id FK
        bigint product_id FK
        date purchase_date
        varchar serial_no UK
        varchar dealer_name
        varchar invoice_no
        timestamptz registered_at
    }

    APPLIANCES_REPAIRRECORD {
        bigint id PK
        bigint member_id FK
        bigint product_id FK
        bigint warranty_id FK
        varchar contact_tel
        varchar invoice_no
        text defect_description
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }

    APPLIANCES_SERVICECENTER {
        bigint id PK
        varchar region
        varchar center_name
        text address
        varchar tel
        varchar email
        varchar office_hour
        varchar map_embed_url
    }
```

---

## 3. 資料完整性與安全設計重點

- **強型別枚舉（`appliances/choices.py`）**：將主分類（`MainCategory`）、10 個子分類（`SubCategory`）、維修狀態（`RepairStatus`）與服務中心地區（`ServiceRegion`）統一以 `models.TextChoices` 集中管理。
- **價格與特價交叉驗證（`Product.clean()`）**：搭配 `MinValueValidator(0)`，嚴格攔截負數價錢、特價高於原價、或 `is_special_sale` 與 `sale_price` 狀態不一致的資料。
- **刪除保護與保養關聯策略**：
  - `WarrantyRecord` 與 `RepairRecord` 對 `Product` 採用 `on_delete=models.PROTECT`，防止誤刪已有售後紀錄的電器型號。
  - `RepairRecord.warranty` 採用可選外鍵 `on_delete=models.SET_NULL`，讓會員提交維修單時可直接關聯已登記的電子保養紀錄，即使保養紀錄日後移除亦不影響維修歷史。
- **唯一鍵與查詢索引**：
  - `Product.model_no`（SKU）確保產品目錄不重複匯入；`Product.created_at` 支援新品排序。
  - `WarrantyRecord.serial_no` 搭配 `WarrantyRegistrationForm.clean_serial_no()`（不分大小寫查重），杜絕重複登記保養。
  - `WarrantyRecord.invoice_no` 與 `RepairRecord.invoice_no` 皆設 `db_index=True` 加速售後查詢。
- **零磁碟 I/O 降級屬性**：`Product.has_photo` 與 `Product.has_manual` 直接依據資料庫欄位判斷，避免列表頁每次渲染觸發磁碟 I/O，缺圖時自動降級至預設佔位圖。
- **獨立資料表**：`ServiceCenter` 無外鍵依賴，獨立維護香港島（`HK`）、九龍（`Kowloon`）及新界（`NT`）三區維修中心資訊。
