# 电子发票验真与税务归档系统 - MVP 后端

基于 Python + Django REST Framework + PostgreSQL 的电子发票验真与税务归档系统 MVP 版本。

## 功能特性

### 核心闭环流程
1. **员工上传**：上传发票文件和票面字段
2. **重复检测**：按 `invoice_code + invoice_no + amount` 进行重复拦截
3. **Mock 验真**：财务人员触发 Mock 验真服务
4. **发票归档**：验真成功后归入税务期间目录
5. **下载审计**：下载发票时记录访问日志

### 企业级特征
- **重复发票拦截**：上传时自动检测重复发票，直接拒绝创建
- **文件访问审计**：所有操作（上传、查看、下载、验真、归档）均记录访问日志

## 技术栈

- **框架**：Django 4.2 + Django REST Framework 3.15
- **数据库**：PostgreSQL 15（容器内置）
- **容器化**：Docker 单文件交付
- **其他**：python-dateutil, django-environ, gunicorn

## 快速开始（Docker 单文件方式）

### 1. 构建镜像

```bash
docker build -t einvoice-verification-074 .
```

### 2. 运行容器

```bash
docker run -d -p 18074:8000 --name docker-question-074 einvoice-verification-074
```

### 3. 验证服务

```bash
# 烟测登录接口
curl -s -X POST http://127.0.0.1:18074/api/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "password123"}'

# 验证 git baseline
docker exec docker-question-074 git status --short
```

服务启动后会自动完成：PostgreSQL 初始化 → 数据库迁移 → 种子数据导入 → gunicorn 启动。

### 访问地址

- API 地址：http://127.0.0.1:18074/api/
- Django Admin：http://127.0.0.1:18074/admin/

## 默认账号

执行 `seed_data` 命令后会创建以下默认账号：

| 用户名 | 密码 | 角色 | 说明 |
|--------|------|------|------|
| `admin` | `password123` | tax_admin | 超级管理员 |
| `finance1` | `password123` | finance | 财务人员 |
| `uploader1` | `password123` | uploader | 普通员工（市场部） |
| `uploader2` | `password123` | uploader | 普通员工（研发部） |
| `auditor1` | `password123` | auditor | 审计人员 |

## Mock 验真服务说明

### 验真规则
Mock Tax Verification Provider 按以下规则返回验真结果：

- **发票号码末位为偶数** → 验真 **成功**
- **发票号码末位为奇数** → 验真 **失败**

### 示例
| 发票号码 | 末位 | 验真结果 |
|----------|------|----------|
| 12345678 | 8 (偶) | 成功 |
| 87654321 | 1 (奇) | 失败 |
| 00000000 | 0 (偶) | 成功 |

## 统一认证方式：Token Authentication

### 获取 Token

```bash
curl -X POST http://127.0.0.1:18074/api/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "uploader1", "password": "password123"}'
```

### 使用 Token 调用其他接口

```bash
curl -X POST http://127.0.0.1:18074/api/invoices/upload/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Token <你的token值>" \
  -d '{...}'
```

## API 接口 (10个)

| 接口 | 方法 | 路径 | 说明 |
|------|------|------|------|
| 登录 | POST | `/api/login/` | 用户登录 |
| 上传发票 | POST | `/api/invoices/upload/` | 上传发票元数据和文件路径 |
| 发票列表 | GET | `/api/invoices/` | 发票列表，支持分页过滤 |
| 发票详情 | GET | `/api/invoices/<id>/` | 发票详情 |
| 提交验真 | POST | `/api/verification/submit/` | 触发 Mock 验真 |
| 查询验真结果 | GET | `/api/verification/result/<task_id>/` | 查询验真任务结果 |
| 归档发票 | POST | `/api/invoices/archive/` | 将验真成功的发票归档 |
| 归档目录列表 | GET | `/api/archive-folders/` | 税务期间目录列表 |
| 下载发票 Mock | GET | `/api/invoices/<id>/download/` | Mock 下载接口，记录访问日志 |
| 访问日志查询 | GET | `/api/access-logs/` | 访问日志列表，支持过滤 |

## 完整验收流程

### 步骤 1：使用 uploader1 登录获取 Token

