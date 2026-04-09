"""Flask Web应用测试"""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from src.web import create_app


@pytest.fixture
def app():
    """创建Flask测试应用"""
    # 获取项目根目录
    project_root = Path(__file__).parent.parent
    app = create_app(template_folder=str(project_root / "templates"))
    app.config["TESTING"] = True
    return app


@pytest.fixture
def client(app):
    """创建测试客户端"""
    return app.test_client()


class TestHealthEndpoint:
    """测试健康检查端点"""

    def test_health(self, client):
        """测试 /health 返回健康状态"""
        response = client.get("/health")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["status"] == "healthy"
        assert "service" in data
        assert "version" in data

    def test_root_redirect(self, client):
        """测试根路由重定向到 /index"""
        response = client.get("/")
        assert response.status_code == 302
        assert "/index" in response.location


class TestDetectAPI:
    """测试 /api/detect POST 端点"""

    def test_detect_success_no_violation(self, client):
        """测试检测通过 - 无违规"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "P001",
                "doctor": "张三",
                "department": "消化内科",
                "items": ["LB001", "LB004"]  # 无互斥
            }),
            content_type="application/json"
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["is_passed"] is True
        assert data["violations"] == []
        assert "检测通过" in data["message"]

    def test_detect_success_with_violation(self, client):
        """测试检测不通过 - 有违规"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "P002",
                "doctor": "李医生",
                "department": "肝胆外科",
                "items": ["LB001", "LB002"]  # 互斥：AST与ALT
            }),
            content_type="application/json"
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["is_passed"] is False
        assert len(data["violations"]) > 0
        assert "检测不通过" in data["message"]

    def test_detect_missing_patient_id(self, client):
        """测试缺少 patient_id"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "doctor": "张三",
                "items": ["LB001"]
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["is_passed"] is False
        assert "patient_id" in data["message"]

    def test_detect_missing_doctor(self, client):
        """测试缺少 doctor"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "P001",
                "items": ["LB001"]
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["is_passed"] is False
        assert "doctor" in data["message"]

    def test_detect_missing_items(self, client):
        """测试缺少 items"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "P001",
                "doctor": "张三"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["is_passed"] is False
        assert "items" in data["message"]

    def test_detect_items_not_array(self, client):
        """测试 items 不是数组"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "P001",
                "doctor": "张三",
                "items": "LB001"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["is_passed"] is False
        assert "数组" in data["message"]

    def test_detect_empty_body(self, client):
        """测试空请求体"""
        response = client.post(
            "/api/detect",
            data="",
            content_type="application/json"
        )
        assert response.status_code == 400

    def test_detect_invalid_timestamp(self, client):
        """测试无效的时间戳格式"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "P001",
                "doctor": "张三",
                "items": ["LB001"],
                "timestamp": "invalid-timestamp"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert "timestamp" in data["message"]

    def test_detect_multiple_violations(self, client):
        """测试多个违规"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "P003",
                "doctor": "王医生",
                "department": "急诊科",
                "items": ["LB016", "LB017", "LB025", "LB026"]  # 多组互斥
            }),
            content_type="application/json"
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["is_passed"] is False
        assert len(data["violations"]) >= 2


class TestLedgerAPI:
    """测试 /api/ledger GET 端点"""

    def test_ledger_default(self, client):
        """测试默认查询"""
        response = client.get("/api/ledger")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "records" in data
        assert "total" in data
        assert "page" in data
        assert "page_size" in data

    def test_ledger_pagination(self, client):
        """测试分页参数"""
        response = client.get("/api/ledger?page=1&page_size=10")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["page"] == 1
        assert data["page_size"] == 10

    def test_ledger_invalid_page(self, client):
        """测试无效页码（自动修正）"""
        response = client.get("/api/ledger?page=0")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["page"] == 1  # 自动修正为1

    def test_ledger_page_size_limit(self, client):
        """测试分页大小上限"""
        response = client.get("/api/ledger?page_size=200")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["page_size"] == 100  # 自动修正为上限

    def test_ledger_date_filter(self, client):
        """测试日期过滤"""
        response = client.get("/api/ledger?start_date=2026-01-01&end_date=2026-12-31")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "records" in data

    def test_ledger_invalid_start_date(self, client):
        """测试无效开始日期"""
        response = client.get("/api/ledger?start_date=invalid")
        assert response.status_code == 400
        data = json.loads(response.data)
        assert "error" in data

    def test_ledger_invalid_end_date(self, client):
        """测试无效结束日期"""
        response = client.get("/api/ledger?end_date=invalid")
        assert response.status_code == 400
        data = json.loads(response.data)
        assert "error" in data

    def test_ledger_department_filter(self, client):
        """测试科室过滤"""
        response = client.get("/api/ledger?department=消化内科")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "records" in data


