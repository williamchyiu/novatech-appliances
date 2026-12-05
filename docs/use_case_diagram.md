# 使用案例圖（Use Case Diagram）

本文件描述「智匯電器 NovaTech Appliances」三類角色（**訪客**、**註冊會員**、**管理員**）於系統內的功能權限、核心互動流程及存取控制邊界。

---

## 1. UML 使用案例圖

```mermaid
flowchart LR
    Guest(["訪客 (Guest)"])
    Member(["註冊會員 (Member)"])
    Admin(["管理員 (Staff / Admin)"])

    subgraph System["智匯電器 NovaTech Appliances 系統邊界"]
        direction TB

        subgraph Public["公開瀏覽模組"]
            UC_Home["瀏覽首頁海報與焦點產品"]
            UC_Catalog["瀏覽產品目錄／分類篩選／關鍵字搜尋"]
            UC_NewSale["瀏覽最新產品與特價專區"]
            UC_Detail["查閱產品詳情與規格"]
            UC_Manual["搜尋與下載產品說明書"]
            UC_Center["查詢港九新界 3 區維修中心"]
            UC_About["瀏覽關於我們"]
        end

        subgraph Auth["會員認證與個人資料模組"]
            UC_Register["會員免費註冊 (同步建立 Member)"]
            UC_Login["會員登入／登出 (POST CSRF)"]
            UC_Dashboard["檢視會員中心 (保養與維修清單)"]
            UC_Profile["修改個人資料"]
        end

        subgraph AfterSales["售後服務 CRUD 模組 (@login_required)"]
            UC_Warranty["網上產品保養登記 (防重複序號)"]
            UC_RepairCreate["提交維修查詢 (觸發電郵通知)"]
            UC_RepairEdit["修改本人待處理維修單 (擁有權驗證)"]
            UC_RepairCancel["取消本人待處理維修單 (POST + 確認彈窗)"]
        end

        subgraph Backend["後台管理模組 (is_staff)"]
            UC_AdminPanel["進入 Django Admin 管理後台"]
            UC_ManageData["管理 5 大資料表與更新維修狀態"]
        end
    end

    %% 訪客權限
    Guest --> UC_Home
    Guest --> UC_Catalog
    Guest --> UC_NewSale
    Guest --> UC_Detail
    Guest --> UC_Manual
    Guest --> UC_Center
    Guest --> UC_About
    Guest --> UC_Register
    Guest --> UC_Login

    %% 註冊會員權限（繼承訪客公開瀏覽能力並解鎖會員與售後服務）
    Member --> UC_Catalog
    Member --> UC_Detail
    Member --> UC_Login
    Member --> UC_Dashboard
    Member --> UC_Profile
    Member --> UC_Warranty
    Member --> UC_RepairCreate
    Member --> UC_RepairEdit
    Member --> UC_RepairCancel

    %% 管理員權限
    Admin --> UC_Login
    Admin --> UC_AdminPanel
    Admin --> UC_ManageData
```

---

## 2. 角色權限與安全紅線矩陣

| 功能模組 | 路由（URL） | 訪客 | 註冊會員 | 管理員 (`is_staff`) | 安全防護機制 |
| :--- | :--- | :---: | :---: | :---: | :--- |
| 首頁與公開產品頁 | `/`, `/products/`, `/products/new/`, `/products/sales/`, `/products/<pk>/`, `/manuals/`, `/service-centers/`, `/about/` | 允許 | 允許 | 允許 | 只讀查詢，缺圖自動降級佔位圖 |
| 會員註冊／登入 | `/accounts/register/`, `/accounts/login/` | 允許 | 導向會員中心 | 允許 | Django Auth 密碼雜湊、`{% csrf_token %}` |
| 會員中心與個人資料 | `/member/dashboard/`, `/member/profile/edit/` | 攔截 (302) | 允許 | 允許 | `@login_required` 自動導向登入頁 |
| 產品保養登記 | `/warranty/register/` | 攔截 (302) | 允許 | 允許 | `@login_required` + 表單 `serial_no` 查重防 500 |
| 維修查詢提交 | `/repair/inquiry/` | 攔截 (302) | 允許 | 允許 | `@login_required` + `send_mail` 電郵確認 |
| 修改／取消維修單 | `/repair/<pk>/edit/`, `/repair/<pk>/cancel/` | 攔截 (302) | 僅限本人 `Pending` 單 | 僅限本人 `Pending` 單 | `get_object_or_404(RepairRecord, pk=pk, member=member)` 防越權（回傳 404）；取消僅接受 `@require_POST` |
| 管理後台 | `/admin/` | 隱藏連結 | 隱藏連結 | 顯示並允許 | 導覽列以 `{% if user.is_staff %}` 嚴格控制，禁止以 HTML 註解隱藏 |
