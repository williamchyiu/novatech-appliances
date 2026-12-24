from collections import defaultdict
import uuid

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.mail import get_connection, send_mail
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    MemberProfileForm,
    MemberRegistrationForm,
    RepairEditForm,
    RepairInquiryForm,
    WarrantyRegistrationForm,
)
from .models import Member, Product, RepairRecord, ServiceCenter, WarrantyRecord


def _get_category_sub_map(queryset=None):
    """動態建立 主分類 -> 子分類清單 對照表，供前端即時聯動篩選使用。"""
    qs = queryset if queryset is not None else Product.objects.all()
    mapping = defaultdict(list)
    pairs = (
        qs.values_list('main_category', 'sub_category')
        .distinct()
        .order_by('main_category', 'sub_category')
    )
    for main_cat, sub_cat in pairs:
        if sub_cat not in mapping[main_cat]:
            mapping[main_cat].append(sub_cat)
    return dict(mapping)


def _get_category_brand_triples(queryset=None):
    """動態建立 (主分類, 子分類, 產品系列) 唯一組合清單，供前端三層即時聯動篩選。"""
    qs = queryset if queryset is not None else Product.objects.all()
    return [
        {'main': m, 'sub': s, 'brand': b}
        for m, s, b in (
            qs.values_list('main_category', 'sub_category', 'brand')
            .distinct()
            .order_by('main_category', 'sub_category', 'brand')
        )
    ]


def _get_products_catalog():
    """輕量回傳產品基本欄位，供保養登記與維修查詢頁的雙向聯動篩選使用。"""
    return [
        {
            'id': p.pk,
            'main': p.main_category,
            'sub': p.sub_category,
            'brand': p.brand,
            'label': str(p),
        }
        for p in Product.objects.only(
            'id', 'main_category', 'sub_category', 'brand', 'name', 'model_no'
        ).order_by('brand', 'model_no')
    ]


def _get_or_create_member(user):
    member, _ = Member.objects.get_or_create(
        user=user,
        defaults={
            'member_id': f'NT{uuid.uuid4().hex[:8].upper()}',
            'tel': '',
            'address': '',
        },
    )
    return member


def home(request):
    new_products = Product.objects.filter(is_new=True).order_by('-id')[:8]
    sale_qs = (
        Product.objects.filter(is_special_sale=True, sale_price__isnull=False)
        .annotate(discount_amount=F('price') - F('sale_price'))
        .order_by('-discount_amount', '-price')
    )
    sale_products = sale_qs[:8]

    hero_sale_product = (
        sale_qs.filter(price__gte=500)
        .exclude(photo='')
        .exclude(photo__isnull=True)
        .first()
        or sale_qs.first()
    )
    hero_new_product = (
        Product.objects.filter(is_new=True)
        .exclude(photo='')
        .exclude(photo__isnull=True)
        .order_by('-price')
        .first()
        or new_products.first()
    )

    category_stats = (
        Product.objects.values('main_category')
        .annotate(total=Count('id'))
        .order_by('main_category')
    )
    service_centers = ServiceCenter.objects.all()[:3]
    context = {
        'new_products': new_products,
        'sale_products': sale_products,
        'hero_sale_product': hero_sale_product,
        'hero_new_product': hero_new_product,
        'category_stats': category_stats,
        'service_centers': service_centers,
        'total_products': Product.objects.count(),
    }
    return render(request, 'appliances/home.html', context)


def about(request):
    context = {
        'total_products': Product.objects.count(),
        'total_brands': Product.objects.exclude(brand='').values('brand').distinct().count(),
        'total_centers': ServiceCenter.objects.count(),
    }
    return render(request, 'appliances/about.html', context)


def service_centers(request):
    selected_region = request.GET.get('region', '').strip()
    centers = ServiceCenter.objects.all()
    if selected_region in {'HK', 'Kowloon', 'NT'}:
        centers = centers.filter(region=selected_region)
    context = {
        'centers': centers,
        'selected_region': selected_region,
        'region_choices': ServiceCenter.REGION_CHOICES,
    }
    return render(request, 'appliances/service_centers.html', context)


