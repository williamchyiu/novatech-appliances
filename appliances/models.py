from django.contrib.auth.models import User
from django.db import models


class Member(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='member',
        verbose_name='系統帳號',
    )
    member_id = models.CharField('會員編號', max_length=30, unique=True)
    address = models.TextField('聯絡地址', blank=True, default='')
    tel = models.CharField('聯絡電話', max_length=30, blank=True, default='')
    created_at = models.DateTimeField('建立日期', auto_now_add=True)

    class Meta:
        verbose_name = '會員資料'
        verbose_name_plural = '會員資料'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.member_id} ({self.user.username})'


class Product(models.Model):
    MAIN_CATEGORY_CHOICES = [
        ('Home Appliance', '家居電器 (Home Appliance)'),
        ('IT Product', '資訊科技產品 (IT Product)'),
        ('Personal', '個人護理 (Personal)'),
    ]

    main_category = models.CharField(
        '主分類', max_length=50, choices=MAIN_CATEGORY_CHOICES, db_index=True
    )
    sub_category = models.CharField('子分類', max_length=80, db_index=True)
    model_no = models.CharField('產品型號 / SKU', max_length=100, unique=True)
    name = models.CharField('產品名稱', max_length=255)
    brand = models.CharField('品牌', max_length=100, blank=True, default='', db_index=True)
    price = models.DecimalField('原價 (HKD)', max_digits=10, decimal_places=2)
    sale_price = models.DecimalField(
        '特價 (HKD)', max_digits=10, decimal_places=2, null=True, blank=True
    )
    is_new = models.BooleanField('最新產品', default=False, db_index=True)
    is_special_sale = models.BooleanField('特價專區', default=False, db_index=True)
    manual = models.FileField(
        '說明書 PDF', upload_to='manuals/', null=True, blank=True, max_length=255
    )
    photo = models.ImageField(
        '產品相片', upload_to='products/', null=True, blank=True, max_length=255
    )
    # 額外規格欄位（保留原目錄真實細節）
    color = models.CharField('顏色', max_length=100, blank=True, default='')
    warranty_months = models.PositiveIntegerField('原廠保養 (月)', null=True, blank=True)
    origin = models.CharField('產地', max_length=100, blank=True, default='')
    in_stock = models.BooleanField('現貨供應', default=True)
    features = models.TextField('主要特色', blank=True, default='')

    class Meta:
        verbose_name = '電器產品'
        verbose_name_plural = '電器產品'
        ordering = ['main_category', 'sub_category', 'brand', 'name']

    def __str__(self):
        prefix = f'[{self.brand}] ' if self.brand else ''
        return f'{prefix}{self.name} ({self.model_no})'

    @property
    def display_price(self):
        if self.is_special_sale and self.sale_price is not None:
            return self.sale_price
        return self.price

    @property
    def discount_percent(self):
        if self.is_special_sale and self.sale_price and self.price and self.price > self.sale_price:
            return round((1 - (self.sale_price / self.price)) * 100)
        return 0

    @property
    def has_photo(self):
        if not self.photo or not self.photo.name:
            return False
        try:
            return self.photo.storage.exists(self.photo.name)
        except Exception:
            return False

    @property
    def has_manual(self):
        if not self.manual or not self.manual.name:
            return False
        try:
            return self.manual.storage.exists(self.manual.name)
        except Exception:
            return False

    @property
    def feature_list(self):
        if not self.features:
            return []
        return [item.strip() for item in self.features.split('|') if item.strip()]


class WarrantyRecord(models.Model):
    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name='warranties',
        verbose_name='會員',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='warranties',
        verbose_name='產品',
    )
    purchase_date = models.DateField('購買日期')
    serial_no = models.CharField('產品機身編號 (Serial No.)', max_length=100, unique=True)
    dealer_name = models.CharField('銷售商名稱', max_length=150)
    invoice_no = models.CharField('發票號碼', max_length=100)
    registered_at = models.DateTimeField('登記時間', auto_now_add=True)

    class Meta:
        verbose_name = '產品保養登記'
        verbose_name_plural = '產品保養登記'
        ordering = ['-registered_at']

    def __str__(self):
        return f'{self.serial_no} - {self.product.model_no}'


class RepairRecord(models.Model):
    STATUS_PENDING = 'Pending'
    STATUS_IN_PROGRESS = 'In Progress'
    STATUS_COMPLETED = 'Completed'
    STATUS_CANCELLED = 'Cancelled'

    STATUS_CHOICES = [
        (STATUS_PENDING, '待處理 (Pending)'),
        (STATUS_IN_PROGRESS, '維修中 (In Progress)'),
        (STATUS_COMPLETED, '已完成 (Completed)'),
        (STATUS_CANCELLED, '已取消 (Cancelled)'),
    ]

    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name='repairs',
        verbose_name='會員',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='repairs',
        verbose_name='維修產品',
    )
    contact_tel = models.CharField('聯絡電話', max_length=30)
    invoice_no = models.CharField('發票號碼', max_length=100)
    defect_description = models.TextField('故障描述')
    status = models.CharField(
        '維修狀態', max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    created_at = models.DateTimeField('提交時間', auto_now_add=True)

    class Meta:
        verbose_name = '維修查詢紀錄'
        verbose_name_plural = '維修查詢紀錄'
        ordering = ['-created_at']

    def __str__(self):
        return f'#{self.pk} {self.product.model_no} [{self.status}]'

    @property
    def is_pending(self):
        return self.status == self.STATUS_PENDING


class ServiceCenter(models.Model):
    REGION_CHOICES = [
        ('HK', '香港島 (Hong Kong Island)'),
        ('Kowloon', '九龍 (Kowloon)'),
        ('NT', '新界 (New Territories)'),
    ]

    region = models.CharField('地區', max_length=20, choices=REGION_CHOICES, db_index=True)
    center_name = models.CharField('維修中心名稱', max_length=150)
    address = models.TextField('地址')
    tel = models.CharField('電話', max_length=40)
    email = models.EmailField('電郵')
    office_hour = models.CharField('營業時間', max_length=200)
    map_embed_url = models.URLField('地圖嵌入網址', max_length=500, blank=True, default='')

    class Meta:
        verbose_name = '維修中心'
        verbose_name_plural = '維修中心'
        ordering = ['region', 'center_name']

    def __str__(self):
        return f'[{self.get_region_display()}] {self.center_name}'
