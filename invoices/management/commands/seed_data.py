from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from invoices.models import ArchiveFolder

User = get_user_model()


class Command(BaseCommand):
    help = 'Seed initial data: users and archive folders'
    
    def handle(self, *args, **options):
        self.stdout.write('Starting seed data...')
        
        self._create_users()
        self._create_archive_folders()
        
        self.stdout.write(self.style.SUCCESS('Seed data completed successfully!'))
    
    def _create_users(self):
        self.stdout.write('Creating default users...')
        
        default_password = 'password123'
        
        users_data = [
            {
                'username': 'admin',
                'email': 'admin@company.com',
                'password': default_password,
                'role': 'tax_admin',
                'department': '财务部',
                'first_name': '管理员',
                'last_name': '系统',
                'is_staff': True,
                'is_superuser': True,
            },
            {
                'username': 'finance1',
                'email': 'finance1@company.com',
                'password': default_password,
                'role': 'finance',
                'department': '财务部',
                'first_name': '张三',
                'last_name': '财务',
                'is_staff': True,
            },
            {
                'username': 'uploader1',
                'email': 'uploader1@company.com',
                'password': default_password,
                'role': 'uploader',
                'department': '市场部',
                'first_name': '李四',
                'last_name': '员工',
                'is_staff': False,
            },
            {
                'username': 'uploader2',
                'email': 'uploader2@company.com',
                'password': default_password,
                'role': 'uploader',
                'department': '研发部',
                'first_name': '王五',
                'last_name': '员工',
                'is_staff': False,
            },
            {
                'username': 'auditor1',
                'email': 'auditor1@company.com',
                'password': default_password,
                'role': 'auditor',
                'department': '审计部',
                'first_name': '赵六',
                'last_name': '审计',
                'is_staff': True,
            },
        ]
        
        for user_data in users_data:
            username = user_data.pop('username')
            password = user_data.pop('password')
            
            user, created = User.objects.get_or_create(
                username=username,
                defaults=user_data
            )
            
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(
                    self.style.SUCCESS(f'  Created user: {username} (role: {user_data.get("role")})')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'  User already exists: {username}')
                )
    
    def _create_archive_folders(self):
        self.stdout.write('Creating default archive folders...')
        
        folders_data = [
            {
                'name': '2024年Q1税务归档',
                'tax_period': '2024-Q1',
                'description': '2024年第一季度发票归档目录',
                'is_active': True,
            },
            {
                'name': '2024年Q2税务归档',
                'tax_period': '2024-Q2',
                'description': '2024年第二季度发票归档目录',
                'is_active': True,
            },
            {
                'name': '2024年Q3税务归档',
                'tax_period': '2024-Q3',
                'description': '2024年第三季度发票归档目录',
                'is_active': True,
            },
            {
                'name': '2024年Q4税务归档',
                'tax_period': '2024-Q4',
                'description': '2024年第四季度发票归档目录',
                'is_active': True,
            },
            {
                'name': '2025年Q1税务归档',
                'tax_period': '2025-Q1',
                'description': '2025年第一季度发票归档目录',
                'is_active': True,
            },
            {
                'name': '2025年Q2税务归档',
                'tax_period': '2025-Q2',
                'description': '2025年第二季度发票归档目录',
                'is_active': True,
            },
        ]
        
        for folder_data in folders_data:
            folder, created = ArchiveFolder.objects.get_or_create(
                tax_period=folder_data['tax_period'],
                defaults=folder_data
            )
            
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'  Created archive folder: {folder.name}')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'  Archive folder already exists: {folder.name}')
                )
