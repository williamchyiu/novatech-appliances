from django.contrib import admin
from .models import Member, Product, RepairRecord, ServiceCenter, WarrantyRecord


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('member_id', 'user', 'tel', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('member_id', 'user__username', 'user__email', 'tel')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'model_no',
        'brand',
        'name',
        'main_category',
        'sub_category',
        'price',
        'sale_price',
        'is_new',
        'is_special_sale',
        'in_stock',
    )
    list_filter = ('main_category', 'sub_category', 'brand', 'is_new', 'is_special_sale', 'in_stock')
    search_fields = ('model_no', 'name', 'brand', 'sub_category')
    list_per_page = 30


@admin.register(WarrantyRecord)
class WarrantyRecordAdmin(admin.ModelAdmin):
    list_display = ('serial_no', 'member', 'product', 'purchase_date', 'dealer_name', 'invoice_no', 'registered_at')
    list_filter = ('purchase_date', 'registered_at', 'dealer_name')
    search_fields = ('serial_no', 'invoice_no', 'dealer_name', 'member__member_id', 'product__model_no')


@admin.register(RepairRecord)
class RepairRecordAdmin(admin.ModelAdmin):
    list_display = ('id', 'member', 'product', 'contact_tel', 'invoice_no', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('invoice_no', 'contact_tel', 'defect_description', 'member__member_id', 'product__model_no')


@admin.register(ServiceCenter)
class ServiceCenterAdmin(admin.ModelAdmin):
    list_display = ('center_name', 'region', 'tel', 'email', 'office_hour')
    list_filter = ('region',)
    search_fields = ('center_name', 'address', 'tel', 'email')
