# 核心業務循序圖（Sequence Diagrams）

本文件以 UML 循序圖（Sequence Diagram）詳述「智匯電器 NovaTech Appliances」三個核心商業流程之請求處理、表單驗證、權限防護與資料庫互動細節，完全對應 [appliances/views.py](../appliances/views.py) 與 [appliances/forms.py](../appliances/forms.py) 之實際實作。

---

## 流程 1：會員網上保養登記流程（含主／子分類聯動快篩）

會員須先通過登入認證（`@login_required`），進入頁面後可透過前端「主分類 → 子分類」即時聯動快速收窄 962 款產品清單；提交表單時由 `WarrantyRegistrationForm` 執行不分大小寫的機身編號（`serial_no`）防重複驗證，避免資料庫唯一鍵衝突引致 500 錯誤。

```mermaid
sequenceDiagram
    autonumber
    actor Member as 註冊會員 (瀏覽器)
    participant View as warranty_register 視圖
    participant Form as WarrantyRegistrationForm
    participant DB as PostgreSQL (Product / WarrantyRecord)

    Member->>View: GET /warranty/register/
    alt 尚未登入
        View-->>Member: HTTP 302 導向 /accounts/login/?next=/warranty/register/
    else 已登入
        View->>View: _get_or_create_member(request.user)
        View->>DB: 查詢分類對照表與 962 款產品清單（json_script）
        DB-->>View: 回傳分類與產品資料
        View-->>Member: 回傳保養登記表單（含主→子分類快篩與 * 必填標示）
    end

    Member->>View: POST /warranty/register/（產品、購買日期、serial_no、銷售商、發票號）
    View->>Form: 驗證表單欄位與 clean_serial_no()
    Form->>DB: 查詢 serial_no__iexact 是否已存在

    alt 機身編號已重複
        DB-->>Form: 回傳已存在紀錄
        Form-->>View: 驗證失敗（附加「請勿重複提交」錯誤訊息）
        View-->>Member: HTTP 200 重新渲染表單並顯示紅字錯誤提示
    else 驗證通過
        DB-->>Form: 無重複紀錄
        Form-->>View: is_valid() == True
        View->>DB: 寫入 WarrantyRecord（綁定 member=request.user.member）
        DB-->>View: 儲存成功
        View-->>Member: 加入成功站內提示並 HTTP 302 導向 /member/dashboard/
    end
```

---

## 流程 2：維修查詢提交、電郵確認、進度追蹤及修改／軟取消（CRUD）

涵蓋建立維修單（可選擇關聯本人已登記的電子保養單）並透過 Gmail SMTP（或環境設定之 Email Backend）寄出確認信、於會員中心追蹤狀態，以及修改（Update）與軟取消（POST `status="Cancelled"`）時的**擁有權越權防護**與**狀態防呆**。

```mermaid
sequenceDiagram
    autonumber
    actor Member as 註冊會員 (瀏覽器)
    participant Inquiry as repair_inquiry 視圖
    participant Mail as Django Email Backend (Gmail SMTP)
    participant Manage as repair_edit / repair_cancel 視圖
    participant DB as PostgreSQL (WarrantyRecord / RepairRecord)

    Note over Member,DB: 階段 A：提交維修查詢與電郵確認
    Member->>Inquiry: GET /repair/inquiry/
    Inquiry->>DB: 查詢該會員名下的 WarrantyRecord（作可選關聯）
    Inquiry-->>Member: 渲染維修表單（含 * 必填標示與保養下拉選單）

    Member->>Inquiry: POST /repair/inquiry/（產品、可選保養單、電話、發票號、故障描述）
    Inquiry->>DB: 建立 RepairRecord（status="Pending", member=當前會員, warranty=可選）
    DB-->>Inquiry: 回傳新維修單號 (#pk)
    Inquiry->>Mail: send_mail() 發送維修查詢確認通知（含單號與故障摘要）
    Mail-->>Inquiry: 電郵派送完成（SMTP TLS 587 / 測試環境為 locmem）
    Inquiry-->>Member: HTTP 302 導向 /member/dashboard/ 顯示最新進度

    Note over Member,DB: 階段 B：修改或取消待處理維修單（含越權防護）
    Member->>Manage: GET/POST /repair/<pk>/edit/ 或 POST /repair/<pk>/cancel/
    Manage->>DB: get_object_or_404(RepairRecord, pk=pk, member=request.user.member)

    alt 非本人維修單或紀錄不存在
        DB-->>Manage: 查無符合擁有權條件之紀錄
        Manage-->>Member: HTTP 404 Not Found（阻斷越權存取）
    else 屬於本人但狀態非 Pending
        DB-->>Manage: 回傳紀錄（In Progress / Completed / Cancelled）
        Manage-->>Member: 顯示警告訊息並 HTTP 302 返回 /member/dashboard/
    else 屬於本人且狀態為 Pending
        DB-->>Manage: 回傳 Pending 維修單
        alt 修改申請 (repair_edit)
            Manage->>DB: 更新 contact_tel、invoice_no、defect_description（自動刷新 updated_at）
        else 軟取消申請 (repair_cancel, @require_POST)
            Manage->>DB: 更新 status = "Cancelled"（保留稽核紀錄）
        end
        DB-->>Manage: 更新完成
        Manage-->>Member: 顯示成功提示並 HTTP 302 返回 /member/dashboard/
    end
```

---

## 流程 3：產品目錄／特價專區／說明書搜尋、三層雙向聯動篩選與詳情查閱

訪客或會員可透過導覽列快速搜尋框或目錄／特價專區／說明書頁篩選表單，以「主分類 ↔ 子分類 ↔ 產品系列」三層雙向聯動（正向收窄、反向自動帶出所屬分類）組合關鍵字查詢 962 款電器產品，並查看規格或直接下載 PDF 說明書。

```mermaid
sequenceDiagram
    autonumber
    actor User as 訪客／會員 (瀏覽器)
    participant ListView as product_list / manual_list 視圖
    participant DetailView as product_detail 視圖
    participant DB as PostgreSQL (Product)

    User->>ListView: GET /products/?main_category=...&sub_category=...&brand=...&q=...&page=1
    ListView->>DB: 組合篩選條件與 Q 物件跨欄位搜尋（名稱／型號／系列／子分類／特色）
    DB-->>ListView: 回傳符合條件的 QuerySet（每頁 24 筆分頁）
    ListView->>DB: 產生主分類→子分類對照表（_get_category_sub_map）與系列清單
    DB-->>ListView: 回傳聯動篩選資料
    ListView-->>User: HTTP 200 渲染產品網格／說明書清單（價錢含千分位逗號與折扣標籤）

    User->>DetailView: 點擊產品卡片 → GET /products/<pk>/
    DetailView->>DB: get_object_or_404(Product, pk=pk)
    DetailView->>DB: 查詢同 sub_category 的 4 款推薦產品（排除自身）
    DB-->>DetailView: 回傳產品規格、特色列表、PDF 說明書連結與同類推薦
    DetailView-->>User: HTTP 200 渲染產品詳情頁（附保養登記／維修查詢／說明書下載入口）
```
