from rest_framework import serializers
from .models import (
    User,
    InvoiceFile,
    InvoiceInfo,
    VerificationTask,
    ArchiveFolder,
    AccessLog
)


class UserSerializer(serializers.ModelSerializer):
    role_display = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'role', 'role_display', 'first_name', 'last_name', 'department']
        read_only_fields = ['id']
    
    def get_role_display(self, obj):
        return obj.get_role_display()


class UserLoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(required=True, write_only=True)


class ArchiveFolderSerializer(serializers.ModelSerializer):
    invoice_count = serializers.SerializerMethodField()
    
    class Meta:
        model = ArchiveFolder
        fields = ['id', 'name', 'tax_period', 'description', 'is_active', 'invoice_count', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at', 'invoice_count']
    
    def get_invoice_count(self, obj):
        return obj.invoices.count()


class InvoiceFileSerializer(serializers.ModelSerializer):
    file_type_display = serializers.SerializerMethodField()
    
    class Meta:
        model = InvoiceFile
        fields = ['id', 'file_path', 'file_name', 'file_type', 'file_type_display', 'file_size', 'uploaded_by', 'created_at']
        read_only_fields = ['id', 'created_at', 'uploaded_by']
    
    def get_file_type_display(self, obj):
        return obj.get_file_type_display()


class InvoiceInfoListSerializer(serializers.ModelSerializer):
    status_display = serializers.SerializerMethodField()
    invoice_type_display = serializers.SerializerMethodField()
    uploaded_by_username = serializers.SerializerMethodField()
    archive_folder_name = serializers.SerializerMethodField()
    
    class Meta:
        model = InvoiceInfo
        fields = [
            'id', 'invoice_code', 'invoice_no', 'invoice_type', 'invoice_type_display',
            'invoice_date', 'amount', 'tax_amount', 'total_amount',
            'purchaser_name', 'seller_name', 'status', 'status_display',
            'uploaded_by_username', 'archive_folder_name', 'created_at', 'updated_at'
        ]
    
    def get_status_display(self, obj):
        return obj.get_status_display()
    
    def get_invoice_type_display(self, obj):
        return obj.get_invoice_type_display()
    
    def get_uploaded_by_username(self, obj):
        return obj.uploaded_by.username if obj.uploaded_by else None
    
    def get_archive_folder_name(self, obj):
        return obj.archive_folder.name if obj.archive_folder else None


class InvoiceInfoDetailSerializer(serializers.ModelSerializer):
    status_display = serializers.SerializerMethodField()
    invoice_type_display = serializers.SerializerMethodField()
    invoice_file = InvoiceFileSerializer(read_only=True)
    uploaded_by = UserSerializer(read_only=True)
    archive_folder = ArchiveFolderSerializer(read_only=True)
    
    class Meta:
        model = InvoiceInfo
        fields = [
            'id', 'invoice_code', 'invoice_no', 'invoice_type', 'invoice_type_display',
            'invoice_date', 'amount', 'tax_amount', 'total_amount',
            'purchaser_name', 'purchaser_tax_no', 'seller_name', 'seller_tax_no',
            'check_code', 'remark', 'status', 'status_display',
            'invoice_file', 'uploaded_by', 'archive_folder',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'status', 'archive_folder']
    
    def get_status_display(self, obj):
        return obj.get_status_display()
    
    def get_invoice_type_display(self, obj):
        return obj.get_invoice_type_display()


class InvoiceUploadSerializer(serializers.Serializer):
    file_path = serializers.CharField(required=True, max_length=500)
    file_name = serializers.CharField(required=True, max_length=255)
    file_type = serializers.ChoiceField(
        choices=InvoiceFile.FILE_TYPE_CHOICES,
        default='pdf'
    )
    file_size = serializers.IntegerField(required=False, default=0)
    
    invoice_code = serializers.CharField(required=True, max_length=20)
    invoice_no = serializers.CharField(required=True, max_length=20)
    invoice_type = serializers.ChoiceField(
        choices=InvoiceInfo.INVOICE_TYPE_CHOICES,
        default='electronic_ordinary'
    )
    invoice_date = serializers.DateField(required=True)
    amount = serializers.DecimalField(required=True, max_digits=15, decimal_places=2)
    tax_amount = serializers.DecimalField(required=True, max_digits=15, decimal_places=2)
    total_amount = serializers.DecimalField(required=True, max_digits=15, decimal_places=2)
    purchaser_name = serializers.CharField(required=True, max_length=255)
    purchaser_tax_no = serializers.CharField(required=True, max_length=50)
    seller_name = serializers.CharField(required=True, max_length=255)
    seller_tax_no = serializers.CharField(required=True, max_length=50)
    check_code = serializers.CharField(required=False, max_length=100, allow_blank=True)
    remark = serializers.CharField(required=False, allow_blank=True)


class VerificationTaskSerializer(serializers.ModelSerializer):
    status_display = serializers.SerializerMethodField()
    invoice_info = InvoiceInfoListSerializer(read_only=True)
    requested_by = UserSerializer(read_only=True)
    
    class Meta:
        model = VerificationTask
        fields = [
            'id', 'invoice_info', 'requested_by', 'status', 'status_display',
            'result_code', 'result_message', 'verifier_response',
            'requested_at', 'completed_at'
        ]
        read_only_fields = ['id', 'requested_at', 'completed_at']
    
    def get_status_display(self, obj):
        return obj.get_status_display()


class VerificationSubmitSerializer(serializers.Serializer):
    invoice_info_id = serializers.IntegerField(required=True)


class InvoiceArchiveSerializer(serializers.Serializer):
    invoice_info_id = serializers.IntegerField(required=True)
    archive_folder_id = serializers.IntegerField(required=True)


class AccessLogSerializer(serializers.ModelSerializer):
    action_display = serializers.SerializerMethodField()
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = AccessLog
        fields = [
            'id', 'user', 'invoice_info', 'invoice_file',
            'action', 'action_display', 'ip_address', 'user_agent',
            'description', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_action_display(self, obj):
        return obj.get_action_display()


class AccessLogFilterSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=False)
    invoice_info_id = serializers.IntegerField(required=False)
    action = serializers.ChoiceField(choices=AccessLog.ACTION_CHOICES, required=False)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
