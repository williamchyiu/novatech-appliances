from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm
from django.contrib.auth.models import Group, User
from django.db.models import Q

from .models import Member, Product, RepairRecord, ServiceCenter, WarrantyRecord


class SingleGroupUserChangeForm(UserChangeForm):
    role_group = forms.ModelChoiceField(
        queryset=Group.objects.all().order_by('name'),
        required=False,
        empty_label='— 未指派群組 —',
        label='角色群組',
        help_text='每個帳號僅指派單一角色群組（Customer / General Staff / Senior Staff）。',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['role_group'].queryset = Group.objects.all().order_by('name')
        if self.instance and self.instance.pk:
            self.fields['role_group'].initial = self.instance.groups.first()


def _replace_groups_with_role_group(fieldsets):
    updated = []
    for title, opts in fieldsets:
        new_opts = dict(opts)
        fields = new_opts.get('fields')
        if fields:
            new_opts['fields'] = tuple(
                'role_group' if f == 'groups' else f for f in fields
            )
        updated.append((title, new_opts))
    return tuple(updated)


class MemberInline(admin.StackedInline):
    model = Member
    can_delete = False
    verbose_name = '會員資料'
    verbose_name_plural = '會員資料（編號／電話／地址）'
    readonly_fields = ('created_at',)
    extra = 0


class UserAdmin(BaseUserAdmin):
    form = SingleGroupUserChangeForm
    inlines = (MemberInline,)
    filter_horizontal = ('user_permissions',)
    fieldsets = _replace_groups_with_role_group(BaseUserAdmin.fieldsets)
    list_display = BaseUserAdmin.list_display + ('role_group_display',)

    @admin.display(description='角色群組')
    def role_group_display(self, obj):
        group = obj.groups.first()
        return group.name if group else '—'

    def get_inlines(self, request, obj=None):
        if obj is None:
            return ()
        return super().get_inlines(request, obj)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if 'role_group' in form.cleaned_data:
            role_group = form.cleaned_data.get('role_group')
            form.instance.groups.set([role_group] if role_group else [])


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