def product_list(request):
    queryset = Product.objects.all()
    main_category = request.GET.get('main_category', '').strip()
    sub_category = request.GET.get('sub_category', '').strip()
    brand = request.GET.get('brand', '').strip()
    query = request.GET.get('q', '').strip()

    if main_category:
        queryset = queryset.filter(main_category=main_category)
    if sub_category:
        queryset = queryset.filter(sub_category=sub_category)
    if brand:
        queryset = queryset.filter(brand__iexact=brand)
    if query:
        queryset = queryset.filter(
            Q(name__icontains=query)
            | Q(model_no__icontains=query)
            | Q(brand__icontains=query)
            | Q(sub_category__icontains=query)
            | Q(features__icontains=query)
        )

    sub_categories_qs = Product.objects.all()
    if main_category:
        sub_categories_qs = sub_categories_qs.filter(main_category=main_category)
    sub_categories = (
        sub_categories_qs.values_list('sub_category', flat=True).distinct().order_by('sub_category')
    )
    brands_qs = Product.objects.exclude(brand='')
    if main_category:
        brands_qs = brands_qs.filter(main_category=main_category)
    if sub_category:
        brands_qs = brands_qs.filter(sub_category=sub_category)
    brands = brands_qs.values_list('brand', flat=True).distinct().order_by('brand')

    paginator = Paginator(queryset, 24)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'main_categories': Product.MAIN_CATEGORY_CHOICES,
        'sub_categories': sub_categories,
        'category_sub_map': _get_category_sub_map(),
        'category_brand_triples': _get_category_brand_triples(),
        'brands': brands,
        'selected_main_category': main_category,
        'selected_sub_category': sub_category,
        'selected_brand': brand,
        'query': query,
        'total_matched': queryset.count(),
    }
    return render(request, 'appliances/product_list.html', context)


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    related_products = (
        Product.objects.filter(sub_category=product.sub_category)
        .exclude(pk=product.pk)[:4]
    )
    context = {
        'product': product,
        'related_products': related_products,
    }
    return render(request, 'appliances/product_detail.html', context)


def product_new(request):
    queryset = Product.objects.filter(is_new=True).order_by('-id')
    paginator = Paginator(queryset, 24)
    page_obj = paginator.get_page(request.GET.get('page'))
    context = {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'total_matched': queryset.count(),
    }
    return render(request, 'appliances/product_new.html', context)


def product_sales(request):
    base_qs = Product.objects.filter(is_special_sale=True, sale_price__isnull=False)
    queryset = base_qs.order_by('sale_price')
    main_category = request.GET.get('main_category', '').strip()
    sub_category = request.GET.get('sub_category', '').strip()
    brand = request.GET.get('brand', '').strip()
    query = request.GET.get('q', '').strip()

    if main_category:
        queryset = queryset.filter(main_category=main_category)
    if sub_category:
        queryset = queryset.filter(sub_category=sub_category)
    if brand:
        queryset = queryset.filter(brand__iexact=brand)
    if query:
        queryset = queryset.filter(
            Q(name__icontains=query)
            | Q(model_no__icontains=query)
            | Q(brand__icontains=query)
            | Q(sub_category__icontains=query)
            | Q(features__icontains=query)
        )

    sub_categories_qs = base_qs
    if main_category:
        sub_categories_qs = sub_categories_qs.filter(main_category=main_category)
    sub_categories = (
        sub_categories_qs.values_list('sub_category', flat=True).distinct().order_by('sub_category')
    )

    brands_qs = base_qs.exclude(brand='')
    if main_category:
        brands_qs = brands_qs.filter(main_category=main_category)
    if sub_category:
        brands_qs = brands_qs.filter(sub_category=sub_category)
    brands = brands_qs.values_list('brand', flat=True).distinct().order_by('brand')

    paginator = Paginator(queryset, 24)
    page_obj = paginator.get_page(request.GET.get('page'))
    context = {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'main_categories': Product.MAIN_CATEGORY_CHOICES,
        'sub_categories': sub_categories,
        'category_sub_map': _get_category_sub_map(base_qs),
        'category_brand_triples': _get_category_brand_triples(base_qs),
        'brands': brands,
        'selected_main_category': main_category,
        'selected_sub_category': sub_category,
        'selected_brand': brand,
        'query': query,
        'total_matched': queryset.count(),
    }
    return render(request, 'appliances/product_sales.html', context)


