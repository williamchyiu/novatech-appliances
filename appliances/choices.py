from django.db import models


class MainCategory(models.TextChoices):
    HOME_APPLIANCE = 'Home Appliance', '家居電器 (Home Appliance)'
    IT_PRODUCT = 'IT Product', '資訊科技產品 (IT Product)'
    PERSONAL = 'Personal', '個人護理 (Personal)'


class SubCategory(models.TextChoices):
    TV = '電視 TV', '電視 TV'
    WASHING_MACHINE = '洗衣機', '洗衣機'
    WASHER_DRYER = '洗衣乾衣機', '洗衣乾衣機'
    DRYER = '乾衣機', '乾衣機'
    GARMENT_CARE = '衣物護理機', '衣物護理機'
    REFRIGERATOR = '雪櫃', '雪櫃'
    COMPUTER = '電腦', '電腦'
    PRINTER = '打印機', '打印機'
    HAIR_DRYER = '風筒', '風筒'
    SHAVER = '鬚刨', '鬚刨'


class RepairStatus(models.TextChoices):
    PENDING = 'Pending', '待處理 (Pending)'
    IN_PROGRESS = 'In Progress', '維修中 (In Progress)'
    COMPLETED = 'Completed', '已完成 (Completed)'
    CANCELLED = 'Cancelled', '已取消 (Cancelled)'


class ServiceRegion(models.TextChoices):
    HK = 'HK', '香港島 (Hong Kong Island)'
    KOWLOON = 'Kowloon', '九龍 (Kowloon)'
    NT = 'NT', '新界 (New Territories)'
