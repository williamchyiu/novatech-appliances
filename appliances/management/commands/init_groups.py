from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand


GROUP_PERMISSIONS = {
    'Customer': [],
    'General Staff': [
        ('appliances', 'view_product'),
        ('appliances', 'view_member'),
        ('appliances', 'view_servicecenter'),
        ('appliances', 'view_warrantyrecord'),
        ('appliances', 'view_repairrecord'),
        ('appliances', 'change_repairrecord'),
    ],
    'Senior Staff': [
        ('appliances', 'add_product'),
        ('appliances', 'change_product'),
        ('appliances', 'delete_product'),
        ('appliances', 'view_product'),
        ('appliances', 'add_servicecenter'),
        ('appliances', 'change_servicecenter'),
        ('appliances', 'delete_servicecenter'),
        ('appliances', 'view_servicecenter'),
        ('appliances', 'add_warrantyrecord'),
        ('appliances', 'change_warrantyrecord'),
        ('appliances', 'delete_warrantyrecord'),
        ('appliances', 'view_warrantyrecord'),
        ('appliances', 'add_repairrecord'),
        ('appliances', 'change_repairrecord'),
        ('appliances', 'delete_repairrecord'),
        ('appliances', 'view_repairrecord'),
        ('appliances', 'view_member'),
        ('appliances', 'change_member'),
        ('auth', 'view_user'),
        ('auth', 'view_group'),
    ],
}


class Command(BaseCommand):
    help = '初始化 NovaTech 標準用戶群組與權限（Customer、General Staff、Senior Staff）'

    def handle(self, *args, **options):
        for group_name, perm_specs in GROUP_PERMISSIONS.items():
            group, created = Group.objects.get_or_create(name=group_name)
            perms = []
            for app_label, codename in perm_specs:
                perm = Permission.objects.filter(
                    content_type__app_label=app_label,
                    codename=codename,
                ).first()
                if perm is not None:
                    perms.append(perm)
            group.permissions.set(perms)
            action = '已建立' if created else '已更新'
            self.stdout.write(
                self.style.SUCCESS(f'{action}群組：{group_name}（共 {len(perms)} 項權限）')
            )

        # 將既有非職員的一般會員帳號自動歸入 Customer 群組（若尚未屬於任何群組）
        customer_group = Group.objects.get(name='Customer')
        unassigned_customers = User.objects.filter(
            is_staff=False,
            is_superuser=False,
            groups__isnull=True,
        )
        assigned_count = 0
        for user in unassigned_customers:
            user.groups.add(customer_group)
            assigned_count += 1

        if assigned_count:
            self.stdout.write(
                self.style.SUCCESS(f'已將 {assigned_count} 位既有一般會員歸入 Customer 群組。')
            )
