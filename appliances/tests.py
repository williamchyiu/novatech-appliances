import datetime
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .choices import MainCategory, SubCategory
from .models import Member, Product, RepairRecord, ServiceCenter, WarrantyRecord


class NovaTechAppliancesTests(TestCase):
    def setUp(self):
        self.test_pw = 'TestPass_NT_2026!'
        self.user_a = User.objects.create_user(
            username='test_member_a',
            email='a@example.com',
            password=self.test_pw,
            first_name='大文',
            last_name='陳',
        )
        self.member_a = Member.objects.create(
            user=self.user_a,
            member_id='NTTEST0001',
            tel='9111 2222',
            address='香港灣仔測試道 1 號',
        )

        self.user_b = User.objects.create_user(
            username='test_member_b',
            email='b@example.com',
            password=self.test_pw,
            first_name='小美',
            last_name='林',
        )
        self.member_b = Member.objects.create(
            user=self.user_b,
            member_id='NTTEST0002',
            tel='9333 4444',
            address='九龍旺角測試街 2 號',
        )

        self.staff_user = User.objects.create_user(
            username='test_staff',
            email='staff@example.com',
            password=self.test_pw,
            is_staff=True,
        )

        self.product_new = Product.objects.create(
            main_category='Home Appliance',
            sub_category='電視 TV',
            model_no='F614737',
            name='24LB7000PCA 24" FHD 全高清智能電視',
            brand='LG',
            price=Decimal('1780.00'),
            sale_price=None,
            is_new=True,
            is_special_sale=False,
        )
        self.product_sale = Product.objects.create(
            main_category='Personal',
            sub_category='風筒',
            model_no='P100996',
            name='Dyson Supersonic r 風筒 粉霧玫瑰',
            brand='DYSON',
            price=Decimal('3990.00'),
            sale_price=Decimal('2890.00'),
            is_new=False,
            is_special_sale=True,
        )

        ServiceCenter.objects.create(
            region='HK',
            center_name='港島維修中心',
            address='香港灣仔 108 號',
            tel='2528 3100',
            email='hk@novatech.hk',
            office_hour='10:00-19:00',
        )
        ServiceCenter.objects.create(
            region='Kowloon',
            center_name='九龍維修中心',
            address='九龍旺角 625 號',
            tel='2398 5200',
            email='kln@novatech.hk',
            office_hour='10:00-19:30',
        )
        ServiceCenter.objects.create(
            region='NT',
            center_name='新界維修中心',
            address='新界沙田 138 號',
            tel='2698 7300',
            email='nt@novatech.hk',
            office_hour='10:00-19:00',
        )

        self.repair_b = RepairRecord.objects.create(
            member=self.member_b,
            product=self.product_sale,
            contact_tel='9333 4444',
            invoice_no='INV-B-001',
            defect_description='熱風檔位異常',
            status=RepairRecord.STATUS_PENDING,
        )

    def test_public_pages_return_200(self):
        """1. 公開頁面零死 Link"""
        public_urls = [
            reverse('appliances:home'),
            reverse('appliances:about'),
            reverse('appliances:product_list'),
            reverse('appliances:product_detail', args=[self.product_new.pk]),
            reverse('appliances:product_new'),
            reverse('appliances:product_sales'),
            reverse('appliances:manual_list'),
            reverse('appliances:service_centers'),
            f"{reverse('appliances:service_centers')}?region=HK",
            f"{reverse('appliances:service_centers')}?region=Kowloon",
            f"{reverse('appliances:service_centers')}?region=NT",
        ]
        for url in public_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'URL {url} did not return 200')

    def test_product_filter_and_search(self):
        """產品目錄篩選與關鍵字搜尋"""
        resp = self.client.get(reverse('appliances:product_list'), {'main_category': 'Personal', 'q': 'Dyson'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Dyson Supersonic r 風筒 粉霧玫瑰')
        self.assertNotContains(resp, '24LB7000PCA')

    def test_protected_pages_redirect_anonymous_users(self):
        """2. 權限攔截：未登入存取會員與售後頁面全數回傳 302"""
        protected_urls = [
            reverse('appliances:warranty_register'),
            reverse('appliances:repair_inquiry'),
            reverse('appliances:member_dashboard'),
            reverse('appliances:profile_edit'),
        ]
        for url in protected_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, f'URL {url} should redirect anonymous user')
            self.assertIn('/accounts/login/', resp.url)

    def test_admin_link_hidden_for_regular_member_and_shown_for_staff(self):
        """3. Admin 連結隱藏：普通會員不見 /admin/，Staff 可見 /admin/"""
        self.client.login(username='test_member_a', password=self.test_pw)
        resp_member = self.client.get(reverse('appliances:home'))
        self.assertEqual(resp_member.status_code, 200)
        self.assertNotContains(resp_member, '/admin/')

        self.client.logout()
        self.client.login(username='test_staff', password=self.test_pw)
        resp_staff = self.client.get(reverse('appliances:home'))
        self.assertEqual(resp_staff.status_code, 200)
        self.assertContains(resp_staff, '/admin/')

    def test_warranty_registration_and_duplicate_serial_prevention(self):
        """4. 保養登記（Create）及重複 serial_no 表單攔截"""
        self.client.login(username='test_member_a', password=self.test_pw)
        payload = {
            'product': self.product_new.pk,
            'purchase_date': datetime.date(2026, 11, 1).isoformat(),
            'serial_no': 'SN-UNIQUE-9999',
            'dealer_name': '智匯電器旺角店',
            'invoice_no': 'INV-A-999',
        }
        resp = self.client.post(reverse('appliances:warranty_register'), data=payload)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(WarrantyRecord.objects.filter(serial_no='SN-UNIQUE-9999').exists())

        # 重複提交相同 serial_no 應被表單攔截回傳 200（含錯誤訊息），絕不報 500
        dup_resp = self.client.post(reverse('appliances:warranty_register'), data=payload)
        self.assertEqual(dup_resp.status_code, 200)
        self.assertEqual(WarrantyRecord.objects.filter(serial_no='SN-UNIQUE-9999').count(), 1)
        self.assertContains(dup_resp, '請勿重複提交')

    def test_repair_inquiry_creates_record_and_sends_email(self):
        """5. 維修查詢＋電郵（Create + Email）"""
        self.client.login(username='test_member_a', password=self.test_pw)
        payload = {
            'product': self.product_new.pk,
            'contact_tel': '9111 2222',
            'invoice_no': 'INV-A-888',
            'defect_description': '開機後畫面閃爍',
        }
        resp = self.client.post(reverse('appliances:repair_inquiry'), data=payload)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(
            RepairRecord.objects.filter(member=self.member_a, invoice_no='INV-A-888').exists()
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('維修查詢確認通知', mail.outbox[0].subject)

    def test_repair_ownership_security_and_self_update_cancel(self):
        """6. 越權防護（Update / Delete Security）與本人修改／取消"""
        # 會員 A 嘗試存取或取消會員 B 的維修單 -> 404
        self.client.login(username='test_member_a', password=self.test_pw)
        resp_edit_other = self.client.get(reverse('appliances:repair_edit', args=[self.repair_b.pk]))
        self.assertEqual(resp_edit_other.status_code, 404)

        resp_cancel_other = self.client.post(reverse('appliances:repair_cancel', args=[self.repair_b.pk]))
        self.assertEqual(resp_cancel_other.status_code, 404)
        self.repair_b.refresh_from_db()
        self.assertEqual(self.repair_b.status, RepairRecord.STATUS_PENDING)

        # 會員 B 本人修改與取消 Pending 維修單 -> 成功
        self.client.logout()
        self.client.login(username='test_member_b', password=self.test_pw)
        resp_edit_self = self.client.post(
            reverse('appliances:repair_edit', args=[self.repair_b.pk]),
            data={
                'contact_tel': '9555 6666',
                'invoice_no': 'INV-B-001-REV',
                'defect_description': '更新描述：熱風檔位無法切換',
            },
        )
        self.assertEqual(resp_edit_self.status_code, 302)
        self.repair_b.refresh_from_db()
        self.assertEqual(self.repair_b.contact_tel, '9555 6666')
        self.assertEqual(self.repair_b.invoice_no, 'INV-B-001-REV')

        # GET cancel 應被 @require_POST 拒絕 (405)
        resp_cancel_get = self.client.get(reverse('appliances:repair_cancel', args=[self.repair_b.pk]))
        self.assertEqual(resp_cancel_get.status_code, 405)

        # POST cancel 本人維修單 -> 狀態變為 Cancelled
        resp_cancel_self = self.client.post(reverse('appliances:repair_cancel', args=[self.repair_b.pk]))
        self.assertEqual(resp_cancel_self.status_code, 302)
        self.repair_b.refresh_from_db()
        self.assertEqual(self.repair_b.status, RepairRecord.STATUS_CANCELLED)

    def test_product_price_and_category_validation(self):
        """7. 產品價格、特價邏輯與子分類 choices 嚴格驗證"""
        # 7a. 特價高於原價 -> 攔截
        p_higher = Product(
            main_category=MainCategory.HOME_APPLIANCE,
            sub_category=SubCategory.TV,
            model_no='TEST-ERR-1',
            name='測試電視',
            price=Decimal('1000.00'),
            sale_price=Decimal('1200.00'),
            is_special_sale=True,
        )
        with self.assertRaises(ValidationError):
            p_higher.full_clean()

        # 7b. 勾選特價卻沒填 sale_price -> 攔截
        p_missing_sale = Product(
            main_category=MainCategory.HOME_APPLIANCE,
            sub_category=SubCategory.TV,
            model_no='TEST-ERR-2',
            name='測試電視 2',
            price=Decimal('1000.00'),
            sale_price=None,
            is_special_sale=True,
        )
        with self.assertRaises(ValidationError):
            p_missing_sale.full_clean()

        # 7c. 填了 sale_price 卻未勾選特價 -> 攔截
        p_unchecked = Product(
            main_category=MainCategory.HOME_APPLIANCE,
            sub_category=SubCategory.TV,
            model_no='TEST-ERR-3',
            name='測試電視 3',
            price=Decimal('1000.00'),
            sale_price=Decimal('800.00'),
            is_special_sale=False,
        )
        with self.assertRaises(ValidationError):
            p_unchecked.full_clean()

        # 7d. 負數價格或無效子分類 -> 攔截
        p_bad_sub = Product(
            main_category=MainCategory.HOME_APPLIANCE,
            sub_category='不存在的分類',
            model_no='TEST-ERR-4',
            name='測試電視 4',
            price=Decimal('-10.00'),
        )
        with self.assertRaises(ValidationError):
            p_bad_sub.full_clean()

    def test_repair_record_links_warranty_and_tracks_updated_at(self):
        """8. 維修單可關聯保養紀錄並記錄 updated_at"""
        warranty = WarrantyRecord.objects.create(
            member=self.member_a,
            product=self.product_new,
            purchase_date=datetime.date(2026, 11, 1),
            serial_no='SN-LINK-TEST-01',
            dealer_name='智匯電器旺角店',
            invoice_no='INV-LINK-01',
        )
        self.client.login(username='test_member_a', password=self.test_pw)
        resp = self.client.post(
            reverse('appliances:repair_inquiry'),
            data={
                'product': self.product_new.pk,
                'warranty': warranty.pk,
                'contact_tel': '9111 2222',
                'invoice_no': 'INV-LINK-01',
                'defect_description': '測試關聯保養維修單',
            },
        )
        self.assertEqual(resp.status_code, 302)
        repair = RepairRecord.objects.get(invoice_no='INV-LINK-01')
        self.assertEqual(repair.warranty_id, warranty.pk)
        self.assertIsNotNone(repair.updated_at)

    def test_init_groups_rbac_and_registration_required_indicators(self):
        """9. RBAC 群組初始化、新註冊會員自動歸入 Customer，以及註冊頁必填標記"""
        call_command('init_groups')
        customer_group = Group.objects.get(name='Customer')
        general_staff = Group.objects.get(name='General Staff')
        senior_staff = Group.objects.get(name='Senior Staff')

        self.assertEqual(customer_group.permissions.count(), 0)
        self.assertTrue(general_staff.permissions.filter(codename='change_repairrecord').exists())
        self.assertFalse(general_staff.permissions.filter(codename='delete_product').exists())
        self.assertTrue(senior_staff.permissions.filter(codename='delete_product').exists())

        # 既有的非職員會員應已被歸入 Customer 群組
        self.assertTrue(self.user_a.groups.filter(name='Customer').exists())

        # 註冊頁應顯示必填提示與星號標記
        reg_url = reverse('appliances:register')
        resp_get = self.client.get(reg_url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, '為必填欄位')
        self.assertContains(resp_get, 'aria-hidden="true">*</span>')

        # 透過註冊頁新建會員應自動加入 Customer 群組
        resp_post = self.client.post(
            reg_url,
            data={
                'username': 'new_customer_99',
                'last_name': '張',
                'first_name': '小明',
                'email': 'new99@example.com',
                'tel': '9888 7777',
                'address': '香港銅鑼灣軒尼詩道 10 號',
                'password1': self.test_pw,
                'password2': self.test_pw,
            },
        )
        self.assertEqual(resp_post.status_code, 302)
        new_user = User.objects.get(username='new_customer_99')
        self.assertTrue(new_user.groups.filter(name='Customer').exists())
        self.assertFalse(new_user.is_staff)

    def test_discounted_new_badge_dealers_and_repair_warranty_automatch(self):
        """10. 特價新品並存 NEW 標籤、授權經銷商清單、以及維修單自動匹配保養紀錄"""
        # Item 9: 同時是新品又特價的產品在新品頁應同時顯示折扣與 NEW 標籤
        discounted_new = Product.objects.create(
            main_category=MainCategory.HOME_APPLIANCE,
            sub_category=SubCategory.TV,
            model_no='F613456',
            name='NovaTech Vision 55" 4K 智能電視',
            brand='NovaTech Vision',
            price=Decimal('5000.00'),
            sale_price=Decimal('4000.00'),
            is_new=True,
            is_special_sale=True,
        )
        resp_new = self.client.get(reverse('appliances:product_new'))
        self.assertEqual(resp_new.status_code, 200)
        self.assertContains(resp_new, '-20%')
        self.assertContains(resp_new, 'nt-pill-new position-absolute top-0 end-0')
        # Item 10: 授權經銷商名單應出現於新品頁、關於我們及首頁
        self.assertContains(resp_new, '香港授權經銷商及指定代理商')
        self.assertContains(resp_new, '百老匯電器')
        resp_home = self.client.get(reverse('appliances:home'))
        self.assertContains(resp_home, '全港 6 大授權經銷商有售')

        # Item 11: 已為 F613456 登記保養後，申請維修帶 ?product=<id> 應自動預選該保養紀錄與發票號
        warranty = WarrantyRecord.objects.create(
            member=self.member_a,
            product=discounted_new,
            purchase_date=datetime.date(2026, 12, 1),
            serial_no='SN-F613456-001',
            dealer_name='百老匯電器',
            invoice_no='INV-F613456',
        )
        self.client.login(username='test_member_a', password=self.test_pw)
        resp_repair = self.client.get(
            f"{reverse('appliances:repair_inquiry')}?product={discounted_new.pk}"
        )
        self.assertEqual(resp_repair.status_code, 200)
        self.assertEqual(resp_repair.context['form'].initial.get('warranty'), warranty.pk)
        self.assertEqual(resp_repair.context['form'].initial.get('invoice_no'), 'INV-F613456')
        self.assertIn(str(discounted_new.pk), resp_repair.context['product_warranty_map'])

    def test_repair_inquiry_smtp_failure_gracefully_falls_back_to_console(self):
        """11. SMTP 斷網或被防火牆封鎖時，自動降級至 Console 輸出且不報 500"""
        self.client.login(username='test_member_a', password=self.test_pw)
        call_count = {'n': 0}

        def fake_send_mail(*args, **kwargs):
            call_count['n'] += 1
            if call_count['n'] == 1:
                raise OSError(101, 'Network is unreachable')
            return 1

        with patch('appliances.views.send_mail', side_effect=fake_send_mail) as mock_send:
            resp = self.client.post(
                reverse('appliances:repair_inquiry'),
                data={
                    'product': self.product_new.pk,
                    'contact_tel': '9111 2222',
                    'invoice_no': 'INV-FALLBACK-01',
                    'defect_description': '測試 SMTP 斷網優雅降級',
                },
            )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(RepairRecord.objects.filter(invoice_no='INV-FALLBACK-01').exists())
        self.assertEqual(mock_send.call_count, 2)
        self.assertIn('connection', mock_send.call_args_list[1].kwargs)

    def test_admin_user_single_role_group_select(self):
        """12. 後台 User 編輯頁改為單選角色群組下拉框，並可正確切換唯一群組"""
        call_command('init_groups')
        superuser = User.objects.create_superuser(
            username='test_super',
            email='super@example.com',
            password=self.test_pw,
        )
        self.client.login(username='test_super', password=self.test_pw)
        change_url = reverse('admin:auth_user_change', args=[self.user_a.pk])
        resp = self.client.get(change_url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'name="role_group"')
        self.assertNotContains(resp, 'name="groups"')

    def test_warranty_dealer_name_alias_normalization_and_free_input(self):
        """13. 保養登記銷售商支援 6 大經銷商別名自動校正，並保留自訂分店自由輸入"""
        self.client.login(username='test_member_a', password=self.test_pw)
        resp_alias = self.client.post(
            reverse('appliances:warranty_register'),
            data={
                'product': self.product_new.pk,
                'purchase_date': datetime.date(2026, 12, 10).isoformat(),
                'serial_no': 'SN-DEALER-ALIAS-1',
                'dealer_name': '  broadway ',
                'invoice_no': 'INV-ALIAS-01',
            },
        )
        self.assertEqual(resp_alias.status_code, 302)
        w1 = WarrantyRecord.objects.get(serial_no='SN-DEALER-ALIAS-1')
        self.assertEqual(w1.dealer_name, '百老匯電器（Broadway）')

        resp_custom = self.client.post(
            reverse('appliances:warranty_register'),
            data={
                'product': self.product_sale.pk,
                'purchase_date': datetime.date(2026, 12, 11).isoformat(),
                'serial_no': 'SN-DEALER-CUSTOM-2',
                'dealer_name': '百老匯電器（旺角分店）',
                'invoice_no': 'INV-CUSTOM-02',
            },
        )
        self.assertEqual(resp_custom.status_code, 302)
        w2 = WarrantyRecord.objects.get(serial_no='SN-DEALER-CUSTOM-2')
        self.assertEqual(w2.dealer_name, '百老匯電器（旺角分店）')
