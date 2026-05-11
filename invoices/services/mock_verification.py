from typing import Dict, Any
import random
import datetime


class MockTaxVerificationProvider:
    """
    Mock 税务验真服务提供商
    
    规则：
    - 发票号码末位为偶数时，验真成功
    - 发票号码末位为奇数时，验真失败
    - 模拟真实税务局的响应格式
    """
    
    @staticmethod
    def verify_invoice(invoice_info: Any) -> Dict[str, Any]:
        """
        验证发票
        
        Args:
            invoice_info: InvoiceInfo 模型实例
            
        Returns:
            Dict 包含验证结果
        """
        invoice_no = invoice_info.invoice_no
        
        last_digit = int(invoice_no[-1]) if invoice_no else 0
        is_even = (last_digit % 2 == 0)
        
        if is_even:
            return MockTaxVerificationProvider._create_success_response(invoice_info)
        else:
            return MockTaxVerificationProvider._create_failure_response(invoice_info, last_digit)
    
    @staticmethod
    def _create_success_response(invoice_info: Any) -> Dict[str, Any]:
        """
        创建验真成功的响应
        """
        return {
            'success': True,
            'result_code': 'VERIFY_SUCCESS',
            'result_message': '发票验真成功',
            'verifier_response': {
                'invoice_code': invoice_info.invoice_code,
                'invoice_no': invoice_info.invoice_no,
                'invoice_date': str(invoice_info.invoice_date),
                'amount': float(invoice_info.amount),
                'tax_amount': float(invoice_info.tax_amount),
                'total_amount': float(invoice_info.total_amount),
                'purchaser_name': invoice_info.purchaser_name,
                'purchaser_tax_no': invoice_info.purchaser_tax_no,
                'seller_name': invoice_info.seller_name,
                'seller_tax_no': invoice_info.seller_tax_no,
                'check_code': invoice_info.check_code or f'MOCK-CODE-{random.randint(1000, 9999)}',
                'verification_status': 'VALID',
                'verification_time': datetime.datetime.now().isoformat(),
                'verification_id': f'MOCK-VER-{random.randint(100000, 999999)}',
                'source': 'MOCK_TAX_BUREAU',
                'mock_note': '此为模拟响应，发票号码末位为偶数时返回成功'
            }
        }
    
    @staticmethod
    def _create_failure_response(invoice_info: Any, last_digit: int) -> Dict[str, Any]:
        """
        创建验真失败的响应
        """
        failure_reasons = [
            f'发票信息与税务系统记录不符（末位 {last_digit} 为奇数，模拟失败）',
            '发票状态异常，已作废或红冲',
            '查验次数超限，请稍后再试',
            '发票信息不完整，无法完成验证'
        ]
        
        selected_reason = failure_reasons[last_digit % len(failure_reasons)]
        
        return {
            'success': False,
            'result_code': 'VERIFY_FAILED',
            'result_message': selected_reason,
            'verifier_response': {
                'invoice_code': invoice_info.invoice_code,
                'invoice_no': invoice_info.invoice_no,
                'invoice_date': str(invoice_info.invoice_date),
                'amount': float(invoice_info.amount),
                'verification_status': 'INVALID',
                'failure_reason': selected_reason,
                'error_code': f'ERR-{last_digit:03d}',
                'verification_time': datetime.datetime.now().isoformat(),
                'source': 'MOCK_TAX_BUREAU',
                'mock_note': '此为模拟响应，发票号码末位为奇数时返回失败'
            }
        }
    
    @staticmethod
    def get_verification_status(verification_task: Any) -> Dict[str, Any]:
        """
        查询验真状态（对于异步验真场景）
        
        Args:
            verification_task: VerificationTask 模型实例
            
        Returns:
            Dict 包含状态查询结果
        """
        if verification_task.status in ['verified', 'failed']:
            return {
                'success': True,
                'status': verification_task.status,
                'result_code': verification_task.result_code,
                'result_message': verification_task.result_message,
                'completed_at': verification_task.completed_at.isoformat() if verification_task.completed_at else None,
                'verifier_response': verification_task.verifier_response
            }
        else:
            return {
                'success': True,
                'status': verification_task.status,
                'result_code': 'IN_PROGRESS',
                'result_message': '验真任务处理中，请稍后查询',
                'requested_at': verification_task.requested_at.isoformat() if verification_task.requested_at else None
            }
