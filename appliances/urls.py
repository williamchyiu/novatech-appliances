from django.urls import path
from . import views

app_name = 'appliances'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('service-centers/', views.service_centers, name='service_centers'),
    path('products/', views.product_list, name='product_list'),
    path('products/new/', views.product_new, name='product_new'),
    path('products/sales/', views.product_sales, name='product_sales'),
    path('products/<int:pk>/', views.product_detail, name='product_detail'),
    path('manuals/', views.manual_list, name='manual_list'),
    path('accounts/register/', views.register, name='register'),
    path('member/dashboard/', views.member_dashboard, name='member_dashboard'),
    path('member/profile/edit/', views.profile_edit, name='profile_edit'),
    path('warranty/register/', views.warranty_register, name='warranty_register'),
    path('repair/inquiry/', views.repair_inquiry, name='repair_inquiry'),
    path('repair/<int:pk>/edit/', views.repair_edit, name='repair_edit'),
    path('repair/<int:pk>/cancel/', views.repair_cancel, name='repair_cancel'),
]
