# LIS Test Order Mutex Real-Time Interceptor

## Project Overview

Real-time detection of non-billable laboratory test combinations during order entry, with mutex alerts and compliant Ledger reports. CSP rule engine + CLI + Web, pure rules with no LLM hallucination risk.

**Tech Stack**: Python 3.11+ | python-constraint | Click | Flask | pandas

## Core Features

- **Real-time Mutex Detection**: CSP constraint solving for laboratory test combinations to detect non-billable pairs
- **Multi-dimensional Alerts**: Generate alerts of different severity levels based on mutex type (mutex/contain/replace) and priority
- **Ledger Compliance Reports**: Generate violation record Ledgers meeting hospital compliance requirements, exportable in Markdown/CSV/JSON formats
- **CLI Tool**: Command-line tool supporting batch detection, rule management, and report generation
- **Web Interface**: Visual real-time interception interface and Ledger query
- **RESTful API**: Complete API interface for integration with existing HIS/EMR systems

## Directory Structure

```
lis-mutex-interceptor/
├── .gitignore
├── README.md
├── requirements.txt
├── buymeacoffee.png
├── run.py              # CLI entry script
├── run_web.py          # Web service startup script
├── src/
│   ├── __init__.py
│   ├── models.py      # Data models
│   ├── data_loader.py # Data loading
│   ├── engine.py      # CSP mutex detection engine
│   ├── ledger.py      # Ledger generator
│   ├── cli.py         # CLI entry
│   └── web.py         # Flask Web application
├── data/
│   ├── lab_items.csv       # Laboratory test items (48 items)
│   ├── mutex_rules.csv     # Mutex rules (20 rules)
│   ├── sample_orders.json  # Sample order data
│   └── generate_samples.py # Sample data generation script
├── templates/
│   └── index.html     # Web frontend page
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

## Installation Guide

### Environment Requirements

- Python 3.11 or higher
- pip package manager

### Installation Steps

```bash
# 1. Clone or download the project
cd lis-mutex-interceptor

# 2. Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or venv\Scripts\activate  # Windows

# 3. Install dependencies
pip install -r requirements.txt
```

## Quick Start

### CLI Usage

```bash
# Detect single order (JSON string)
python run.py detect '{"patient_id":"P001","doctor":"ZhangDoctor","items":["LB001","LB002"]}'

# Detect single order (verbose mode)
python run.py detect '{"patient_id":"P001","doctor":"ZhangDoctor","items":["LB001","LB002"]}' -v

# Detect from file (JSON format)
python run.py detect --file data/sample_orders.json --format json

# Detect from file (CSV format)
python run.py detect --file my_orders.csv --format markdown

# Generate Ledger report (default Markdown format)
python run.py ledger

# Generate Ledger report (specify format)
python run.py ledger --format json
python run.py ledger --format csv

# Ledger filter queries
python run.py ledger --start-date 2026-01-01 --end-date 2026-12-31
python run.py ledger --department "Emergency"
python run.py ledger --severity high
python run.py ledger --doctor ZhangDoctor

# View all mutex rules
python run.py rules --show

# View rules related to specific item
python run.py rules --item LB001

# View laboratory items
python run.py items

# Filter by category
python run.py items --category "Liver Function"

# Keyword search
python run.py items --search "Alanine"
```

### Web Service

```bash
# Start web service
python run_web.py
```

After startup, access:
- Frontend interface: http://localhost:5000
- Health check: http://localhost:5000/health
- API documentation: See API endpoints section below

### Generate Sample Data

```bash
# Use built-in script to generate more sample order data
python data/generate_samples.py --count 20 --inject-violations
```

## CLI Commands

### detect - Mutex Detection

```bash
python run.py detect [INPUT_JSON] [OPTIONS]

# Options:
#   --file, -f        Input file path (JSON/CSV)
#   --format, -fmt    Output format: json/markdown/csv (default json)
#   --output, -o      Output file path
#   --verbose, -v     Verbose output mode
```

### ledger - Ledger Report Generation

```bash
python run.py ledger [OPTIONS]

