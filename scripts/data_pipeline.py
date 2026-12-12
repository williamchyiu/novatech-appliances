#!/usr/bin/env python
"""
智匯電器 NovaTech Appliances — 真實產品目錄 ETL 清理、匯入 PostgreSQL、種子資料與 CSV 匯出腳本。
自動偵測 電器產品目錄.xls 的真實底層格式（.xlsx / 舊版 .xls / HTML 表格）。
"""

import csv
import datetime
import os
import re
import sys
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'novatech_site.settings')

import django

django.setup()

import pandas as pd
from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction

from appliances.models import Member, Product, RepairRecord, ServiceCenter, WarrantyRecord

SHEET_CATEGORY_MAP = {
    '電視': ('Home Appliance', '電視 TV'),
    '洗衣機': ('Home Appliance', '洗衣機'),
    '雪櫃': ('Home Appliance', '雪櫃'),
    '電腦': ('IT Product', '電腦'),
    '打印機': ('IT Product', '打印機'),
    '風筒': ('Personal', '風筒'),
    '鬚刨': ('Personal', '鬚刨'),
}

NOVATECH_SERIES_MAP = {
    '電視': 'NovaTech Vision',
    '洗衣機': 'NovaTech Wash',
    '雪櫃': 'NovaTech Fresh',
    '電腦': 'NovaTech Pro',
    '打印機': 'NovaTech Office',
    '風筒': 'NovaTech Care',
    '鬚刨': 'NovaTech Care',
}

# 第三方品牌中英文清單（用於 BRAND_MODE=novatech 白牌清洗）
THIRD_PARTY_BRAND_PATTERNS = [
    r'MITSUBISHI\s+ELECTRIC', r'MITSUBISHI', r'三菱電機', r'三菱',
    r'MAXELL\s+IZUMI', r'MAXELL', r'IZUMI', r'麥克賽爾', r'泉製品',
    r'GERMAN\s*POOL', r'德國寶', r'DM\s+HOME', r'YA-?MAN',
    r'SAMSUNG', r'三星', r'LG', r'HITACHI', r'日立',
    r'WHIRLPOOL', r'惠而浦', r'PANASONIC', r'樂聲',
    r'TOSHIBA', r'東芝', r'DYSON', r'戴森',
    r'PHILIPS', r'飛利浦', r'BOSCH', r'博世',
    r'SIEMENS', r'西門子', r'SONY', r'索尼',
    r'TCL', r'HISENSE', r'海信', r'ELECTROLUX', r'伊萊克斯',
    r'MIELE', r'SHARP', r'聲寶', r'PHILCO', r'飛歌',
    r'BRANDT', r'白朗', r'ZANUSSI', r'金章',
    r'XIAOMI', r'小米', r'米家', r'ACERPURE', r'ACER', r'宏碁', r'宏基',
    r'ASUS', r'華碩', r'HP', r'惠普', r'LENOVO', r'聯想',
    r'MICROSOFT', r'微軟', r'BROTHER', r'CANON', r'佳能',
    r'EPSON', r'BRAUN', r'百靈', r'LAIFEN', r'徠芬',
    r'BABYLISS', r'DREAME', r'QUICO', r'STRYV', r'TEFAL',
    r'TESCOM', r'REFA', r'ILIVI', r'INNO3C', r'GEMINI',
    r'BACCHUS', r'CINETRON', r'DOMETIC', r'GALA', r'COMFEE', r'VESTEL',
]

_BRAND_REGEX = re.compile(
    r'(?<![A-Za-z0-9])(?:' + '|'.join(THIRD_PARTY_BRAND_PATTERNS) + r')(?![A-Za-z0-9])',
    re.IGNORECASE,
)


def strip_third_party_brands(text: str, extra_brand: str = '') -> str:
    """移除產品名稱或特色中的第三方品牌字眼，保留純規格與型號。"""
    if not text:
        return ''
    cleaned = _BRAND_REGEX.sub('', text)
    if extra_brand:
        cleaned = re.sub(
            r'(?<![A-Za-z0-9])' + re.escape(extra_brand) + r'(?![A-Za-z0-9])',
            '',
            cleaned,
            flags=re.IGNORECASE,
        )
    # 清理移除品牌後殘留的多餘空格與開頭孤立符號
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    cleaned = re.sub(r'^[\s\-/|·,，、:：]+', '', cleaned).strip()
    cleaned = re.sub(r'\(\s*\)', '', cleaned).strip()
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned


def detect_excel_engine(filepath: Path) -> str:
    """依檔案 Magic Bytes 自動判斷 Excel 格式。"""
    with open(filepath, 'rb') as f:
        header = f.read(16)
    if header.startswith(b'PK\x03\x04'):
        return 'openpyxl'
    if header.startswith(b'\xd0\xcf\x11\xe0'):
        return 'xlrd'
    if b'<html' in header.lower() or b'<table' in header.lower():
        return 'html'
    return 'openpyxl'


