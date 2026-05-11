"""
发票验真视图层回归测试
测试 VerificationSubmitView 接口的兼容性
确保接口路径、返回结构和状态码与重构前完全兼容
"""
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from invoices.models import InvoiceInfo, InvoiceFile, VerificationTask, AccessLog

User = get_user_model()


class VerificationSubmitViewRegressionTestCase(TestCase):
    """
    VerificationSubmitView 回归测试用例
    确保接口路径、返回结构和状态码保持兼容
    """
    
    def setUp(self):
        """
        测试前置准备
        """
        self.client = APIClient()
        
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
        
        self.client.login(username='test_finance', password='testpass123')
        
        self.url = reverse('verification-submit')
    
    def _create_invoice(self, invoice_no, status='pending'):
        """
        辅助方法：创建发票信息
        """
        return InvoiceInfo.objects.create(
            invoice_file=self.invoice_file,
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
    
    def test_url_path_compatibility(self):
        """
        测试：接口路径兼容性
        确保 URL 路径为 /api/verification/submit/
        """
        expected_url = '/api/verification/submit/'
        self.assertEqual(self.url, expected_url)
    
    def test_verification_success_response_structure(self):
        """
        测试：验真成功时的响应结构兼容性
        确保返回结构包含 message 和 verification_task
        """
        invoice_info = self._create_invoice('20240502')
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.json()
        
        self.assertIn('message', data)
        self.assertIn('verification_task', data)
        self.assertEqual(data['message'], '验真成功')
        
        task_data = data['verification_task']
        self.assertIn('id', task_data)
        self.assertIn('status', task_data)
        self.assertIn('status_display', task_data)
        self.assertIn('result_code', task_data)
        self.assertIn('result_message', task_data)
        self.assertIn('verifier_response', task_data)
        self.assertIn('requested_at', task_data)
        self.assertIn('completed_at', task_data)
        
        self.assertEqual(task_data['status'], 'verified')
        self.assertEqual(task_data['result_code'], 'VERIFY_SUCCESS')
        
        invoice_info.refresh_from_db()
        self.assertEqual(invoice_info.status, 'verified')
        
        verification_task = VerificationTask.objects.get(id=task_data['id'])
        self.assertEqual(verification_task.status, 'verified')
        self.assertEqual(verification_task.invoice_info.id, invoice_info.id)
        self.assertEqual(verification_task.requested_by.id, self.user.id)
    
    def test_verification_failure_response_structure(self):
        """
        测试：验真失败时的响应结构兼容性
        确保返回结构包含 message 和 verification_task
        """
        invoice_info = self._create_invoice('20240501')
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.json()
        
        self.assertIn('message', data)
        self.assertIn('verification_task', data)
        self.assertEqual(data['message'], '验真失败')
        
        task_data = data['verification_task']
        self.assertEqual(task_data['status'], 'failed')
        self.assertEqual(task_data['result_code'], 'VERIFY_FAILED')
        
        invoice_info.refresh_from_db()
        self.assertEqual(invoice_info.status, 'failed')
        
        verification_task = VerificationTask.objects.get(id=task_data['id'])
        self.assertEqual(verification_task.status, 'failed')
    
    def test_invoice_not_found_response(self):
        """
        测试：发票不存在时的响应兼容性
        确保返回 404 状态码和正确的错误结构
        """
        response = self.client.post(
            self.url,
            {'invoice_info_id': 999999},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        
        data = response.json()
        self.assertIn('error', data)
        self.assertEqual(data['error'], '发票不存在')
    
    def test_invalid_status_response(self):
        """
        测试：状态错误时的响应兼容性
        确保返回 400 状态码和正确的错误结构
        """
        invoice_info = self._create_invoice('20240502', status='verified')
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        data = response.json()
        self.assertIn('error', data)
        self.assertIn('message', data)
        self.assertEqual(data['error'], '状态错误')
        self.assertIn('已验真', data['message'])
    
    def test_invalid_status_verifying_response(self):
        """
        测试：验真中状态的响应兼容性
        """
        invoice_info = self._create_invoice('20240502', status='verifying')
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        data = response.json()
        self.assertEqual(data['error'], '状态错误')
        self.assertIn('验真中', data['message'])
    
    def test_invalid_status_archived_response(self):
        """
        测试：已归档状态的响应兼容性
        """
        invoice_info = self._create_invoice('20240502', status='archived')
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        data = response.json()
        self.assertEqual(data['error'], '状态错误')
        self.assertIn('已归档', data['message'])
    
    def test_failed_status_can_retry(self):
        """
        测试：验真失败状态可以重新提交验真
        """
        invoice_info = self._create_invoice('20240502', status='failed')
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        data = response.json()
        self.assertEqual(data['message'], '验真成功')
        self.assertEqual(data['verification_task']['status'], 'verified')
        
        invoice_info.refresh_from_db()
        self.assertEqual(invoice_info.status, 'verified')
    
    def test_authentication_required(self):
        """
        测试：需要认证才能访问接口
        """
        self.client.logout()
        
        invoice_info = self._create_invoice('20240502')
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_invalid_request_data(self):
        """
        测试：无效请求数据的响应
        """
        response = self.client.post(
            self.url,
            {'invalid_field': 123},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    
    def test_verification_task_serializer_fields(self):
        """
        测试：verification_task 序列化字段的完整性
        """
        invoice_info = self._create_invoice('20240502')
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        task_data = response.json()['verification_task']
        
        expected_fields = [
            'id', 'invoice_info', 'requested_by', 'status', 'status_display',
            'result_code', 'result_message', 'verifier_response',
            'requested_at', 'completed_at'
        ]
        
        for field in expected_fields:
            self.assertIn(field, task_data, f'缺少字段: {field}')
        
        self.assertIn('invoice_info', task_data)
        self.assertIn('id', task_data['invoice_info'])
        self.assertIn('invoice_code', task_data['invoice_info'])
        self.assertIn('invoice_no', task_data['invoice_info'])
        
        self.assertIn('requested_by', task_data)
        self.assertEqual(task_data['requested_by']['username'], self.user.username)
    
    def test_access_log_created(self):
        """
        测试：访问日志是否正确创建
        """
        invoice_info = self._create_invoice('20240502')
        
        initial_log_count = AccessLog.objects.filter(
            invoice_info=invoice_info,
            action='verify'
        ).count()
        
        response = self.client.post(
            self.url,
            {'invoice_info_id': invoice_info.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        final_log_count = AccessLog.objects.filter(
            invoice_info=invoice_info,
            action='verify'
        ).count()
        
        self.assertGreater(final_log_count, initial_log_count)
        
        logs = AccessLog.objects.filter(
            invoice_info=invoice_info,
            action='verify'
        ).order_by('-created_at')
        
        self.assertTrue(any('验真完成' in log.description for log in logs))
