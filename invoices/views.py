from django.utils import timezone
from django.db import IntegrityError, transaction
from rest_framework import status, viewsets, mixins
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate, login

from .models import (
    User,
    InvoiceFile,
    InvoiceInfo,
    VerificationTask,
    ArchiveFolder,
    AccessLog
)
from .serializers import (
    UserSerializer,
    UserLoginSerializer,
    ArchiveFolderSerializer,
    InvoiceInfoListSerializer,
    InvoiceInfoDetailSerializer,
    InvoiceUploadSerializer,
    VerificationTaskSerializer,
    VerificationSubmitSerializer,
    InvoiceArchiveSerializer,
    AccessLogSerializer,
    AccessLogFilterSerializer
)
from .services import (
    MockTaxVerificationProvider,
    InvoiceVerificationService,
    InvoiceNotFoundError,
    InvalidStatusError
)


def log_access(request, action, invoice_info=None, invoice_file=None, description=''):
    """
    记录访问日志的辅助函数
    """
    AccessLog.objects.create(
        user=request.user if request.user.is_authenticated else None,
        invoice_info=invoice_info,
        invoice_file=invoice_file,
        action=action,
        ip_address=request.META.get('REMOTE_ADDR'),
        user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
        description=description
    )


class LoginView(APIView):
    """
    用户登录接口
    - 返回 Token 用于后续 API 调用
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']
        
        user = authenticate(username=username, password=password)
        
        if user is None:
            return Response(
                {'error': '用户名或密码错误'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        login(request, user)
        
        token, created = Token.objects.get_or_create(user=user)
        
        user_serializer = UserSerializer(user)
        return Response({
            'message': '登录成功',
            'token': token.key,
            'user': user_serializer.data
        })


class InvoiceUploadView(APIView):
    """
    上传发票接口
    - 支持上传发票元数据和本地文件路径
    - 按 invoice_code + invoice_no + amount 进行重复检测
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = InvoiceUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        validated_data = serializer.validated_data
        
        invoice_code = validated_data['invoice_code']
        invoice_no = validated_data['invoice_no']
        amount = validated_data['amount']
        
        existing_invoice = InvoiceInfo.objects.filter(
            invoice_code=invoice_code,
            invoice_no=invoice_no,
            amount=amount
        ).first()
        
        if existing_invoice:
            log_access(
                request,
                'upload',
                invoice_info=existing_invoice,
                description=f'重复上传被拦截: {invoice_code}-{invoice_no}'
            )
            return Response(
                {
                    'error': 'duplicate',
                    'message': '该发票已存在，请勿重复上传',
                    'existing_invoice_id': existing_invoice.id
                },
                status=status.HTTP_409_CONFLICT
            )
        
        try:
            with transaction.atomic():
                invoice_file = InvoiceFile.objects.create(
                    file_path=validated_data['file_path'],
                    file_name=validated_data['file_name'],
                    file_type=validated_data['file_type'],
                    file_size=validated_data['file_size'],
                    uploaded_by=request.user
                )
                
                invoice_info = InvoiceInfo.objects.create(
                    invoice_file=invoice_file,
                    invoice_code=invoice_code,
                    invoice_no=invoice_no,
                    invoice_type=validated_data['invoice_type'],
                    invoice_date=validated_data['invoice_date'],
                    amount=amount,
                    tax_amount=validated_data['tax_amount'],
                    total_amount=validated_data['total_amount'],
                    purchaser_name=validated_data['purchaser_name'],
                    purchaser_tax_no=validated_data['purchaser_tax_no'],
                    seller_name=validated_data['seller_name'],
                    seller_tax_no=validated_data['seller_tax_no'],
                    check_code=validated_data.get('check_code'),
                    remark=validated_data.get('remark'),
                    status='pending',
                    uploaded_by=request.user
                )
                
                log_access(
                    request,
                    'upload',
                    invoice_info=invoice_info,
                    invoice_file=invoice_file,
                    description=f'发票上传成功: {invoice_code}-{invoice_no}'
                )
                
                detail_serializer = InvoiceInfoDetailSerializer(invoice_info)
                return Response(
                    {
                        'message': '发票上传成功',
                        'invoice': detail_serializer.data
                    },
                    status=status.HTTP_201_CREATED
                )
        
        except IntegrityError:
            return Response(
                {
                    'error': 'duplicate',
                    'message': '该发票已存在，请勿重复上传（数据库唯一约束检测）'
                },
                status=status.HTTP_409_CONFLICT
            )


