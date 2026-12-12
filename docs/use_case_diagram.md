# 使用案例圖（Use Case Diagram）

本文件描述「智匯電器 NovaTech Appliances」四類角色（**訪客**、**註冊會員 (`Customer`)**、**一般職員 (`General Staff`)**、**資深主管 (`Senior Staff`)**／**超級管理員**）於系統內的功能權限、核心互動流程與存取控制邊界。

---

## 1. UML 使用案例圖

```mermaid
flowchart LR
    Guest(["訪客 (Guest)"])
    Member(["註冊會員 (Customer)"])
    GeneralStaff(["一般職員 (General Staff)"])
    SeniorStaff(["資深主管 / Admin (Senior Staff)"])

    subgraph System["智匯電器 NovaTech Appliances 系統邊界"]
        direction TB

        subgraph Public["公開瀏覽模組"]
            UC_Home["瀏覽首頁滿版海報與精選產品"]
            UC_Catalog["瀏覽產品目錄／主→子分類聯動篩選／關鍵字搜尋"]
            UC_NewSale["瀏覽最新產品與特價專區"]
            UC_Detail["查閱產品詳情與規格"]
            UC_Manual["篩選並下載 962 份產品說明書 PDF"]
            UC_Center["查詢港九新界 3 區維修中心"]
            UC_About["瀏覽關於我們"]
        end

        subgraph Auth["會員認證與個人資料模組"]
            UC_Register["會員免費註冊 (必填 * 提示＋自動歸入 Customer)"]
            UC_Login["會員登入／登出 (POST CSRF)"]
            UC_Dashboard["檢視會員中心 (保養與維修清單)"]
            UC_Profile["修改個人資料"]
        end

        subgraph AfterSales["售後服務 CRUD 模組 (@login_required)"]
            UC_Warranty["網上產品保養登記 (分類聯動快篩＋防重複序號)"]
            UC_RepairCreate["提交維修查詢 (可關聯保養單＋Gmail SMTP 確認信)"]
            UC_RepairEdit["修改本人待處理維修單 (擁有權驗證)"]
            UC_RepairCancel["軟取消本人待處理維修單 (POST + 確認彈窗)"]
        end

        subgraph Backend["後台 RBAC 管理模組 (is_staff)"]
            UC_ViewBackend["檢視產品／會員／保養／維修中心紀錄"]
            UC_UpdateRepair["更新客戶維修單進度狀態"]
            UC_FullManage["新增／修改／刪除產品、服務中心、保養與維修單"]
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

    %% 註冊會員權限
    Member --> UC_Catalog
    Member --> UC_Manual
    Member --> UC_Login
    Member --> UC_Dashboard
    Member --> UC_Profile
    Member --> UC_Warranty
    Member --> UC_RepairCreate
    Member --> UC_RepairEdit
    Member --> UC_RepairCancel

    %% 一般職員權限
    GeneralStaff --> UC_Login
    GeneralStaff --> UC_ViewBackend
    GeneralStaff --> UC_UpdateRepair

    %% 資深主管 / Admin 權限
    SeniorStaff --> UC_Login
    SeniorStaff --> UC_ViewBackend
    SeniorStaff --> UC_UpdateRepair
    SeniorStaff --> UC_FullManage
```

---

## 2. 角色權限與安全紅線矩陣（RBAC）

透過 `python manage.py init_groups` 建立三個標準 Django `auth.Group` 角色群組：

| 功能模組 | 路由（URL） | 訪客 | 註冊會員 (`Customer`) | 一般職員 (`General Staff`) | 資深主管 (`Senior Staff`) | 安全防護機制 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 首頁與公開產品／說明書頁 | `/`, `/products/`, `/products/new/`, `/products/sales/`, `/products/<pk>/`, `/manuals/`, `/service-centers/`, `/about/` | 允許 | 允許 | 允許 | 允許 | 只讀查詢，缺圖自動降級佔位圖 |
| 會員註冊／登入 | `/accounts/register/`, `/accounts/login/` | 允許 | 導向會員中心 | 允許 | 允許 | Django Auth 密碼雜湊、`{% csrf_token %}`、必填 `*` 提示；註冊後自動加入 `Customer` 群組 |
| 會員中心與個人資料 | `/member/dashboard/`, `/member/profile/edit/` | 攔截 (302) | 允許 | 允許 | 允許 | `@login_required` 自動導向登入頁 |
| 產品保養登記 | `/warranty/register/` | 攔截 (302) | 允許 | 允許 | 允許 | `@login_required` + 主／子分類快篩 + `serial_no` 不分大小寫查重 |
| 維修查詢提交 | `/repair/inquiry/` | 攔截 (302) | 允許 | 允許 | 允許 | `@login_required` + 可選關聯保養單 + `send_mail` 電郵確認 |
| 修改／取消維修單 | `/repair/<pk>/edit/`, `/repair/<pk>/cancel/` | 攔截 (302) | 僅限本人 `Pending` 單 | 僅限本人 `Pending` 單 | 僅限本人 `Pending` 單 | `get_object_or_404(RepairRecord, pk=pk, member=member)` 防越權（404）；取消僅接受 `@require_POST` 並軟取消為 `Cancelled` |
| 管理後台 | `/admin/` | 隱藏連結 | 隱藏連結 | 檢視 5 表＋更新維修狀態（6 項權限） | 完整 CRUD 產品／中心／保養／維修＋檢視帳號（20 項權限） | 導覽列以 `{% if user.is_staff %}` 嚴格控制，禁止以 HTML 註解隱藏 |
