from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


class User(AbstractUser):
    ROLE_CHOICES = [
        ('uploader', '上传人员'),
        ('finance', '财务人员'),
        ('tax_admin', '税务管理员'),
        ('auditor', '审计人员'),
    ]
    
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='uploader',
        verbose_name='角色'
    )
    department = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name='部门'
    )
    
    class Meta:
        db_table = 'users'
        verbose_name = '用户'
        verbose_name_plural = verbose_name
    
    def __str__(self):
        return f'{self.username} ({self.get_role_display()})'


class ArchiveFolder(models.Model):
    name = models.CharField(max_length=100, verbose_name='目录名称')
    tax_period = models.CharField(max_length=20, verbose_name='税务期间')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        db_table = 'archive_folders'
        verbose_name = '归档目录'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['tax_period'],
                name='unique_archive_folder_tax_period'
            )
        ]
    
    def __str__(self):
        return self.name


class InvoiceFile(models.Model):
    FILE_TYPE_CHOICES = [
        ('pdf', 'PDF'),
        ('ofd', 'OFD'),
        ('jpg', 'JPG'),
        ('png', 'PNG'),
        ('other', '其他'),
    ]
    
    file_path = models.CharField(max_length=500, verbose_name='文件路径')
    file_name = models.CharField(max_length=255, verbose_name='文件名')
    file_type = models.CharField(
        max_length=20,
        choices=FILE_TYPE_CHOICES,
        default='pdf',
        verbose_name='文件类型'
    )
    file_size = models.BigIntegerField(default=0, verbose_name='文件大小(字节)')
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='上传人'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        db_table = 'invoice_files'
        verbose_name = '发票文件'
        verbose_name_plural = verbose_name
    
    def __str__(self):
        return self.file_name


class InvoiceInfo(models.Model):
    INVOICE_TYPE_CHOICES = [
        ('special', '增值税专用发票'),
        ('ordinary', '增值税普通发票'),
        ('electronic_special', '电子专用发票'),
        ('electronic_ordinary', '电子普通发票'),
    ]
    
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('verifying', '验真中'),
        ('verified', '已验真'),
        ('failed', '验真失败'),
        ('archived', '已归档'),
    ]
    
    invoice_file = models.OneToOneField(
        InvoiceFile,
        on_delete=models.CASCADE,
        related_name='invoice_info',
        verbose_name='发票文件'
    )
    invoice_code = models.CharField(max_length=20, verbose_name='发票代码')
    invoice_no = models.CharField(max_length=20, verbose_name='发票号码')
    invoice_type = models.CharField(
        max_length=30,
        choices=INVOICE_TYPE_CHOICES,
        default='electronic_ordinary',
        verbose_name='发票类型'
    )
    invoice_date = models.DateField(verbose_name='开票日期')
    amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='不含税金额')
    tax_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='税额')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='价税合计')
    purchaser_name = models.CharField(max_length=255, verbose_name='购买方名称')
    purchaser_tax_no = models.CharField(max_length=50, verbose_name='购买方纳税人识别号')
    seller_name = models.CharField(max_length=255, verbose_name='销售方名称')
    seller_tax_no = models.CharField(max_length=50, verbose_name='销售方纳税人识别号')
    check_code = models.CharField(max_length=100, blank=True, null=True, verbose_name='校验码')
    remark = models.TextField(blank=True, null=True, verbose_name='备注')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='状态'
    )
    archive_folder = models.ForeignKey(
        ArchiveFolder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='invoices',
        verbose_name='归档目录'
    )
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='uploaded_invoices',
        verbose_name='上传人'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        db_table = 'invoice_infos'
        verbose_name = '发票信息'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['invoice_code', 'invoice_no', 'amount'],
                name='unique_invoice_code_no_amount'
            )
        ]
        indexes = [
            models.Index(fields=['invoice_code', 'invoice_no']),
            models.Index(fields=['invoice_date']),
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f'{self.invoice_code}-{self.invoice_no}'


class VerificationTask(models.Model):
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('verified', '验真成功'),
        ('failed', '验真失败'),
    ]
    
    invoice_info = models.ForeignKey(
        InvoiceInfo,
        on_delete=models.CASCADE,
        related_name='verification_tasks',
        verbose_name='发票信息'
    )
    requested_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='申请人'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='状态'
    )
    result_code = models.CharField(max_length=50, blank=True, null=True, verbose_name='结果代码')
    result_message = models.TextField(blank=True, null=True, verbose_name='结果消息')
    verifier_response = models.JSONField(blank=True, null=True, verbose_name='验真服务响应')
    requested_at = models.DateTimeField(auto_now_add=True, verbose_name='申请时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    class Meta:
        db_table = 'verification_tasks'
        verbose_name = '验真任务'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['invoice_info']),
            models.Index(fields=['status']),
            models.Index(fields=['requested_at']),
        ]
    
    def __str__(self):
        return f'验真任务-{self.invoice_info.invoice_no}'


class AccessLog(models.Model):
    ACTION_CHOICES = [
        ('upload', '上传'),
        ('view', '查看'),
        ('download', '下载'),
        ('verify', '验真'),
        ('archive', '归档'),
        ('update', '更新'),
        ('delete', '删除'),
    ]
    
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name='访问用户'
    )
    invoice_info = models.ForeignKey(
        InvoiceInfo,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='发票信息'
    )
    invoice_file = models.ForeignKey(
        InvoiceFile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='发票文件'
    )
    action = models.CharField(
        max_length=20,
        choices=ACTION_CHOICES,
        verbose_name='操作类型'
    )
    ip_address = models.GenericIPAddressField(blank=True, null=True, verbose_name='IP地址')
    user_agent = models.TextField(blank=True, null=True, verbose_name='用户代理')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='操作时间')
    
    class Meta:
        db_table = 'access_logs'
        verbose_name = '访问日志'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['invoice_info']),
            models.Index(fields=['action']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f'{self.user} - {self.get_action_display()} - {self.created_at}'