class InvoiceViewSet(viewsets.ReadOnlyModelViewSet):
    """
    发票列表和详情接口
    - list: 发票列表，支持分页和过滤
    - retrieve: 发票详情
    """
    permission_classes = [IsAuthenticated]
    serializer_class = InvoiceInfoListSerializer
    queryset = InvoiceInfo.objects.all().select_related(
        'invoice_file',
        'uploaded_by',
        'archive_folder'
    ).order_by('-created_at')
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return InvoiceInfoDetailSerializer
        return InvoiceInfoListSerializer
    
    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        
        log_access(
            request,
            'view',
            invoice_info=instance,
            description=f'查看发票详情: {instance.invoice_code}-{instance.invoice_no}'
        )
        
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
    
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        
        status_filter = request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        invoice_code = request.query_params.get('invoice_code')
        if invoice_code:
            queryset = queryset.filter(invoice_code__icontains=invoice_code)
        
        invoice_no = request.query_params.get('invoice_no')
        if invoice_no:
            queryset = queryset.filter(invoice_no__icontains=invoice_no)
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class VerificationSubmitView(APIView):
    """
    提交验真接口
    - 财务人员触发 Mock 验真
    - 业务逻辑已收敛至 InvoiceVerificationService 服务层
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = VerificationSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        invoice_info_id = serializer.validated_data['invoice_info_id']
        
        try:
            result = InvoiceVerificationService.submit_verification(
                invoice_info_id=invoice_info_id,
                requested_by=request.user
            )
        except InvoiceNotFoundError:
            return Response(
                {'error': '发票不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        except InvalidStatusError as e:
            return Response(
                {
                    'error': '状态错误',
                    'message': e.message
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        invoice_info = result['invoice_info']
        verification_task = result['verification_task']
        message = result['message']
        
        log_access(
            request,
            'verify',
            invoice_info=invoice_info,
            description=f'提交验真任务: {invoice_info.invoice_code}-{invoice_info.invoice_no}'
        )
        
        log_access(
            request,
            'verify',
            invoice_info=invoice_info,
            description=f'验真完成: {invoice_info.invoice_code}-{invoice_info.invoice_no}, 结果: {message}'
        )
        
        task_serializer = VerificationTaskSerializer(verification_task)
        return Response(
            {
                'message': message,
                'verification_task': task_serializer.data
            },
            status=status.HTTP_200_OK
        )


class VerificationResultView(APIView):
    """
    查询验真结果接口
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, task_id):
        try:
            verification_task = VerificationTask.objects.select_related(
                'invoice_info',
                'requested_by'
            ).get(id=task_id)
        except VerificationTask.DoesNotExist:
            return Response(
                {'error': '验真任务不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        status_result = MockTaxVerificationProvider.get_verification_status(verification_task)
        
        task_serializer = VerificationTaskSerializer(verification_task)
        return Response(
            {
                'verification_task': task_serializer.data,
                'status_info': status_result
            },
            status=status.HTTP_200_OK
        )


class InvoiceArchiveView(APIView):
    """
    归档发票接口
    - 将验真成功的发票归入税务期间目录
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = InvoiceArchiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        invoice_info_id = serializer.validated_data['invoice_info_id']
        archive_folder_id = serializer.validated_data['archive_folder_id']
        
        try:
            invoice_info = InvoiceInfo.objects.get(id=invoice_info_id)
        except InvoiceInfo.DoesNotExist:
            return Response(
                {'error': '发票不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        try:
            archive_folder = ArchiveFolder.objects.get(id=archive_folder_id)
        except ArchiveFolder.DoesNotExist:
            return Response(
                {'error': '归档目录不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if invoice_info.status == 'archived':
            return Response(
                {
                    'error': '状态错误',
                    'message': '该发票已归档'
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if invoice_info.status != 'verified':
            return Response(
                {
                    'error': '状态错误',
                    'message': '只有验真成功的发票才能归档'
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not archive_folder.is_active:
            return Response(
                {
                    'error': '目录已禁用',
                    'message': '所选归档目录已禁用'
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        invoice_info.archive_folder = archive_folder
        invoice_info.status = 'archived'
        invoice_info.save()
        
        log_access(
            request,
            'archive',
            invoice_info=invoice_info,
            description=f'发票归档: {invoice_info.invoice_code}-{invoice_info.invoice_no} -> {archive_folder.name}'
        )
        
        detail_serializer = InvoiceInfoDetailSerializer(invoice_info)
        return Response(
            {
                'message': '归档成功',
                'invoice': detail_serializer.data
            },
            status=status.HTTP_200_OK
        )


class ArchiveFolderViewSet(viewsets.ReadOnlyModelViewSet):
    """
    归档目录列表接口
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ArchiveFolderSerializer
    queryset = ArchiveFolder.objects.all().order_by('tax_period')
    
    def list(self, request, *args, **kwargs):
        is_active = request.query_params.get('is_active')
        queryset = self.get_queryset()
        
        if is_active is not None:
            is_active_bool = is_active.lower() in ['true', '1', 'yes']
            queryset = queryset.filter(is_active=is_active_bool)
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class InvoiceDownloadMockView(APIView):
    """
    下载发票 Mock 接口
    - 记录访问日志
    - 返回模拟的下载信息
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, invoice_id):
        try:
            invoice_info = InvoiceInfo.objects.select_related(
                'invoice_file',
                'archive_folder'
            ).get(id=invoice_id)
        except InvoiceInfo.DoesNotExist:
            return Response(
                {'error': '发票不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        invoice_file = invoice_info.invoice_file
        
        log_access(
            request,
            'download',
            invoice_info=invoice_info,
            invoice_file=invoice_file,
            description=f'下载发票: {invoice_info.invoice_code}-{invoice_info.invoice_no}'
        )
        
        return Response(
            {
                'message': 'Mock 下载成功',
                'invoice': {
                    'id': invoice_info.id,
                    'invoice_code': invoice_info.invoice_code,
                    'invoice_no': invoice_info.invoice_no,
                },
                'file': {
                    'file_name': invoice_file.file_name,
                    'file_type': invoice_file.file_type,
                    'file_path': invoice_file.file_path,
                    'file_size': invoice_file.file_size,
                },
                'mock_note': '此为 Mock 下载接口，实际部署时可替换为真实文件下载逻辑',
                'download_url': f'/api/invoices/{invoice_info.id}/download/actual/',
            },
            status=status.HTTP_200_OK
        )


class AccessLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    访问日志查询接口
    """
    permission_classes = [IsAuthenticated]
    serializer_class = AccessLogSerializer
    queryset = AccessLog.objects.all().select_related(
        'user',
        'invoice_info',
        'invoice_file'
    ).order_by('-created_at')
    
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        
        filter_serializer = AccessLogFilterSerializer(data=request.query_params)
        filter_serializer.is_valid(raise_exception=False)
        
        filters = filter_serializer.validated_data if filter_serializer.is_valid() else {}
        
        user_id = filters.get('user_id')
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        
        invoice_info_id = filters.get('invoice_info_id')
        if invoice_info_id:
            queryset = queryset.filter(invoice_info_id=invoice_info_id)
        
        action = filters.get('action')
        if action:
            queryset = queryset.filter(action=action)
        
        start_date = filters.get('start_date')
        if start_date:
            queryset = queryset.filter(created_at__date__gte=start_date)
        
        end_date = filters.get('end_date')
        if end_date:
            queryset = queryset.filter(created_at__date__lte=end_date)
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class CurrentUserView(APIView):
    """
    获取当前登录用户信息接口
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)
