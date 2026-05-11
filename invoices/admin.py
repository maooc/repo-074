from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    User,
    InvoiceFile,
    InvoiceInfo,
    VerificationTask,
    ArchiveFolder,
    AccessLog
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'role', 'department', 'is_active', 'is_staff']
    list_filter = ['role', 'is_active', 'is_staff']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    
    fieldsets = UserAdmin.fieldsets + (
        ('额外信息', {'fields': ('role', 'department')}),
    )
    
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('额外信息', {'fields': ('role', 'department')}),
    )


@admin.register(ArchiveFolder)
class ArchiveFolderAdmin(admin.ModelAdmin):
    list_display = ['name', 'tax_period', 'is_active', 'created_at', 'updated_at']
    list_filter = ['is_active', 'tax_period']
    search_fields = ['name', 'tax_period', 'description']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(InvoiceFile)
class InvoiceFileAdmin(admin.ModelAdmin):
    list_display = ['file_name', 'file_type', 'file_size', 'uploaded_by', 'created_at']
    list_filter = ['file_type', 'created_at']
    search_fields = ['file_name', 'file_path']
    readonly_fields = ['created_at']
    raw_id_fields = ['uploaded_by']


@admin.register(InvoiceInfo)
class InvoiceInfoAdmin(admin.ModelAdmin):
    list_display = [
        'invoice_code', 'invoice_no', 'invoice_date',
        'amount', 'total_amount', 'status',
        'archive_folder', 'uploaded_by', 'created_at'
    ]
    list_filter = ['status', 'invoice_type', 'invoice_date', 'created_at']
    search_fields = ['invoice_code', 'invoice_no', 'purchaser_name', 'seller_name']
    readonly_fields = ['created_at', 'updated_at']
    raw_id_fields = ['invoice_file', 'archive_folder', 'uploaded_by']
    date_hierarchy = 'invoice_date'


@admin.register(VerificationTask)
class VerificationTaskAdmin(admin.ModelAdmin):
    list_display = [
        'invoice_info', 'requested_by', 'status',
        'result_code', 'requested_at', 'completed_at'
    ]
    list_filter = ['status', 'requested_at']
    search_fields = ['invoice_info__invoice_code', 'invoice_info__invoice_no']
    readonly_fields = ['requested_at', 'completed_at']
    raw_id_fields = ['invoice_info', 'requested_by']
    date_hierarchy = 'requested_at'


@admin.register(AccessLog)
class AccessLogAdmin(admin.ModelAdmin):
    list_display = [
        'user', 'action', 'invoice_info',
        'ip_address', 'created_at'
    ]
    list_filter = ['action', 'created_at']
    search_fields = ['user__username', 'invoice_info__invoice_code', 'invoice_info__invoice_no']
    readonly_fields = ['created_at']
    raw_id_fields = ['user', 'invoice_info', 'invoice_file']
    date_hierarchy = 'created_at'