# Options:
#   --start-date      Start date (YYYY-MM-DD)
#   --end-date        End date (YYYY-MM-DD)
#   --department      Department filter
#   --doctor          Doctor filter
#   --severity        Minimum severity: high/medium/low
#   --format, -fmt    Output format: json/markdown/csv (default markdown)
#   --output, -o      Output file path
```

### rules - Rule Management

```bash
python run.py rules [OPTIONS]

# Options:
#   --show, -s        Display all mutex rules
#   --item, -i        View rules related to specified item
```

### items - Laboratory Item Query

```bash
python run.py items [OPTIONS]

# Options:
#   --category, -c    Filter by category
#   --search, -s       Keyword search (match code or name)
```

## API Endpoints

### Health Check

```
GET /health
```

Response example:
```json
{
  "status": "healthy",
  "service": "LIS Test Order Mutex Real-Time Interceptor",
  "version": "1.0.0"
}
```

---

### Real-time Interception Detection

```
POST /api/detect
Content-Type: application/json
```

Request example:
```json
{
  "patient_id": "P001",
  "doctor": "ZhangDoctor",
  "department": "Gastroenterology",
  "items": ["LB001", "LB002", "LB003"],
  "timestamp": "2026-04-09T10:30:00"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| patient_id | string | Yes | Patient ID |
| doctor | string | Yes | Doctor name |
| department | string | No | Department name, default empty |
| items | array[string] | Yes | List of laboratory test item codes |
| timestamp | string | No | ISO format timestamp, default current time |

Response example (no violations):
```json
{
  "violations": [],
  "is_passed": true,
  "message": "Detection passed: No mutex violations found for patient P001"
}
```

Response example (violations found):
```json
{
  "violations": [
    {
      "patient_id": "P001",
      "doctor": "ZhangDoctor",
      "timestamp": "2026-04-09T10:30:00",
      "department": "Gastroenterology",
      "rule_id": "MR001",
      "item_a_code": "LB001",
      "item_b_code": "LB002",
      "item_a_name": "Alanine Aminotransferase (ALT)",
      "item_b_name": "Aspartate Aminotransferase (AST)",
      "reason": "Redundancy exists when ALT and AST are tested simultaneously, recommend testing only one",
      "priority": 7,
      "severity": "High"
    }
  ],
  "is_passed": false,
  "message": "Detection failed: Found 1 mutex violation"
}
```

---

### Ledger Query

```
GET /api/ledger
```

Query parameters:

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| start_date | string | No | ISO format start date |
| end_date | string | No | ISO format end date |
| department | string | No | Department name filter |
| page | integer | No | Page number, starting from 1, default 1 |
| page_size | integer | No | Records per page, default 20, max 100 |

Response example:
```json
{
  "records": [
    {
      "patient_id": "P001",
      "doctor": "ZhangDoctor",
      "timestamp": "2026-04-09T10:30:00",
      "department": "Gastroenterology",
      "rule_id": "MR001",
      "item_a": "ALT",
      "item_b": "AST",
      "reason": "Redundancy when ALT and AST are tested simultaneously",
      "severity": "High"
    }
  ],
  "total": 16,
  "page": 1,
  "page_size": 20
}
```

---

### Mutex Rules Query

```
GET /api/rules
```

Query parameters:

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| item_code | string | No | Filter rules related to this item |

Response example:
```json
{
  "rules": [
    {
      "rule_id": "MR001",
      "item_a": "LB001",
      "item_b": "LB002",
      "reason": "Redundancy when ALT and AST are tested simultaneously",
      "priority": 7,
      "mutex_type": "Mutex"
    }
  ],
  "total": 1
}
```

---

### Add Mutex Rule

```
POST /api/rules
Content-Type: application/json
```

Request example:
```json
{
  "rule_id": "MR021",
  "item_a": "LB001",
  "item_b": "LB002",
  "reason": "Redundancy when ALT and AST are tested simultaneously",
  "priority": 5,
  "mutex_type": "Mutex"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| rule_id | string | Yes | Rule ID (must be unique) |
| item_a | string | Yes | Item A code |
| item_b | string | Yes | Item B code |
| reason | string | Yes | Reason for mutex |
| priority | integer | No | Priority, default 5 |
| mutex_type | string | No | Mutex type: Mutex/Contain/Replace, default Mutex |

Response example:
```json
{
  "success": true,
  "message": "Rule MR021 added successfully",
  "rule": {
    "rule_id": "MR021",
    "item_a": "LB001",
    "item_b": "LB002",
    "reason": "Redundancy when ALT and AST are tested simultaneously",
    "priority": 5,
    "mutex_type": "Mutex"
  }
}
```

---

### Laboratory Items Query

```
GET /api/items
```

Query parameters:

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| category | string | No | Filter by category |
| search | string | No | Keyword search (match code or name) |

Response example:
```json
{
  "items": [
    {
      "item_code": "LB001",
      "name": "Alanine Aminotransferase (ALT)",
      "category": "Liver Function",
      "price": 5.0,
      "unit": "U/L"
    }
  ],
  "total": 48
}
```

## Mutex Rules

The system includes 20 built-in mutex rules covering the following scenarios:

| Rule ID | Test Item A | Test Item B | Reason | Priority |
|---------|-------------|-------------|--------|----------|
| MR001 | ALT | AST | Redundancy when ALT and AST are tested simultaneously | 7 |
| MR003 | FPG | 2hPG | Blood glucose test combination redundancy | 6 |
| MR004 | AMY | LPS | Pancreatic function test combination redundancy | 7 |
| MR005 | TG | TC | Blood lipid test combination redundancy | 5 |
| MR006 | HDL | LDL | Blood lipid test combination redundancy | 5 |
| ... | ... | ... | ... | ... |

For the complete rule list, run: `python run.py rules --show`

### Mutex Types

- **Mutex (MUTUAL)**: Two items cannot be billed simultaneously
- **Contain (CONTAIN)**: Item A already contains Item B, Item B cannot be billed separately
- **Replace (REPLACE)**: Item A can replace Item B, cannot be billed simultaneously

### Severity Levels

Automatically calculated based on priority:
- **High**: Priority 6-10
- **Medium**: Priority 3-5
- **Low**: Priority 1-2

## Use Cases

| Role | Use Case |
|------|----------|
| IT Department | Maintain laboratory mutex rules, ensure billing system compliance |
| Medical Insurance Office | Monitor mutex item billing to reduce compliance violations and deductions |
| Quality Control Office | Generate compliance reports to meet regulatory requirements |
| Doctor Station | Real-time interception during order entry to avoid non-compliant billing |

## Interface Preview

<!-- Screenshots to be added -->

> **Screenshot placeholder**: Web interface screenshots will be added later.
>
> The interface includes the following functional modules:
> - Laboratory item selection (multi-select dropdown)
> - Order information input (Patient ID, Doctor, Department)
> - Real-time detection results display
> - Violation record Ledger table
> - Pagination and filter controls
> - CSV/Markdown export buttons

## Development Guide

### Running Tests

```bash
# Run all tests
pytest

# Run specified test file
pytest tests/test_engine.py -v

# Run with coverage
pytest --cov=src tests/
```

### Project Structure

- `src/models.py` - Data model definitions (LabItem, MutexRule, ViolationRecord)
- `src/data_loader.py` - CSV/JSON data loading and persistence
- `src/engine.py` - CSP constraint solving engine (based on python-constraint)
- `src/ledger.py` - Ledger report generator
- `src/cli.py` - Click command-line interface
- `src/web.py` - Flask Web application and REST API

### Adding New Mutex Rules

**Method 1: Edit CSV**

Edit `data/mutex_rules.csv`, add new row:
```csv
rule_id,item_a_code,item_b_code,reason,priority,mutex_type
MR021,LB001,LB002,New mutex reason,5,互斥
```

**Method 2: Via API**

```bash
curl -X POST http://localhost:5000/api/rules \
  -H "Content-Type: application/json" \
  -d '{
    "rule_id": "MR021",
    "item_a": "LB001",
    "item_b": "LB002",
    "reason": "Redundancy when ALT and AST are tested simultaneously",
    "priority": 5
  }'
```