```bash
LOGIN_RESPONSE=$(curl -s -X POST http://127.0.0.1:18074/api/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "uploader1", "password": "password123"}')

UPLOADER_TOKEN=$(echo $LOGIN_RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin)['token'])")

echo "Uploader Token: $UPLOADER_TOKEN"
```

### 步骤 2：上传一张发票（发票号码末位为偶数，确保验真成功）

```bash
UPLOAD_RESPONSE=$(curl -s -X POST http://127.0.0.1:18074/api/invoices/upload/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Token $UPLOADER_TOKEN" \
  -d '{
    "file_path": "/data/invoices/test_invoice_001.pdf",
    "file_name": "增值税电子普通发票_20240501_001.pdf",
    "file_type": "pdf",
    "file_size": 102400,
    "invoice_code": "091002300111",
    "invoice_no": "12345678",
    "invoice_type": "electronic_ordinary",
    "invoice_date": "2024-05-01",
    "amount": "1000.00",
    "tax_amount": "60.00",
    "total_amount": "1060.00",
    "purchaser_name": "某某科技有限公司",
    "purchaser_tax_no": "91110108MA00G1H123",
    "seller_name": "某某贸易有限公司",
    "seller_tax_no": "91310106MA1FY4K456",
    "check_code": "1234567890",
    "remark": "办公用品采购"
  }')

INVOICE_ID=$(echo $UPLOAD_RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin)['invoice']['id'])")

echo "发票 ID: $INVOICE_ID"
```

### 步骤 3：重复上传被拦截

```bash
DUPLICATE_RESPONSE=$(curl -s -w "\n%{http_code}" -X POST http://127.0.0.1:18074/api/invoices/upload/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Token $UPLOADER_TOKEN" \
  -d '{
    "file_path": "/data/invoices/duplicate_invoice.pdf",
    "file_name": "重复发票.pdf",
    "file_type": "pdf",
    "invoice_code": "091002300111",
    "invoice_no": "12345678",
    "invoice_type": "electronic_ordinary",
    "invoice_date": "2024-05-01",
    "amount": "1000.00",
    "tax_amount": "60.00",
    "total_amount": "1060.00",
    "purchaser_name": "某某科技有限公司",
    "purchaser_tax_no": "91110108MA00G1H123",
    "seller_name": "某某贸易有限公司",
    "seller_tax_no": "91310106MA1FY4K456"
  }')

echo "重复上传响应: $DUPLICATE_RESPONSE"
```

### 步骤 4：使用 finance1 账号登录并提交验真

```bash
FINANCE_LOGIN_RESPONSE=$(curl -s -X POST http://127.0.0.1:18074/api/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "finance1", "password": "password123"}')

FINANCE_TOKEN=$(echo $FINANCE_LOGIN_RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin)['token'])")

VERIFY_RESPONSE=$(curl -s -X POST http://127.0.0.1:18074/api/verification/submit/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Token $FINANCE_TOKEN" \
  -d "{\"invoice_info_id\": $INVOICE_ID}")

echo "验真响应: $VERIFY_RESPONSE"
```

### 步骤 5：归档发票

```bash
ARCHIVE_RESPONSE=$(curl -s -X POST http://127.0.0.1:18074/api/invoices/archive/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Token $FINANCE_TOKEN" \
  -d "{\"invoice_info_id\": $INVOICE_ID, \"archive_folder_id\": 1}")

echo "归档响应: $ARCHIVE_RESPONSE"
```

### 步骤 6：下载发票并查看访问日志

```bash
curl -s http://127.0.0.1:18074/api/invoices/$INVOICE_ID/download/ \
  -H "Authorization: Token $FINANCE_TOKEN"

LOGS_RESPONSE=$(curl -s "http://127.0.0.1:18074/api/access-logs/?invoice_info_id=$INVOICE_ID" \
  -H "Authorization: Token $FINANCE_TOKEN")

echo "访问日志: $LOGS_RESPONSE"
```

## 注意事项

1. **Mock 服务**：本项目不接入真实税务局、OCR、OFD 解析或对象存储，所有验真均为 Mock 实现
2. **文件上传**：上传接口仅接受文件路径字符串，不处理实际文件上传
3. **角色权限**：MVP 版本未实现细粒度权限控制，所有登录用户均可访问所有接口
4. **验真规则**：Mock 验真按发票号码末位奇偶判断，生产环境需替换为真实税务局接口

## License

MIT
