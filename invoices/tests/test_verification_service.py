"""
发票验真服务层测试
测试 InvoiceVerificationService 的核心业务逻辑
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone

from invoices.models import InvoiceInfo, InvoiceFile, VerificationTask
from invoices.services import (
    InvoiceVerificationService,
    InvoiceNotFoundError,
    InvalidStatusError
)

User = get_user_model()


class InvoiceVerificationServiceTestCase(TestCase):
    """
    InvoiceVerificationService 服务层测试用例
    """
    
    def setUp(self):
        """
        测试前置准备
        """
        self.user = User.objects.create_user(
            username='test_finance',
            email='finance@test.com',
            password='testpass123',
            role='finance'
        )
        
        self.invoice_file = InvoiceFile.objects.create(
            file_path='/test/invoice.pdf',
            file_name='test_invoice.pdf',
            file_type='pdf',
            file_size=1024,
            uploaded_by=self.user
        )
    
    def _create_invoice_file(self, index=0):
        """
        辅助方法：创建发票文件
        """
        return InvoiceFile.objects.create(
            file_path=f'/test/invoice_{index}.pdf',
            file_name=f'test_invoice_{index}.pdf',
            file_type='pdf',
            file_size=1024,
            uploaded_by=self.user
        )
    
    def _create_invoice(self, invoice_no, status='pending', index=0):
        """
        辅助方法：创建发票信息
        """
        invoice_file = self._create_invoice_file(index)
        return InvoiceInfo.objects.create(
            invoice_file=invoice_file,
            invoice_code='1300221130',
            invoice_no=invoice_no,
            invoice_type='electronic_ordinary',
            invoice_date=timezone.now().date(),
            amount=100.00,
            tax_amount=13.00,
            total_amount=113.00,
            purchaser_name='测试购买方',
            purchaser_tax_no='91110101MA01234567',
            seller_name='测试销售方',
            seller_tax_no='91110101MA07654321',
            status=status,
            uploaded_by=self.user
        )
    
    def test_submit_verification_success_even_invoice_no(self):
        """
        测试：发票号码末位为偶数时，验真成功
        """
        invoice_info = self._create_invoice('20240502')
        
        result = InvoiceVerificationService.submit_verification(
            invoice_info_id=invoice_info.id,
            requested_by=self.user
        )
        
        self.assertTrue(result['success'])
        self.assertEqual(result['message'], '验真成功')
        self.assertEqual(result['invoice_info'].status, 'verified')
        self.assertEqual(result['verification_task'].status, 'verified')
        self.assertIsNotNone(result['verification_task'].completed_at)
        self.assertEqual(result['verification_task'].result_code, 'VERIFY_SUCCESS')
        
        verification_task = VerificationTask.objects.get(id=result['verification_task'].id)
        self.assertEqual(verification_task.invoice_info.id, invoice_info.id)
        self.assertEqual(verification_task.requested_by.id, self.user.id)
        
        invoice_info.refresh_from_db()
        self.assertEqual(invoice_info.status, 'verified')
    
    def test_submit_verification_failure_odd_invoice_no(self):
        """
        测试：发票号码末位为奇数时，验真失败
        """
        invoice_info = self._create_invoice('20240501')
        
        result = InvoiceVerificationService.submit_verification(
            invoice_info_id=invoice_info.id,
            requested_by=self.user
        )
        
        self.assertFalse(result['success'])
        self.assertEqual(result['message'], '验真失败')
        self.assertEqual(result['invoice_info'].status, 'failed')
        self.assertEqual(result['verification_task'].status, 'failed')
        self.assertIsNotNone(result['verification_task'].completed_at)
        self.assertEqual(result['verification_task'].result_code, 'VERIFY_FAILED')
        
        verification_task = VerificationTask.objects.get(id=result['verification_task'].id)
        self.assertEqual(verification_task.invoice_info.id, invoice_info.id)
        
        invoice_info.refresh_from_db()
        self.assertEqual(invoice_info.status, 'failed')
    
    def test_submit_verification_invoice_not_found(self):
        """
        测试：发票不存在时抛出 InvoiceNotFoundError
        """
        with self.assertRaises(InvoiceNotFoundError) as context:
            InvoiceVerificationService.submit_verification(
                invoice_info_id=999999,
                requested_by=self.user
            )
        
        self.assertEqual(str(context.exception), '发票不存在')
    
    def test_submit_verification_invalid_status_verifying(self):
        """
        测试：发票状态为 verifying 时无法提交验真
        """
        invoice_info = self._create_invoice('20240502', status='verifying')
        
        with self.assertRaises(InvalidStatusError) as context:
            InvoiceVerificationService.submit_verification(
                invoice_info_id=invoice_info.id,
                requested_by=self.user
            )
        
        self.assertEqual(context.exception.current_status, 'verifying')
        self.assertIn('验真中', context.exception.message)
    
    def test_submit_verification_invalid_status_verified(self):
        """
        测试：发票状态为 verified 时无法提交验真
        """
        invoice_info = self._create_invoice('20240502', status='verified')
        
        with self.assertRaises(InvalidStatusError) as context:
            InvoiceVerificationService.submit_verification(
                invoice_info_id=invoice_info.id,
                requested_by=self.user
            )
        
        self.assertEqual(context.exception.current_status, 'verified')
        self.assertIn('已验真', context.exception.message)
    
    def test_submit_verification_invalid_status_archived(self):
        """
        测试：发票状态为 archived 时无法提交验真
        """
        invoice_info = self._create_invoice('20240502', status='archived')
        
        with self.assertRaises(InvalidStatusError) as context:
            InvoiceVerificationService.submit_verification(
                invoice_info_id=invoice_info.id,
                requested_by=self.user
            )
        
        self.assertEqual(context.exception.current_status, 'archived')
        self.assertIn('已归档', context.exception.message)
    
    def test_submit_verification_valid_status_failed(self):
        """
        测试：发票状态为 failed 时可以重新提交验真
        """
        invoice_info = self._create_invoice('20240502', status='failed')
        
        result = InvoiceVerificationService.submit_verification(
            invoice_info_id=invoice_info.id,
            requested_by=self.user
        )
        
        self.assertTrue(result['success'])
        self.assertEqual(result['invoice_info'].status, 'verified')
        
        invoice_info.refresh_from_db()
        self.assertEqual(invoice_info.status, 'verified')
    
    def test_can_submit_verification_valid_statuses(self):
        """
        测试：can_submit_verification 方法对有效状态的判断
        """
        pending_invoice = self._create_invoice('20240502', status='pending', index=0)
        failed_invoice = self._create_invoice('20240503', status='failed', index=1)
        
        can_submit, message = InvoiceVerificationService.can_submit_verification(pending_invoice)
        self.assertTrue(can_submit)
        self.assertIsNone(message)
        
        can_submit, message = InvoiceVerificationService.can_submit_verification(failed_invoice)
        self.assertTrue(can_submit)
        self.assertIsNone(message)
    
    def test_can_submit_verification_invalid_statuses(self):
        """
        测试：can_submit_verification 方法对无效状态的判断
        """
        verifying_invoice = self._create_invoice('20240502', status='verifying', index=0)
        verified_invoice = self._create_invoice('20240503', status='verified', index=1)
        archived_invoice = self._create_invoice('20240504', status='archived', index=2)
        
        can_submit, message = InvoiceVerificationService.can_submit_verification(verifying_invoice)
        self.assertFalse(can_submit)
        self.assertIn('验真中', message)
        
        can_submit, message = InvoiceVerificationService.can_submit_verification(verified_invoice)
        self.assertFalse(can_submit)
        self.assertIn('已验真', message)
        
        can_submit, message = InvoiceVerificationService.can_submit_verification(archived_invoice)
        self.assertFalse(can_submit)
        self.assertIn('已归档', message)
    
    def test_verification_task_created_with_correct_fields(self):
        """
        测试：验真任务创建时的字段正确性
        """
        invoice_info = self._create_invoice('20240502')
        
        result = InvoiceVerificationService.submit_verification(
            invoice_info_id=invoice_info.id,
            requested_by=self.user
        )
        
        task = result['verification_task']
        
        self.assertEqual(task.invoice_info.id, invoice_info.id)
        self.assertEqual(task.requested_by.id, self.user.id)
        self.assertEqual(task.status, 'verified')
        self.assertIsNotNone(task.requested_at)
        self.assertIsNotNone(task.completed_at)
        self.assertIsNotNone(task.result_code)
        self.assertIsNotNone(task.result_message)
        self.assertIsNotNone(task.verifier_response)
        
        self.assertIn('verification_status', task.verifier_response)
        self.assertEqual(task.verifier_response['verification_status'], 'VALID')