class TestRulesAPI:
    """测试 /api/rules GET/POST 端点"""

    def test_get_rules(self, client):
        """测试获取所有规则"""
        response = client.get("/api/rules")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "rules" in data
        assert "total" in data
        assert len(data["rules"]) > 0

    def test_get_rules_filter_by_item(self, client):
        """测试按项目筛选规则"""
        response = client.get("/api/rules?item_code=LB001")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "rules" in data
        # LB001 相关的规则应该被筛选出来
        for rule in data["rules"]:
            assert rule["item_a"] == "LB001" or rule["item_b"] == "LB001"

    def test_get_rules_no_result(self, client):
        """测试筛选不存在的项目"""
        response = client.get("/api/rules?item_code=NOTEXIST")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["total"] == 0

    def test_add_rule_success(self, client):
        """测试添加新规则成功"""
        response = client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": "TEST_RULE_001",
                "item_a": "LB001",
                "item_b": "LB003",
                "reason": "测试互斥规则",
                "priority": 5,
                "mutex_type": "互斥"
            }),
            content_type="application/json"
        )
        assert response.status_code == 201
        data = json.loads(response.data)
        assert data["success"] is True
        assert data["rule"]["rule_id"] == "TEST_RULE_001"

    def test_add_rule_missing_rule_id(self, client):
        """测试添加规则缺少 rule_id"""
        response = client.post(
            "/api/rules",
            data=json.dumps({
                "item_a": "LB001",
                "item_b": "LB003",
                "reason": "测试"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["success"] is False
        assert "rule_id" in data["message"]

    def test_add_rule_missing_item_a(self, client):
        """测试添加规则缺少 item_a"""
        response = client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": "TEST_RULE_002",
                "item_b": "LB003",
                "reason": "测试"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["success"] is False
        assert "item_a" in data["message"]

    def test_add_rule_missing_item_b(self, client):
        """测试添加规则缺少 item_b"""
        response = client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": "TEST_RULE_003",
                "item_a": "LB001",
                "reason": "测试"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["success"] is False
        assert "item_b" in data["message"]

    def test_add_rule_missing_reason(self, client):
        """测试添加规则缺少 reason"""
        response = client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": "TEST_RULE_004",
                "item_a": "LB001",
                "item_b": "LB003"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["success"] is False
        assert "reason" in data["message"]

    def test_add_rule_invalid_item_a(self, client):
        """测试添加规则 item_a 不存在"""
        response = client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": "TEST_RULE_005",
                "item_a": "NOTEXIST",
                "item_b": "LB003",
                "reason": "测试"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["success"] is False
        assert "不存在" in data["message"]

    def test_add_rule_invalid_item_b(self, client):
        """测试添加规则 item_b 不存在"""
        response = client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": "TEST_RULE_006",
                "item_a": "LB001",
                "item_b": "NOTEXIST",
                "reason": "测试"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["success"] is False
        assert "不存在" in data["message"]

    def test_add_rule_duplicate_rule_id(self, client):
        """测试添加规则 rule_id 已存在"""
        # 先添加一条规则
        client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": "TEST_RULE_DUP",
                "item_a": "LB001",
                "item_b": "LB003",
                "reason": "测试"
            }),
            content_type="application/json"
        )
        # 再次添加相同 rule_id
        response = client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": "TEST_RULE_DUP",
                "item_a": "LB002",
                "item_b": "LB004",
                "reason": "重复测试"
            }),
            content_type="application/json"
        )
        assert response.status_code == 400
        data = json.loads(response.data)
        assert data["success"] is False
        assert "已存在" in data["message"]

    def test_add_rule_empty_body(self, client):
        """测试空请求体"""
        response = client.post(
            "/api/rules",
            data="",
            content_type="application/json"
        )
        assert response.status_code == 400


class TestItemsAPI:
    """测试 /api/items GET 端点"""

    def test_get_items(self, client):
        """测试获取所有检验项目"""
        response = client.get("/api/items")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "items" in data
        assert "total" in data
        assert len(data["items"]) > 0

    def test_get_items_filter_by_category(self, client):
        """测试按分类筛选"""
        response = client.get("/api/items?category=肝功能")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "items" in data
        for item in data["items"]:
            assert item["category"] == "肝功能"

    def test_get_items_search_by_code(self, client):
        """测试按项目代码搜索"""
        response = client.get("/api/items?search=LB001")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "items" in data
        assert len(data["items"]) >= 1

    def test_get_items_search_by_name(self, client):
        """测试按项目名称搜索"""
        response = client.get("/api/items?search=丙氨酸")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "items" in data

    def test_get_items_search_case_insensitive(self, client):
        """测试搜索大小写不敏感"""
        response = client.get("/api/items?search=ast")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "items" in data

    def test_get_items_category_and_search(self, client):
        """测试同时使用分类和搜索"""
        response = client.get("/api/items?category=肝功能&search=ALT")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "items" in data

    def test_get_items_no_result(self, client):
        """测试搜索无结果"""
        response = client.get("/api/items?search=NOTEXIST12345")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["total"] == 0
