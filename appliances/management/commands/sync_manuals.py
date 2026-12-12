import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from appliances.models import Product


class Command(BaseCommand):
    help = '掃描 media/manuals/ 內的 PDF 說明書並依 SKU 自動綁定至資料庫 Product.manual 欄位'

    def handle(self, *args, **options):
        media_root = Path(settings.MEDIA_ROOT)
        manuals_dir = media_root / 'manuals'
        if not manuals_dir.exists():
            self.stderr.write(self.style.ERROR(f'找不到說明書資料夾：{manuals_dir}'))
            return

        pdf_map = {}
        for pdf_path in sorted(manuals_dir.rglob('*.pdf')):
            rel_path = pdf_path.relative_to(media_root).as_posix()
            match = re.match(r'^(?:說明書_)?([A-Za-z0-9\-]+)_', pdf_path.name)
            if match:
                pdf_map[match.group(1).upper()] = rel_path

        to_update = []
        matched = 0
        unmatched = 0
        for product in Product.objects.all():
            rel_manual = pdf_map.get(product.model_no.upper())
            if rel_manual:
                matched += 1
                if product.manual.name != rel_manual:
                    product.manual = rel_manual
                    to_update.append(product)
            else:
                unmatched += 1

        if to_update:
            Product.objects.bulk_update(to_update, ['manual'], batch_size=200)

        self.stdout.write(
            self.style.SUCCESS(
                f'說明書同步完成：成功配對 {matched} / {matched + unmatched} 款產品'
                f'（本次更新 {len(to_update)} 筆，未配對 {unmatched} 筆）。'
            )
        )