def manual_list(request):
    queryset = Product.objects.all()
    main_category = request.GET.get('main_category', '').strip()
    sub_category = request.GET.get('sub_category', '').strip()
    brand = request.GET.get('brand', '').strip()
    query = request.GET.get('q', '').strip()

    if main_category:
        queryset = queryset.filter(main_category=main_category)
    if sub_category:
        queryset = queryset.filter(sub_category=sub_category)
    if brand:
        queryset = queryset.filter(brand__iexact=brand)
    if query:
        queryset = queryset.filter(
            Q(name__icontains=query)
            | Q(model_no__icontains=query)
            | Q(brand__icontains=query)
            | Q(sub_category__icontains=query)
        )

    sub_categories_qs = Product.objects.all()
    if main_category:
        sub_categories_qs = sub_categories_qs.filter(main_category=main_category)
    sub_categories = (
        sub_categories_qs.values_list('sub_category', flat=True).distinct().order_by('sub_category')
    )
    brands_qs = Product.objects.exclude(brand='')
    if main_category:
        brands_qs = brands_qs.filter(main_category=main_category)
    if sub_category:
        brands_qs = brands_qs.filter(sub_category=sub_category)
    brands = brands_qs.values_list('brand', flat=True).distinct().order_by('brand')

    paginator = Paginator(queryset, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    context = {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'main_categories': Product.MAIN_CATEGORY_CHOICES,
        'sub_categories': sub_categories,
        'category_sub_map': _get_category_sub_map(),
        'category_brand_triples': _get_category_brand_triples(),
        'brands': brands,
        'selected_main_category': main_category,
        'selected_sub_category': sub_category,
        'selected_brand': brand,
        'query': query,
        'total_matched': queryset.count(),
    }
    return render(request, 'appliances/manual_list.html', context)


def register(request):
    if request.user.is_authenticated:
        return redirect('appliances:member_dashboard')
    if request.method == 'POST':
        form = MemberRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, '歡迎加入智匯電器會員！您的帳號已成功建立。')
            return redirect('appliances:member_dashboard')
    else:
        form = MemberRegistrationForm()
    return render(request, 'registration/register.html', {'form': form})


@login_required
def member_dashboard(request):
    member = _get_or_create_member(request.user)
    warranties = WarrantyRecord.objects.filter(member=member).select_related('product')
    repairs = RepairRecord.objects.filter(member=member).select_related('product', 'warranty')
    context = {
        'member': member,
        'warranties': warranties,
        'repairs': repairs,
    }
    return render(request, 'appliances/member_dashboard.html', context)


@login_required
def profile_edit(request):
    member = _get_or_create_member(request.user)
    if request.method == 'POST':
        form = MemberProfileForm(request.POST)
        if form.is_valid():
            request.user.last_name = form.cleaned_data['last_name'].strip()
            request.user.first_name = form.cleaned_data['first_name'].strip()
            request.user.email = form.cleaned_data['email'].strip()
            request.user.save()
            member.tel = form.cleaned_data['tel'].strip()
            member.address = form.cleaned_data['address'].strip()
            member.save()
            messages.success(request, '個人資料已更新。')
            return redirect('appliances:member_dashboard')
    else:
        form = MemberProfileForm(
            initial={
                'last_name': request.user.last_name,
                'first_name': request.user.first_name,
                'email': request.user.email,
                'tel': member.tel,
                'address': member.address,
            }
        )
    return render(request, 'appliances/profile_edit.html', {'form': form, 'member': member})


