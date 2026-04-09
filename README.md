# LIS检验申请互斥实时拦截器

## 项目概述

在医嘱开立时实时检测不可同时计费的检验项目组合，弹出互斥告警，输出检验申请合规Ledger。CSP规则引擎+CLI+Web，纯规则无LLM幻觉风险。

**技术栈**：Python 3.11+ | python-constraint | Click | Flask | pandas

## 核心功能

- **实时互斥检测**：对医嘱中的检验项目组合进行CSP约束求解，检测不可同时计费的组合
- **多维度告警**：根据互斥类型（互斥/包含/替代）和优先级生成不同严重程度的告警
- **Ledger合规报表**：生成符合医院合规要求的违规记录Ledger，支持Markdown/CSV/JSON格式导出
- **CLI工具**：提供命令行工具，支持批量检测、规则管理、报表生成
- **Web界面**：提供可视化的实时拦截界面和Ledger查询
- **RESTful API**：提供完整的API接口，便于集成到现有HIS/EMR系统

## 目录结构

```
lis-mutex-interceptor/
├── .gitignore
├── README.md
├── requirements.txt
├── buymeacoffee.png
├── run.py              # CLI入口脚本
├── run_web.py          # Web服务启动脚本
├── src/
│   ├── __init__.py
│   ├── models.py      # 数据模型
│   ├── data_loader.py # 数据加载
│   ├── engine.py      # CSP互斥检测引擎
│   ├── ledger.py      # Ledger生成器
│   ├── cli.py         # CLI入口
│   └── web.py         # Flask Web应用
├── data/
│   ├── lab_items.csv       # 检验项目数据（48项）
│   ├── mutex_rules.csv     # 互斥规则数据（20条）
│   ├── sample_orders.json  # 示例医嘱数据
│   └── generate_samples.py # 示例数据生成脚本
├── templates/
│   └── index.html     # Web前端页面
└── tests/
    ├── __init__.py
    ├── test_cli.py
    ├── test_web.py
    ├── test_engine.py
    ├── test_models.py
    ├── test_ledger.py
    ├── test_data_loader.py
    └── test_integration.py
```

## 安装指南

### 环境要求

- Python 3.11 或更高版本
- pip 包管理器

### 安装步骤

```bash
# 1. 克隆或下载项目
cd lis-mutex-interceptor

# 2. 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 3. 安装依赖
pip install -r requirements.txt
```

## 快速开始

### CLI使用

```bash
# 检测单条医嘱（JSON字符串）
python run.py detect '{"patient_id":"P001","doctor":"张医生","items":["LB001","LB002"]}'

# 检测单条医嘱（详细模式）
python run.py detect '{"patient_id":"P001","doctor":"张医生","items":["LB001","LB002"]}' -v

# 从文件检测（JSON格式）
python run.py detect --file data/sample_orders.json --format json

# 从文件检测（CSV格式）
python run.py detect --file my_orders.csv --format markdown

# 生成Ledger报表（默认Markdown格式）
python run.py ledger

# 生成Ledger报表（指定格式）
python run.py ledger --format json
python run.py ledger --format csv

# Ledger过滤查询
python run.py ledger --start-date 2026-01-01 --end-date 2026-12-31
python run.py ledger --department 急诊科
python run.py ledger --severity 高
python run.py ledger --doctor 张医生

# 查看所有互斥规则
python run.py rules --show

# 查看与特定项目相关的规则
python run.py rules --item LB001

# 查看检验项目
python run.py items

# 按分类筛选
python run.py items --category 肝功能

# 关键词搜索
python run.py items --search 丙氨酸
```

### Web服务

```bash
# 启动Web服务
python run_web.py
```

启动后访问：
- 前端界面：http://localhost:5000
- 健康检查：http://localhost:5000/health
- API文档：见下方API接口章节

### 生成示例数据

```bash
# 使用内置脚本生成更多示例医嘱数据
python data/generate_samples.py --count 20 --inject-violations
```

## CLI命令详解

### detect - 互斥检测

```bash
python run.py detect [INPUT_JSON] [OPTIONS]

# 选项：
#   --file, -f        输入文件路径（JSON/CSV）
#   --format, -fmt    输出格式：json/markdown/csv（默认json）
#   --output, -o      输出文件路径
#   --verbose, -v     详细输出模式
```