def clean_text(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ''
    text = str(val).replace('\xa0', ' ').replace('\u200b', '').strip()
    text = re.sub(r'\s+', ' ', text)
    if text.lower() in {'nan', 'none', 'nat', '-'}:
        return ''
    return text


def parse_price(val):
    """清理貨幣符號與千分位逗號，轉為 Decimal。"""
    raw = clean_text(val)
    if not raw:
        return None, False
    cleaned = re.sub(r'[^\d.]', '', raw)
    was_dirty = cleaned != raw
    if not cleaned:
        return None, True
    try:
        dec = Decimal(cleaned).quantize(Decimal('0.01'))
        if dec <= 0:
            return None, True
        return dec, was_dirty
    except (InvalidOperation, ValueError):
        return None, True


def parse_int(val):
    raw = clean_text(val)
    if not raw:
        return None
    m = re.search(r'\d+', raw)
    return int(m.group()) if m else None


def find_catalog_path() -> Path:
    candidates = [
        BASE_DIR / '電器產品目錄.xls',
        BASE_DIR / '電器產品目錄.xlsx',
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError('找不到 電器產品目錄.xls 或 電器產品目錄.xlsx')


def run_etl():
    catalog_path = find_catalog_path()
    engine = detect_excel_engine(catalog_path)
    brand_mode = os.getenv('BRAND_MODE', 'novatech').strip().lower()
    print(f'[ETL] 讀取來源檔案：{catalog_path}（自動偵測引擎：{engine}｜品牌模式：{brand_mode}）')

    stats = {
        'raw_rows': 0,
        'imported': 0,
        'skipped_missing_sku': 0,
        'skipped_invalid_price': 0,
        'skipped_duplicate_sku': 0,
        'fixed_price_format': 0,
        'fixed_missing_photo': 0,
        'fixed_name_whitespace': 0,
        'whitelabeled_names': 0,
    }

    seen_skus = set()
    category_counter = Counter()
    sub_category_counter = Counter()
    brand_counter = Counter()

    if engine == 'html':
        tables = pd.read_html(catalog_path)
        sheet_frames = {f'Sheet{i+1}': df for i, df in enumerate(tables)}
    else:
        xl = pd.ExcelFile(catalog_path, engine=engine)
        sheet_frames = {
            name: pd.read_excel(xl, sheet_name=name)
            for name in xl.sheet_names
            if name in SHEET_CATEGORY_MAP
        }

    media_root = Path(settings.MEDIA_ROOT)
    manuals_dir = media_root / 'manuals'
    manual_pdf_map = {}
    if manuals_dir.exists():
        for pdf_path in sorted(manuals_dir.rglob('*.pdf')):
            m_sku = re.match(r'^(?:說明書_)?([A-Za-z0-9\-]+)_', pdf_path.name)
            if m_sku:
                manual_pdf_map[m_sku.group(1).upper()] = pdf_path.relative_to(media_root).as_posix()

    with transaction.atomic():
        for sheet_name, df in sheet_frames.items():
            main_cat, default_sub_cat = SHEET_CATEGORY_MAP[sheet_name]
            new_marked_in_sheet = 0

            for _, row in df.iterrows():
                stats['raw_rows'] += 1

                sku = clean_text(row.get('SKU'))
                if not sku:
                    stats['skipped_missing_sku'] += 1
                    continue

                sku_key = sku.upper()
                if sku_key in seen_skus:
                    stats['skipped_duplicate_sku'] += 1
                    continue
                seen_skus.add(sku_key)

                raw_name = row.get('產品名稱')
                name = clean_text(raw_name)
                if raw_name is not None and str(raw_name) != name:
                    stats['fixed_name_whitespace'] += 1
                if not name:
                    name = f'{clean_text(row.get("品牌"))} {sku}'.strip()

                raw_brand = clean_text(row.get('品牌'))
                sub_col = clean_text(row.get('子類')) or clean_text(row.get('類型'))
                sub_cat = sub_col if (sheet_name == '洗衣機' and sub_col) else default_sub_cat

                if brand_mode == 'novatech':
                    brand = NOVATECH_SERIES_MAP.get(sheet_name, 'NovaTech')
                    cleaned_name = strip_third_party_brands(name, extra_brand=raw_brand)
                    if cleaned_name != name:
                        stats['whitelabeled_names'] += 1
                    name = cleaned_name or f'{sub_cat} {sku_key}'
                else:
                    brand = raw_brand

                selling_price, dirty_sell = parse_price(row.get('售價 (HKD)'))
                rrp_price, dirty_rrp = parse_price(row.get('建議零售價 (HKD)'))
                if dirty_sell or dirty_rrp:
                    stats['fixed_price_format'] += 1

                if selling_price is None:
                    stats['skipped_invalid_price'] += 1
                    continue

                if rrp_price is not None and rrp_price > selling_price:
                    price = rrp_price
                    sale_price = selling_price
                    is_special_sale = True
                else:
                    price = selling_price
                    sale_price = None
                    is_special_sale = False

                presale = clean_text(row.get('預售'))
                stock_text = clean_text(row.get('存貨'))
                in_stock = stock_text != '缺貨'

                is_new = bool(presale)
                if not is_new and in_stock and new_marked_in_sheet < 4:
                    is_new = True
                    new_marked_in_sheet += 1

                photo_rel = clean_text(row.get('相片檔案'))
                photo_field_val = ''
                if photo_rel:
                    alt_products_rel = (
                        photo_rel.replace('產品相/', 'products/', 1)
                        if photo_rel.startswith('產品相/')
                        else f'products/{photo_rel}'
                    )
                    if (media_root / alt_products_rel).exists():
                        photo_field_val = alt_products_rel
                    elif (media_root / photo_rel).exists():
                        photo_field_val = photo_rel
                if not photo_field_val:
                    stats['fixed_missing_photo'] += 1

                color = clean_text(row.get('顏色'))[:100]
                warranty_months = parse_int(row.get('保養 (月)'))
                origin = clean_text(row.get('產地'))[:100]
                features = clean_text(row.get('主要特色'))
                if brand_mode == 'novatech' and features:
                    features = strip_third_party_brands(features, extra_brand=raw_brand)

                manual_field_val = manual_pdf_map.get(sku_key, '')

                Product.objects.update_or_create(
                    model_no=sku_key,
                    defaults={
                        'main_category': main_cat,
                        'sub_category': sub_cat,
                        'name': name[:255],
                        'brand': brand[:100],
                        'price': price,
                        'sale_price': sale_price,
                        'is_new': is_new,
                        'is_special_sale': is_special_sale,
                        'photo': photo_field_val or None,
                        'manual': manual_field_val or None,
                        'color': color,
                        'warranty_months': warranty_months,
                        'origin': origin,
                        'in_stock': in_stock,
                        'features': features,
                    },
                )

                stats['imported'] += 1
                category_counter[main_cat] += 1
                sub_category_counter[sub_cat] += 1
                if brand:
                    brand_counter[brand] += 1

    # 匯出清理後的 CSV
    output_dir = BASE_DIR / 'scripts' / 'output'
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / 'cleaned_products.csv'

    with open(csv_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow([
            'model_no', 'brand', 'name', 'main_category', 'sub_category',
            'price', 'sale_price', 'is_new', 'is_special_sale',
            'in_stock', 'warranty_months', 'origin', 'photo',
        ])
        for p in Product.objects.all().order_by('main_category', 'sub_category', 'model_no'):
            writer.writerow([
                p.model_no, p.brand, p.name, p.main_category, p.sub_category,
                str(p.price), str(p.sale_price) if p.sale_price is not None else '',
                p.is_new, p.is_special_sale, p.in_stock,
                p.warranty_months or '', p.origin, p.photo.name if p.photo else '',
            ])

    print(f'[ETL] 已匯出乾淨產品清單：{csv_path}')
    return stats, category_counter, sub_category_counter, brand_counter


def seed_service_centers():
    centers = [
        {
            'region': 'HK',
            'center_name': '智匯電器港島維修中心（灣仔）',
            'address': '香港灣仔告士打道 108 號光大中心 12 樓 1205 室',
            'tel': '+852 2528 3100',
            'email': 'hk-service@novatech-appliances.hk',
            'office_hour': '星期一至六 10:00 – 19:00（公眾假期休息）',
            'map_embed_url': 'https://www.openstreetmap.org/export/embed.html?bbox=114.170%2C22.275%2C114.180%2C22.283&layer=mapnik',
        },
        {
            'region': 'Kowloon',
            'center_name': '智匯電器九龍維修中心（旺角）',
            'address': '九龍旺角彌敦道 625 號雅蘭中心辦公樓一期 18 樓 1802 室',
            'tel': '+852 2398 5200',
            'email': 'kln-service@novatech-appliances.hk',
            'office_hour': '星期一至六 10:00 – 19:30（公眾假期休息）',
            'map_embed_url': 'https://www.openstreetmap.org/export/embed.html?bbox=114.165%2C22.315%2C114.175%2C22.323&layer=mapnik',
        },
        {
            'region': 'NT',
            'center_name': '智匯電器新界維修中心（沙田）',
            'address': '新界沙田鄉事會路 138 號新城市中央廣場一座 9 樓 908 室',
            'tel': '+852 2698 7300',
            'email': 'nt-service@novatech-appliances.hk',
            'office_hour': '星期一至六 10:00 – 19:00（公眾假期休息）',
            'map_embed_url': 'https://www.openstreetmap.org/export/embed.html?bbox=114.183%2C22.380%2C114.193%2C22.388&layer=mapnik',
        },
    ]
    for c in centers:
        ServiceCenter.objects.update_or_create(
            region=c['region'],
            center_name=c['center_name'],
            defaults=c,
        )
    print(f'[SEED] 維修中心總數：{ServiceCenter.objects.count()}')


def seed_members_and_records():
    seed_pw = os.getenv('SEED_MEMBER_PASSWORD')
    if not seed_pw:
        print('[SEED] 未設定 SEED_MEMBER_PASSWORD，測試會員將設為不可登入密碼。')

    member_specs = [
        ('member_a', 'NT20260001', '陳', '大文', 'member_a@example.com', '9123 4567', '香港灣仔軒尼詩道 200 號 10 樓 A 室'),
        ('member_b', 'NT20260002', '林', '小美', 'member_b@example.com', '9876 5432', '九龍旺角亞皆老街 88 號 15 樓 B 室'),
    ]

    members = {}
    for username, member_id, last_name, first_name, email, tel, address in member_specs:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'first_name': first_name,
                'last_name': last_name,
                'email': email,
            },
        )
        if created:
            if seed_pw:
                user.set_password(seed_pw)
            else:
                user.set_unusable_password()
            user.save()
        member, _ = Member.objects.update_or_create(
            user=user,
            defaults={
                'member_id': member_id,
                'tel': tel,
                'address': address,
            },
        )
        members[username] = member

    sample_products = list(Product.objects.all()[:2])
    if len(sample_products) >= 2:
        WarrantyRecord.objects.get_or_create(
            serial_no='SN-NT-2026-A001',
            defaults={
                'member': members['member_a'],
                'product': sample_products[0],
                'purchase_date': datetime.date(2026, 10, 15),
                'dealer_name': '智匯電器旺角旗艦店',
                'invoice_no': 'INV-2026-88001',
            },
        )
        WarrantyRecord.objects.get_or_create(
            serial_no='SN-NT-2026-B001',
            defaults={
                'member': members['member_b'],
                'product': sample_products[1],
                'purchase_date': datetime.date(2026, 11, 2),
                'dealer_name': '智匯電器沙田專門店',
                'invoice_no': 'INV-2026-88002',
            },
        )
        if not RepairRecord.objects.filter(member=members['member_a']).exists():
            RepairRecord.objects.create(
                member=members['member_a'],
                product=sample_products[0],
                contact_tel=members['member_a'].tel,
                invoice_no='INV-2026-88001',
                defect_description='遙控器偶爾反應遲緩，希望安排師傅檢測紅外線接收模組。',
                status=RepairRecord.STATUS_PENDING,
            )
        if not RepairRecord.objects.filter(member=members['member_b']).exists():
            RepairRecord.objects.create(
                member=members['member_b'],
                product=sample_products[1],
                contact_tel=members['member_b'].tel,
                invoice_no='INV-2026-88002',
                defect_description='運作時偶有輕微異音，申請例行檢修。',
                status=RepairRecord.STATUS_PENDING,
            )
    print(f'[SEED] 會員：{Member.objects.count()} | 保養紀錄：{WarrantyRecord.objects.count()} | 維修紀錄：{RepairRecord.objects.count()}')


def main():
    stats, cat_cnt, sub_cnt, brand_cnt = run_etl()
    seed_service_centers()
    seed_members_and_records()

    print('\n================ ETL 匯入與清理統計摘要 ================')
    print(f"原始掃描列數：{stats['raw_rows']}")
    print(f"成功匯入產品：{stats['imported']}（資料庫總數：{Product.objects.count()}）")
    print(f"主分類分布：{dict(cat_cnt)}")
    print(f"子分類分布：{dict(sub_cnt)}")
    print(f"品牌總數：{len(brand_cnt)} | 前 10 大品牌：{brand_cnt.most_common(10)}")
    print('--- 髒資料處理摘要 ---')
    print(f"  - 跳過（缺少 SKU）：{stats['skipped_missing_sku']}")
    print(f"  - 跳過（重複 SKU）：{stats['skipped_duplicate_sku']}")
    print(f"  - 跳過（無效價錢）：{stats['skipped_invalid_price']}")
    print(f"  - 修正（價錢符號/格式）：{stats['fixed_price_format']}")
    print(f"  - 修正（名稱空白/隱藏字元）：{stats['fixed_name_whitespace']}")
    print(f"  - 品牌白牌清洗（移除第三方品牌字眼）：{stats['whitelabeled_names']}")
    print(f"  - 降級佔位圖（缺相片檔）：{stats['fixed_missing_photo']}")
    print('========================================================')


if __name__ == '__main__':
    main()
