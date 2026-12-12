from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.db.models import Q

from .models import Member, Product, RepairRecord, ServiceCenter, WarrantyRecord


class MemberInline(admin.StackedInline):
    model = Member
    can_delete = False
    verbose_name = '會員資料'
    verbose_name_plural = '會員資料（編號／電話／地址）'
    readonly_fields = ('created_at',)
    extra = 0


class UserAdmin(BaseUserAdmin):
    inlines = (MemberInline,)

    def get_inlines(self, request, obj=None):
        if obj is None:
            return ()
        return super().get_inlines(request, obj)


admin.site.unregister(User)
admin.site.register(User, UserAdmin)


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('member_id', 'user', 'full_name', 'email', 'tel', 'short_address', 'created_at')
    list_select_related = ('user',)
    list_filter = ('created_at',)
    search_fields = ('member_id', 'user__username', 'user__first_name', 'user__last_name', 'user__email', 'tel', 'address')
    readonly_fields = ('created_at',)

    @admin.display(description='姓名')
    def full_name(self, obj):
        name = f'{obj.user.last_name}{obj.user.first_name}'.strip()
        return name or '—'

    @admin.display(description='電郵', ordering='user__email')
    def email(self, obj):
        return obj.user.email or '—'

    @admin.display(description='聯絡地址')
    def short_address(self, obj):
        if not obj.address:
            return '—'
        return obj.address if len(obj.address) <= 30 else f'{obj.address[:30]}…'

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'user':
            object_id = request.resolver_match.kwargs.get('object_id') if request.resolver_match else None
            if object_id:
                kwargs['queryset'] = User.objects.filter(
                    Q(member__isnull=True) | Q(member__pk=object_id)
                ).order_by('username')
            else:
                kwargs['queryset'] = User.objects.filter(member__isnull=True).order_by('username')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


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
        'created_at',
    )
    list_editable = ('is_new', 'is_special_sale', 'in_stock')
    list_filter = ('main_category', 'sub_category', 'brand', 'is_new', 'is_special_sale', 'in_stock')
    search_fields = ('model_no', 'name', 'brand', 'sub_category')
    readonly_fields = ('created_at',)
    list_per_page = 30


@admin.register(WarrantyRecord)
class WarrantyRecordAdmin(admin.ModelAdmin):
    list_display = ('serial_no', 'member', 'product', 'purchase_date', 'dealer_name', 'invoice_no', 'registered_at')
    list_filter = ('purchase_date', 'registered_at', 'dealer_name')
    search_fields = ('serial_no', 'invoice_no', 'dealer_name', 'member__member_id', 'product__model_no')
    readonly_fields = ('registered_at',)


@admin.register(RepairRecord)
class RepairRecordAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'member',
        'product',
        'warranty',
        'has_warranty',
        'contact_tel',
        'invoice_no',
        'status',
        'created_at',
        'updated_at',
    )
    list_filter = ('status', 'created_at', 'updated_at')
    search_fields = (
        'invoice_no',
        'contact_tel',
        'defect_description',
        'member__member_id',
        'product__model_no',
        'warranty__serial_no',
    )
    readonly_fields = ('created_at', 'updated_at')

    @admin.display(boolean=True, description='已關聯保養')
    def has_warranty(self, obj):
        return obj.warranty_id is not None


@admin.register(ServiceCenter)
class ServiceCenterAdmin(admin.ModelAdmin):
    list_display = ('center_name', 'region', 'tel', 'email', 'office_hour')
    list_filter = ('region',)
    search_fields = ('center_name', 'address', 'tel', 'email')
