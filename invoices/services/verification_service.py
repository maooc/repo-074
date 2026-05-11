from typing import Dict, Any, Optional, Tuple
from django.utils import timezone
from django.db import transaction
from django.contrib.auth import get_user_model

from ..models import InvoiceInfo, VerificationTask
from .mock_verification import MockTaxVerificationProvider

User = get_user_model()


class VerificationError(Exception):
    """验真服务异常基类"""
    pass


class InvoiceNotFoundError(VerificationError):
    """发票不存在异常"""
    pass


class InvalidStatusError(VerificationError):
    """状态无效异常"""
    
    def __init__(self, current_status: str, message: str):
        self.current_status = current_status
        self.message = message
        super().__init__(message)


class InvoiceVerificationService:
    """
    发票验真服务类
    负责处理验真执行、状态流转和结果落库等核心业务逻辑
    """
    
    VALID_STATUSES_FOR_VERIFICATION = ['pending', 'failed']
    
    @classmethod
    def can_submit_verification(cls, invoice_info: InvoiceInfo) -> Tuple[bool, Optional[str]]:
        """
        检查发票是否可以提交验真
        
        Args:
            invoice_info: 发票信息实例
            
        Returns:
            Tuple[bool, Optional[str]]: (是否可以提交, 错误消息)
        """
        if invoice_info.status in ['verifying', 'verified', 'archived']:
            return False, f'当前发票状态为 {invoice_info.get_status_display()}，无法提交验真'
        
        return True, None
    
    @classmethod
    @transaction.atomic
    def submit_verification(
        cls,
        invoice_info_id: int,
        requested_by: User
    ) -> Dict[str, Any]:
        """
        提交并执行发票验真
        
        包含以下核心逻辑：
        1. 检查发票是否存在
        2. 验证发票状态是否允许验真
        3. 创建验真任务并更新发票状态为验真中
        4. 调用验真服务执行验真
        5. 根据验真结果更新任务和发票状态
        6. 落库保存
        
        Args:
            invoice_info_id: 发票信息ID
            requested_by: 提交验真的用户
            
        Returns:
            Dict[str, Any]: 包含验证结果，包含:
                - success: 是否验证成功
                - message: 结果消息
                - verification_task: 验真任务实例
                - invoice_info: 发票信息实例
                
        Raises:
            InvoiceNotFoundError: 发票不存在
            InvalidStatusError: 状态无效
        """
        try:
            invoice_info = InvoiceInfo.objects.select_for_update().get(id=invoice_info_id)
        except InvoiceInfo.DoesNotExist:
            raise InvoiceNotFoundError('发票不存在')
        
        can_submit, error_message = cls.can_submit_verification(invoice_info)
        if not can_submit:
            raise InvalidStatusError(
                current_status=invoice_info.status,
                message=error_message
            )
        
        verification_task = VerificationTask.objects.create(
            invoice_info=invoice_info,
            requested_by=requested_by,
            status='processing'
        )
        
        invoice_info.status = 'verifying'
        invoice_info.save()
        
        verification_result = MockTaxVerificationProvider.verify_invoice(invoice_info)
        
        return cls._process_verification_result(
            verification_task=verification_task,
            invoice_info=invoice_info,
            verification_result=verification_result
        )
    
    @classmethod
    def _process_verification_result(
        cls,
        verification_task: VerificationTask,
        invoice_info: InvoiceInfo,
        verification_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        处理验真结果，更新状态并落库
        
        Args:
            verification_task: 验真任务实例
            invoice_info: 发票信息实例
            verification_result: 验真服务返回的结果
            
        Returns:
            Dict[str, Any]: 处理结果
        """
        verification_task.result_code = verification_result['result_code']
        verification_task.result_message = verification_result['result_message']
        verification_task.verifier_response = verification_result['verifier_response']
        verification_task.completed_at = timezone.now()
        
        if verification_result['success']:
            verification_task.status = 'verified'
            invoice_info.status = 'verified'
            message = '验真成功'
        else:
            verification_task.status = 'failed'
            invoice_info.status = 'failed'
            message = '验真失败'
        
        verification_task.save()
        invoice_info.save()
        
        return {
            'success': verification_result['success'],
            'message': message,
            'verification_task': verification_task,
            'invoice_info': invoice_info
        }
    
    @classmethod
    def get_verification_status(cls, verification_task: VerificationTask) -> Dict[str, Any]:
        """
        查询验真状态
        
        Args:
            verification_task: 验真任务实例
            
        Returns:
            Dict[str, Any]: 状态查询结果
        """
        return MockTaxVerificationProvider.get_verification_status(verification_task)
