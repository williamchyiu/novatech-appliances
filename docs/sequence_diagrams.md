# 核心業務循序圖（Sequence Diagrams）

本文件以 UML 循序圖（Sequence Diagram）詳述「智匯電器 NovaTech Appliances」三個核心商業流程之請求處理、表單驗證、權限防護與資料庫互動細節，完全對應 `appliances/views.py` 與 `appliances/forms.py` 之實際實作。

---

## 流程 1：會員網上保養登記流程

會員須先通過登入認證（`@login_required`），提交產品保養表單時由 `WarrantyRegistrationForm` 執行不分大小寫的機身編號（`serial_no`）防重複驗證，避免資料庫唯一鍵衝突引致 500 錯誤。

```mermaid
sequenceDiagram
    autonumber
    actor Member as 註冊會員 (瀏覽器)
    participant View as warranty_register 視圖
    participant Form as WarrantyRegistrationForm
    participant DB as PostgreSQL (WarrantyRecord)

    Member->>View: GET /warranty/register/
    alt 尚未登入
        View-->>Member: HTTP 302 導向 /accounts/login/?next=/warranty/register/
    else 已登入
        View->>View: _get_or_create_member(request.user)
        View-->>Member: 回傳保養登記表單（含 CSRF Token）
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

> **備註**：目前保養登記完成後會即時寫入 PostgreSQL 並於會員中心顯示完整電子保養清單與站內成功提示；如未來需於保養登記時同步發送電郵通知，可複用 `repair_inquiry` 視圖的 `django.core.mail.send_mail` 模式擴充。

---

## 流程 2：維修查詢提交、電郵確認、進度追蹤及修改／取消（CRUD）

涵蓋建立維修單並觸發電郵通知、於會員中心追蹤狀態，以及修改（Update）與取消（POST Delete/Status Transition）時的**擁有權越權防護**與**狀態防呆**。

```mermaid
sequenceDiagram
    autonumber
    actor Member as 註冊會員 (瀏覽器)
    participant Inquiry as repair_inquiry 視圖
    participant Mail as Django Email Backend
    participant Manage as repair_edit / repair_cancel 視圖
    participant DB as PostgreSQL (RepairRecord)

    Note over Member,DB: 階段 A：提交維修查詢與電郵確認
    Member->>Inquiry: POST /repair/inquiry/（產品、電話、發票號、故障描述）
    Inquiry->>DB: 建立 RepairRecord（status="Pending", member=當前會員）
    DB-->>Inquiry: 回傳新維修單號 (#pk)
    Inquiry->>Mail: send_mail() 發送維修查詢確認通知（含單號與故障摘要）
    Mail-->>Inquiry: 電郵派送完成（開發環境為 Console Backend）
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
            Manage->>DB: 更新 contact_tel、invoice_no、defect_description
        else 取消申請 (repair_cancel, @require_POST)
            Manage->>DB: 更新 status = "Cancelled"
        end
        DB-->>Manage: 更新完成
        Manage-->>Member: 顯示成功提示並 HTTP 302 返回 /member/dashboard/
    end
```

---

## 流程 3：產品目錄搜尋、多維篩選與詳情查閱

訪客或會員可透過導覽列快速搜尋框或產品目錄篩選表單，組合「主分類」、「子分類」、「品牌」及「關鍵字」即時查詢 962 款電器產品，並進一步查看詳情與同類推薦。

```mermaid
sequenceDiagram
    autonumber
    actor User as 訪客／會員 (瀏覽器)
    participant ListView as product_list 視圖
    participant DetailView as product_detail 視圖
    participant DB as PostgreSQL (Product)

    User->>ListView: GET /products/?main_category=...&sub_category=...&brand=...&q=...&page=1
    ListView->>DB: 組合篩選條件與 Q 物件跨欄位搜尋（名稱／型號／品牌／子分類／特色）
    DB-->>ListView: 回傳符合條件的 QuerySet（每頁 24 筆分頁）
    ListView->>DB: 查詢目前主分類下可用的子分類與全部品牌清單
    DB-->>ListView: 回傳篩選下拉選項
    ListView-->>User: HTTP 200 渲染產品目錄網格（價錢含千分位逗號與折扣標籤）

    User->>DetailView: 點擊產品卡片 → GET /products/<pk>/
    DetailView->>DB: get_object_or_404(Product, pk=pk)
    DetailView->>DB: 查詢同 sub_category 的 4 款推薦產品（排除自身）
    DB-->>DetailView: 回傳產品規格、特色列表與同類推薦
    DetailView-->>User: HTTP 200 渲染產品詳情頁（附保養登記／維修查詢快捷入口）
```