@login_required
def warranty_register(request):
    member = _get_or_create_member(request.user)
    initial = {}
    selected_main_category = ''
    selected_sub_category = ''
    selected_brand = ''
    product_id = request.GET.get('product')
    if product_id and product_id.isdigit():
        initial['product'] = int(product_id)
        preselected = Product.objects.filter(pk=int(product_id)).first()
        if preselected:
            selected_main_category = preselected.main_category
            selected_sub_category = preselected.sub_category
            selected_brand = preselected.brand

    if request.method == 'POST':
        form = WarrantyRegistrationForm(request.POST)
        if form.is_valid():
            record = form.save(commit=False)
            record.member = member
            record.save()
            messages.success(request, f'產品保養登記成功！機身編號：{record.serial_no}')
            return redirect('appliances:member_dashboard')
        posted_pid = request.POST.get('product')
        if posted_pid and posted_pid.isdigit():
            posted_prod = Product.objects.filter(pk=int(posted_pid)).first()
            if posted_prod:
                selected_main_category = posted_prod.main_category
                selected_sub_category = posted_prod.sub_category
                selected_brand = posted_prod.brand
    else:
        form = WarrantyRegistrationForm(initial=initial)

    context = {
        'form': form,
        'member': member,
        'main_categories': Product.MAIN_CATEGORY_CHOICES,
        'category_sub_map': _get_category_sub_map(),
        'products_catalog': _get_products_catalog(),
        'selected_main_category': selected_main_category,
        'selected_sub_category': selected_sub_category,
        'selected_brand': selected_brand,
    }
    return render(request, 'appliances/warranty_register.html', context)


