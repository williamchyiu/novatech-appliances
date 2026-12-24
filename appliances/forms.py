import uuid

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group, User

from .models import Member, Product, RepairRecord, WarrantyRecord


class MemberRegistrationForm(UserCreationForm):
    first_name = forms.CharField(
        label='名字',
        max_length=50,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：大文'}),
    )
    last_name = forms.CharField(
        label='姓氏',
        max_length=50,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：陳'}),
    )
    email = forms.EmailField(
        label='電郵地址',
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@example.com'}),
    )
    tel = forms.CharField(
        label='聯絡電話',
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：9123 4567'}),
    )
    address = forms.CharField(
        label='聯絡地址',
        required=True,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': '請輸入香港送貨／通訊地址'}),
    )

    class Meta:
        model = User
        fields = ('username', 'last_name', 'first_name', 'email', 'tel', 'address', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = '會員登入名稱'
        self.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': '英文字母或數字'})
        self.fields['password1'].label = '設定密碼'
        self.fields['password1'].widget.attrs.update({'class': 'form-control'})
        self.fields['password2'].label = '確認密碼'
        self.fields['password2'].widget.attrs.update({'class': 'form-control'})

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data['first_name'].strip()
        user.last_name = self.cleaned_data['last_name'].strip()
        user.email = self.cleaned_data['email'].strip()
        if commit:
            user.save()
            customer_group, _ = Group.objects.get_or_create(name='Customer')
            user.groups.add(customer_group)
            member_code = f"NT{uuid.uuid4().hex[:8].upper()}"
            while Member.objects.filter(member_id=member_code).exists():
                member_code = f"NT{uuid.uuid4().hex[:8].upper()}"
            Member.objects.create(
                user=user,
                member_id=member_code,
                tel=self.cleaned_data['tel'].strip(),
                address=self.cleaned_data['address'].strip(),
            )
        return user


class MemberProfileForm(forms.Form):
    last_name = forms.CharField(
        label='姓氏',
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    first_name = forms.CharField(
        label='名字',
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    email = forms.EmailField(
        label='電郵地址',
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control'}),
    )
    tel = forms.CharField(
        label='聯絡電話',
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    address = forms.CharField(
        label='聯絡地址',
        required=True,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
    )


AUTHORIZED_DEALERS = (
    '百老匯電器（Broadway）',
    '豐澤電器（Fortress）',
    '中原電器（Chung Yuen Electrical）',
    '香港蘇寧（Suning HK）',
    '永安百貨（Wing On）',
    '友和 YOHO',
)

DEALER_ALIAS_MAP = {
    'broadway': '百老匯電器（Broadway）',
    '百老匯': '百老匯電器（Broadway）',
    '百老滙': '百老匯電器（Broadway）',
    '百老匯電器': '百老匯電器（Broadway）',
    '百老滙電器': '百老匯電器（Broadway）',
    'fortress': '豐澤電器（Fortress）',
    '豐澤': '豐澤電器（Fortress）',
    '丰泽': '豐澤電器（Fortress）',
    '豐澤電器': '豐澤電器（Fortress）',
    'chungyuen': '中原電器（Chung Yuen Electrical）',
    'chungyuenelectrical': '中原電器（Chung Yuen Electrical）',
    '中原': '中原電器（Chung Yuen Electrical）',
    '中原電器': '中原電器（Chung Yuen Electrical）',
    'suning': '香港蘇寧（Suning HK）',
    'suninghk': '香港蘇寧（Suning HK）',
    '蘇寧': '香港蘇寧（Suning HK）',
    '苏宁': '香港蘇寧（Suning HK）',
    '香港蘇寧': '香港蘇寧（Suning HK）',
    'wingon': '永安百貨（Wing On）',
    '永安': '永安百貨（Wing On）',
    '永安百貨': '永安百貨（Wing On）',
    'yoho': '友和 YOHO',
    '友和': '友和 YOHO',
    '友和yoho': '友和 YOHO',
}


class WarrantyRegistrationForm(forms.ModelForm):
    class Meta:
        model = WarrantyRecord
        fields = ('product', 'purchase_date', 'serial_no', 'dealer_name', 'invoice_no')
        widgets = {
            'product': forms.Select(attrs={'class': 'form-select'}),
            'purchase_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'serial_no': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '請輸入機身條碼／序號'}),
            'dealer_name': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'list': 'authorized-dealers-list',
                    'autocomplete': 'off',
                    'placeholder': '可點選 6 大授權經銷商或自由輸入（如：百老匯電器 / 豐澤電器）',
                }
            ),
            'invoice_no': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：INV-2026-00123'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['product'].queryset = Product.objects.all().order_by('brand', 'model_no')

    def clean_dealer_name(self):
        raw = ' '.join(self.cleaned_data['dealer_name'].split())
        key = raw.lower().replace(' ', '')
        return DEALER_ALIAS_MAP.get(key, raw)

    def clean_serial_no(self):
        serial_no = self.cleaned_data['serial_no'].strip().upper()
        if WarrantyRecord.objects.filter(serial_no__iexact=serial_no).exists():
            raise forms.ValidationError('此產品機身編號（Serial No.）已經完成保養登記，請勿重複提交。')
        return serial_no


class RepairInquiryForm(forms.ModelForm):
    class Meta:
        model = RepairRecord
        fields = ('product', 'warranty', 'contact_tel', 'invoice_no', 'defect_description')
        widgets = {
            'product': forms.Select(attrs={'class': 'form-select'}),
            'warranty': forms.Select(attrs={'class': 'form-select'}),
            'contact_tel': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：9123 4567'}),
            'invoice_no': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：INV-2026-00123'}),
            'defect_description': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 4, 'placeholder': '請詳述產品故障情況、錯誤代碼或異常現象'}
            ),
        }

    def __init__(self, *args, member=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['product'].queryset = Product.objects.all().order_by('brand', 'model_no')
        self.fields['warranty'].required = False
        self.fields['warranty'].empty_label = '— 暫不關聯（或尚未登記保養）—'
        if member is not None:
            self.fields['warranty'].queryset = WarrantyRecord.objects.filter(member=member).select_related('product')
        else:
            self.fields['warranty'].queryset = WarrantyRecord.objects.none()


class RepairEditForm(forms.ModelForm):
    class Meta:
        model = RepairRecord
        fields = ('contact_tel', 'invoice_no', 'defect_description')
        widgets = {
            'contact_tel': forms.TextInput(attrs={'class': 'form-control'}),
            'invoice_no': forms.TextInput(attrs={'class': 'form-control'}),
            'defect_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }
