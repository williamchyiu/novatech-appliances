from datetime import date, datetime
import openpyxl
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from appliances.models import Member, Product, WarrantyRecord, RepairRecord


STATUS_MAP = {
    '待處理': RepairRecord.STATUS_PENDING,
    '檢查中': RepairRecord.STATUS_IN_PROGRESS,
    '維修中': RepairRecord.STATUS_IN_PROGRESS,
    '已完成': RepairRecord.STATUS_COMPLETED,
    '已取消': RepairRecord.STATUS_CANCELLED,
}

CATEGORY_MAP = {
    '家居電器': 'Home Appliance',
    '資訊科技': 'IT Product',
    '個人護理': 'Personal',
}


def parse_date(val):
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return datetime.strptime(str(val).strip(), '%Y-%m-%d').date()


def find_product(product_name, category=''):
    name_str = str(product_name or '').strip()
    brand_keyword = name_str.split()[0] if name_str else ''

    # 1. 優先按品牌或型號關鍵字匹配現有產品
    if brand_keyword:
        prod = Product.objects.filter(
            Q(brand__icontains=brand_keyword) | Q(name__icontains=brand_keyword)
        ).first()
        if prod:
            return prod

    # 2. 按主分類 fallback
    for zh_cat, en_cat in CATEGORY_MAP.items():
        if zh_cat in str(category or ''):
            prod = Product.objects.filter(main_category=en_cat).first()
            if prod:
                return prod

    # 3. 最後 fallback 至資料庫第一件產品
    prod = Product.objects.first()
    if not prod:
        raise CommandError('資料庫內未有任何 Product，請先匯入 962 款產品再執行此指令。')
    return prod


class Command(BaseCommand):
    help = '從 Excel (.xlsx) 匯入測試會員、保養登記與維修查詢紀錄'

    def add_arguments(self, parser):
        parser.add_argument('excel_path', type=str, help='客戶紀錄 .xlsx 檔案路徑')

    def handle(self, *args, **options):
        wb = openpyxl.load_workbook(options['excel_path'], data_only=True)

        # 1. 匯入 Members（同時建立 User + Member）
        ws_m = wb['Members']
        headers_m = [c.value for c in ws_m[1]]
        m_count = 0
        for row in ws_m.iter_rows(min_row=2, values_only=True):
            if not row or not row[1]:
                continue
            d = dict(zip(headers_m, row))
            user, _ = User.objects.update_or_create(
                username=str(d['username']).strip(),
                defaults={
                    'email': str(d.get('email') or '').strip(),
                    'first_name': str(d.get('full_name') or '').strip(),
                },
            )
            user.set_password(str(d['password']))
            user.save()

            Member.objects.update_or_create(
                user=user,
                defaults={
                    'member_id': str(d['member_id']).strip(),
                    'tel': str(d.get('phone') or '').strip(),
                    'address': str(d.get('address') or '').strip(),
                },
            )
            m_count += 1

        # 2. 匯入 Warranties
        ws_w = wb['Warranties']
        headers_w = [c.value for c in ws_w[1]]
        w_count = 0
        for row in ws_w.iter_rows(min_row=2, values_only=True):
            if not row or not row[1]:
                continue
            d = dict(zip(headers_w, row))
            member = Member.objects.get(user__username=str(d['username']).strip())
            product = find_product(d.get('product_name'), d.get('category'))
            WarrantyRecord.objects.update_or_create(
                serial_no=str(d['serial_no']).strip(),
                defaults={
                    'member': member,
                    'product': product,
                    'purchase_date': parse_date(d['purchase_date']),
                    'dealer_name': 'NovaTech Appliances',
                    'invoice_no': str(d['invoice_no']).strip(),
                },
            )
            w_count += 1

        # 3. 匯入 Repairs
        ws_r = wb['Repairs']
        headers_r = [c.value for c in ws_r[1]]
        r_count = 0
        for row in ws_r.iter_rows(min_row=2, values_only=True):
            if not row or not row[1]:
                continue
            d = dict(zip(headers_r, row))
            member = Member.objects.get(user__username=str(d['username']).strip())
            warranty = WarrantyRecord.objects.filter(
                serial_no=str(d.get('serial_no') or '').strip()
            ).first()
            product = warranty.product if warranty else find_product(d.get('product_name'))
            invoice_no = warranty.invoice_no if warranty else str(d['repair_id']).strip()
            status = STATUS_MAP.get(str(d.get('status') or '').strip(), RepairRecord.STATUS_PENDING)

            desc = str(d.get('issue_description') or '').strip()
            notes = str(d.get('staff_notes') or '').strip()
            full_desc = f"{desc}（備註：{notes}）" if notes else desc

            RepairRecord.objects.update_or_create(
                member=member,
                product=product,
                invoice_no=invoice_no,
                defaults={
                    'contact_tel': member.tel or '9000 0000',
                    'defect_description': full_desc,
                    'status': status,
                },
            )
            r_count += 1

        self.stdout.write(self.style.SUCCESS(
            f'匯入完成：{m_count} 位會員（User+Member）、{w_count} 筆保養紀錄、{r_count} 筆維修查詢'
        ))