@login_required
def repair_inquiry(request):
    member = _get_or_create_member(request.user)
    initial = {'contact_tel': member.tel}
    selected_main_category = ''
    selected_sub_category = ''
    selected_brand = ''
    product_id = request.GET.get('product')
    if product_id and product_id.isdigit():
        pid_int = int(product_id)
        initial['product'] = pid_int
        preselected = Product.objects.filter(pk=pid_int).first()
        if preselected:
            selected_main_category = preselected.main_category
            selected_sub_category = preselected.sub_category
            selected_brand = preselected.brand
        matched_warranty = (
            WarrantyRecord.objects.filter(member=member, product_id=pid_int)
            .order_by('-registered_at')
            .first()
        )
        if matched_warranty:
            initial['warranty'] = matched_warranty.pk
            if matched_warranty.invoice_no:
                initial['invoice_no'] = matched_warranty.invoice_no

    if request.method == 'POST':
        form = RepairInquiryForm(request.POST, member=member)
        if form.is_valid():
            repair = form.save(commit=False)
            repair.member = member
            repair.status = RepairRecord.STATUS_PENDING
            repair.save()

            recipient = request.user.email or settings.DEFAULT_FROM_EMAIL
            email_subject = f'[智匯電器] 維修查詢確認通知（單號 #{repair.pk}）'
            email_body = (
                f'親愛的 {request.user.get_full_name() or request.user.username}：\n\n'
                f'我們已收到您的維修查詢申請，詳情如下：\n'
                f'- 維修單號：#{repair.pk}\n'
                f'- 產品型號：{repair.product.brand} {repair.product.name} ({repair.product.model_no})\n'
                f'- 發票號碼：{repair.invoice_no}\n'
                f'- 聯絡電話：{repair.contact_tel}\n'
                f'- 故障描述：{repair.defect_description}\n'
                f'- 目前狀態：{repair.get_status_display()}\n\n'
                f'技術團隊將盡快與您聯絡。感謝選用智匯電器 NovaTech Appliances！'
            )
            try:
                send_mail(
                    subject=email_subject,
                    message=email_body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[recipient],
                    fail_silently=False,
                )
                messages.success(request, f'維修查詢已提交（單號 #{repair.pk}），確認電郵已寄出。')
            except Exception as exc:
                # 外部 SMTP 無法連線（例如課室防火牆封鎖 Port 587 或斷網）時，自動降級改印至終端機
                print(f'[EMAIL FALLBACK] SMTP 發送失敗（{exc}），自動切換 Console 輸出確認電郵：')
                console_conn = get_connection('django.core.mail.backends.console.EmailBackend')
                send_mail(
                    subject=email_subject,
                    message=email_body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[recipient],
                    connection=console_conn,
                    fail_silently=True,
                )
                messages.success(
                    request,
                    f'維修查詢已提交（單號 #{repair.pk}），系統紀錄已保存（目前網絡環境暫未能連線至 SMTP，確認電郵已自動輸出至伺服器終端機）。',
                )
            return redirect('appliances:member_dashboard')
        posted_pid = request.POST.get('product')
        if posted_pid and posted_pid.isdigit():
            posted_prod = Product.objects.filter(pk=int(posted_pid)).first()
            if posted_prod:
                selected_main_category = posted_prod.main_category
                selected_sub_category = posted_prod.sub_category
                selected_brand = posted_prod.brand
    else:
        form = RepairInquiryForm(initial=initial, member=member)

    member_warranties = list(
        WarrantyRecord.objects.filter(member=member)
        .only('id', 'product_id', 'invoice_no')
        .order_by('-registered_at')
    )
    warranty_product_map = {
        str(w.pk): {'product_id': str(w.product_id), 'invoice_no': w.invoice_no or ''}
        for w in member_warranties
    }
    product_warranty_map = {}
    for w in member_warranties:
        pid_str = str(w.product_id)
        if pid_str not in product_warranty_map:
            product_warranty_map[pid_str] = {
                'warranty_id': str(w.pk),
                'invoice_no': w.invoice_no or '',
            }
    context = {
        'form': form,
        'member': member,
        'main_categories': Product.MAIN_CATEGORY_CHOICES,
        'category_sub_map': _get_category_sub_map(),
        'products_catalog': _get_products_catalog(),
        'warranty_product_map': warranty_product_map,
        'product_warranty_map': product_warranty_map,
        'selected_main_category': selected_main_category,
        'selected_sub_category': selected_sub_category,
        'selected_brand': selected_brand,
    }
    return render(request, 'appliances/repair_inquiry.html', context)


@login_required
def repair_edit(request, pk):
    member = _get_or_create_member(request.user)
    repair = get_object_or_404(RepairRecord, pk=pk, member=member)
    if repair.status != RepairRecord.STATUS_PENDING:
        messages.warning(request, '只有「待處理 (Pending)」狀態的維修單可以修改。')
        return redirect('appliances:member_dashboard')

    if request.method == 'POST':
        form = RepairEditForm(request.POST, instance=repair)
        if form.is_valid():
            form.save()
            messages.success(request, f'維修單 #{repair.pk} 已成功更新。')
            return redirect('appliances:member_dashboard')
    else:
        form = RepairEditForm(instance=repair)
    return render(request, 'appliances/repair_edit.html', {'form': form, 'repair': repair})


@login_required
@require_POST
def repair_cancel(request, pk):
    member = _get_or_create_member(request.user)
    repair = get_object_or_404(RepairRecord, pk=pk, member=member)
    if repair.status != RepairRecord.STATUS_PENDING:
        messages.warning(request, '只有「待處理 (Pending)」狀態的維修單可以取消。')
    else:
        repair.status = RepairRecord.STATUS_CANCELLED
        repair.save(update_fields=['status'])
        messages.success(request, f'維修單 #{repair.pk} 已取消。')
    return redirect('appliances:member_dashboard')
