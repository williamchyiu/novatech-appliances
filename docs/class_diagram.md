# 類別圖與資料模型設計（Class Diagram & ER Diagram）

本文件根據 [appliances/models.py](../appliances/models.py) 繪製「智匯電器 NovaTech Appliances」之 UML 類別圖與實體關聯圖（ER Diagram），完整呈現 5 個核心資料表與 Django 內建 `User` 模型之間的關聯、欄位型別及商業邏輯屬性。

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
        +get_full_name() str
    }

    class Member {
        +BigAutoField id
        +OneToOneField user
        +CharField member_id "unique"
        +TextField address
        +CharField tel
        +DateTimeField created_at
        +__str__() str
    }

    class Product {
        +BigAutoField id
        +CharField main_category "db_index"
        +CharField sub_category "db_index"
        +CharField model_no "unique"
        +CharField name
        +CharField brand "db_index"
        +DecimalField price
        +DecimalField sale_price "nullable"
        +BooleanField is_new "db_index"
        +BooleanField is_special_sale "db_index"
        +FileField manual "nullable"
        +ImageField photo "nullable"
        +CharField color
        +PositiveIntegerField warranty_months "nullable"
        +CharField origin
        +BooleanField in_stock
        +TextField features
        +display_price() Decimal
        +discount_percent() int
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
        +CharField invoice_no
        +DateTimeField registered_at
        +__str__() str
    }

    class RepairRecord {
        +BigAutoField id
        +ForeignKey member
        +ForeignKey product
        +CharField contact_tel
        +CharField invoice_no
        +TextField defect_description
        +CharField status "Pending / In Progress / Completed / Cancelled"
        +DateTimeField created_at
        +is_pending() bool
        +__str__() str
    }

    class ServiceCenter {
        <<Standalone Table>>
        +BigAutoField id
        +CharField region "HK / Kowloon / NT"
        +CharField center_name
        +TextField address
        +CharField tel
        +EmailField email
        +CharField office_hour
        +URLField map_embed_url
        +__str__() str
    }

    User "1" -- "1" Member : 系統帳號綁定 (CASCADE)
    Member "1" -- "0..*" WarrantyRecord : 登記保養 (CASCADE)
    Product "1" -- "0..*" WarrantyRecord : 被保養產品 (PROTECT)
    Member "1" -- "0..*" RepairRecord : 提交維修 (CASCADE)
    Product "1" -- "0..*" RepairRecord : 維修產品 (PROTECT)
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
        varchar contact_tel
        varchar invoice_no
        text defect_description
        varchar status
        timestamptz created_at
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

- **刪除保護策略（`on_delete=models.PROTECT`）**：`WarrantyRecord` 與 `RepairRecord` 對 `Product` 採用 `PROTECT`，防止誤刪已有保養或維修紀錄的電器型號。
- **唯一鍵防呆（Unique Constraints）**：
  - `Product.model_no`（SKU）確保產品目錄不重複匯入。
  - `WarrantyRecord.serial_no` 搭配 `WarrantyRegistrationForm.clean_serial_no()`（不分大小寫查重），杜絕同一機身編號重複登記保養。
  - `Member.member_id` 自動產生唯一會員編號（格式 `NT` + 8 碼大寫英數）。
- **優雅降級屬性**：`Product.has_photo` 與 `Product.has_manual` 會檢查媒體檔案實體是否存在，缺失時自動降級至預設佔位圖或提示狀態，避免網頁破圖或伺服器 500 錯誤。
- **獨立資料表**：`ServiceCenter` 無外鍵依賴，獨立維護香港島（`HK`）、九龍（`Kowloon`）及新界（`NT`）三區維修中心資訊。