### ledger - Ledger报表生成

```bash
python run.py ledger [OPTIONS]

# 选项：
#   --start-date      开始日期（YYYY-MM-DD）
#   --end-date        结束日期（YYYY-MM-DD）
#   --department      科室过滤
#   --doctor          医生过滤
#   --severity        最低严重程度：高/中/低
#   --format, -fmt    输出格式：json/markdown/csv（默认markdown）
#   --output, -o      输出文件路径
```

### rules - 规则管理

```bash
python run.py rules [OPTIONS]

# 选项：
#   --show, -s        显示所有互斥规则
#   --item, -i        查看与指定项目相关的规则
```

### items - 检验项目查询

```bash
python run.py items [OPTIONS]

# 选项：
#   --category, -c    按分类筛选
#   --search, -s      关键词搜索（匹配代码或名称）
```

## API接口

### 健康检查

```
GET /health
```

响应示例：
```json
{
  "status": "healthy",
  "service": "LIS检验申请互斥实时拦截器",
  "version": "1.0.0"
}
```

---

### 实时拦截检测

```
POST /api/detect
Content-Type: application/json
```

请求示例：
```json
{
  "patient_id": "P001",
  "doctor": "张医生",
  "department": "消化内科",
  "items": ["LB001", "LB002", "LB003"],
  "timestamp": "2026-04-09T10:30:00"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| patient_id | string | 是 | 患者ID |
| doctor | string | 是 | 医生姓名 |
| department | string | 否 | 科室名称，默认空 |
| items | array[string] | 是 | 检验项目代码列表 |
| timestamp | string | 否 | ISO格式时间，默认当前时间 |

响应示例（无违规）：
```json
{
  "violations": [],
  "is_passed": true,
  "message": "检测通过：患者 P001 的医嘱未发现互斥违规"
}
```

响应示例（有违规）：
```json
{
  "violations": [
    {
      "patient_id": "P001",
      "doctor": "张医生",
      "timestamp": "2026-04-09T10:30:00",
      "department": "消化内科",
      "rule_id": "MR001",
      "item_a_code": "LB001",
      "item_b_code": "LB002",
      "item_a_name": "谷丙转氨酶(ALT)",
      "item_b_name": "谷草转氨酶(AST)",
      "reason": "ALT与AST同时检测存在冗余，建议只做一项",
      "priority": 7,
      "severity": "高"
    }
  ],
  "is_passed": false,
  "message": "检测不通过：发现 1 项互斥违规"
}
```

---

### Ledger查询

```
GET /api/ledger
```

查询参数：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| start_date | string | 否 | ISO格式开始日期 |
| end_date | string | 否 | ISO格式结束日期 |
| department | string | 否 | 科室名称过滤 |
| page | integer | 否 | 页码，从1开始，默认1 |
| page_size | integer | 否 | 每页记录数，默认20，最大100 |

响应示例：
```json
{
  "records": [
    {
      "patient_id": "P001",
      "doctor": "张医生",
      "timestamp": "2026-04-09T10:30:00",
      "department": "消化内科",
      "rule_id": "MR001",
      "item_a": "ALT",
      "item_b": "AST",
      "reason": "ALT与AST同时检测存在冗余",
      "severity": "高"
    }
  ],
  "total": 16,
  "page": 1,
  "page_size": 20
}
```

---

### 互斥规则查询

```
GET /api/rules
```

查询参数：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| item_code | string | 否 | 筛选与该项目相关的规则 |

响应示例：
```json
{
  "rules": [
    {
      "rule_id": "MR001",
      "item_a": "LB001",
      "item_b": "LB002",
      "reason": "ALT与AST同时检测存在冗余",
      "priority": 7,
      "mutex_type": "互斥"
    }
  ],
  "total": 1
}
```

---

### 添加互斥规则

```
POST /api/rules
Content-Type: application/json
```

请求示例：
```json
{
  "rule_id": "MR021",
  "item_a": "LB001",
  "item_b": "LB002",
  "reason": "ALT与AST同时检测存在冗余",
  "priority": 5,
  "mutex_type": "互斥"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| rule_id | string | 是 | 规则ID（需唯一） |
| item_a | string | 是 | 项目A代码 |
| item_b | string | 是 | 项目B代码 |
| reason | string | 是 | 互斥原因 |
| priority | integer | 否 | 优先级，默认5 |
| mutex_type | string | 否 | 互斥类型：互斥/包含/替代，默认互斥 |

响应示例：
```json
{
  "success": true,
  "message": "规则 MR021 添加成功",
  "rule": {
    "rule_id": "MR021",
    "item_a": "LB001",
    "item_b": "LB002",
    "reason": "ALT与AST同时检测存在冗余",
    "priority": 5,
    "mutex_type": "互斥"
  }
}
```

---

### 检验项目查询

```
GET /api/items
```

查询参数：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| category | string | 否 | 按分类筛选 |
| search | string | 否 | 关键词搜索（匹配代码或名称） |

响应示例：
```json
{
  "items": [
    {
      "item_code": "LB001",
      "name": "谷丙转氨酶(ALT)",
      "category": "肝功能",
      "price": 5.0,
      "unit": "U/L"
    }
  ],
  "total": 48
}
```

## 互斥规则说明

本系统内置20条互斥规则，覆盖以下场景：

| 规则ID | 检验项目A | 检验项目B | 互斥原因 | 优先级 |
|--------|-----------|-----------|----------|--------|
| MR001 | ALT | AST | ALT与AST同时检测存在冗余 | 7 |
| MR003 | FPG | 2hPG | 血糖检测项目组合冗余 | 6 |
| MR004 | AMY | LPS | 胰腺功能检测组合冗余 | 7 |
| MR005 | TG | TC | 血脂检测项目组合冗余 | 5 |
| MR006 | HDL | LDL | 血脂检测项目组合冗余 | 5 |
| ... | ... | ... | ... | ... |

完整规则列表请运行：`python run.py rules --show`

### 互斥类型

- **互斥（MUTUAL）**：两个项目不可同时计费
- **包含（CONTAIN）**：A项目已包含B项目，B项目不可单独计费
- **替代（REPLACE）**：A项目可替代B项目，不可同时计费

### 严重程度

根据优先级自动计算：
- **高**：优先级 6-10
- **中**：优先级 3-5
- **低**：优先级 1-2

## 适用场景

| 角色 | 使用场景 |
|------|----------|
| 信息科 | 维护检验互斥规则，确保计费系统合规 |
| 医保办 | 监控互斥项目计费情况，减少违规扣款 |
| 质控办 | 生成合规报表，满足监管要求 |
| 医生站 | 开立医嘱时实时拦截，避免违规计费 |

## 界面预览

<!-- 截图待补充 -->

> **截图占位符**：Web界面截图将在后续补充。
>
> 界面包含以下功能模块：
> - 检验项目选择（多选下拉）
> - 医嘱信息填写（患者ID、医生、科室）
> - 实时检测结果展示
> - 违规记录Ledger表格
> - 分页与筛选控件
> - CSV/Markdown导出按钮

## 开发指南

### 运行测试

```bash
# 运行所有测试
pytest

# 运行指定测试文件
pytest tests/test_engine.py -v

# 运行并显示覆盖率
pytest --cov=src tests/
```

### 项目结构说明

- `src/models.py` - 数据模型定义（LabItem, MutexRule, ViolationRecord）
- `src/data_loader.py` - CSV/JSON数据加载与持久化
- `src/engine.py` - CSP约束求解引擎（基于python-constraint）
- `src/ledger.py` - Ledger报表生成器
- `src/cli.py` - Click命令行接口
- `src/web.py` - Flask Web应用与REST API

### 添加新互斥规则

**方式一：编辑CSV**

编辑 `data/mutex_rules.csv`，添加新行：
```csv
rule_id,item_a_code,item_b_code,reason,priority,mutex_type
MR021,LB001,LB002,新互斥原因,5,互斥
```

**方式二：通过API**

```bash
curl -X POST http://localhost:5000/api/rules \
  -H "Content-Type: application/json" \
  -d '{
    "rule_id": "MR021",
    "item_a": "LB001",
    "item_b": "LB002",
    "reason": "ALT与AST同时检测存在冗余",
    "priority": 5
  }'
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
