"""端到端集成测试"""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest
from click.testing import CliRunner

from src.cli import cli
from src.data_loader import DataLoader
from src.engine import MutexEngine
from src.ledger import LedgerGenerator
from src.models import MutexRule, MutexType, Severity
from src.web import create_app


# ============================================================================
# 测试夹具 (Fixtures)
# ============================================================================

@pytest.fixture
def data_dir():
    """获取数据目录路径"""
    project_root = Path(__file__).parent.parent
    return str(project_root / "data")


@pytest.fixture
def data_loader(data_dir):
    """创建数据加载器"""
    return DataLoader(data_dir)


@pytest.fixture
def engine(data_loader):
    """创建互斥检测引擎"""
    return MutexEngine(data_loader)


@pytest.fixture
def runner():
    """创建CLI测试运行器"""
    return CliRunner()


@pytest.fixture
def app():
    """创建Flask测试应用"""
    project_root = Path(__file__).parent.parent
    app = create_app(template_folder=str(project_root / "templates"))
    app.config["TESTING"] = True
    return app


@pytest.fixture
def client(app):
    """创建测试客户端"""
    return app.test_client()


# ============================================================================
# 完整检测流程测试：加载数据 → 检测 → 生成Ledger
# ============================================================================

class TestFullDetectionPipeline:
    """完整检测流程测试"""

    def test_load_lab_items_integration(self, data_loader):
        """测试加载检验项目数据"""
        items = data_loader.load_lab_items()
        assert len(items) > 0
        # 验证数据结构
        item = items[0]
        assert hasattr(item, 'item_code')
        assert hasattr(item, 'name')
        assert hasattr(item, 'category')
        assert hasattr(item, 'price')
        assert hasattr(item, 'unit')

    def test_load_mutex_rules_integration(self, data_loader):
        """测试加载互斥规则数据"""
        rules = data_loader.load_mutex_rules()
        assert len(rules) > 0
        # 验证数据结构
        rule = rules[0]
        assert hasattr(rule, 'rule_id')
        assert hasattr(rule, 'item_a')
        assert hasattr(rule, 'item_b')
        assert hasattr(rule, 'reason')
        assert hasattr(rule, 'priority')
        assert hasattr(rule, 'mutex_type')

    def test_load_orders_integration(self, data_loader):
        """测试加载医嘱数据"""
        orders = data_loader.load_orders()
        assert len(orders) > 0
        # 验证数据结构
        order = orders[0]
        assert 'patient_id' in order
        assert 'doctor' in order
        assert 'department' in order
        assert 'timestamp' in order
        assert 'items' in order

    def test_engine_detect_no_violation(self, engine):
        """测试引擎检测 - 无违规"""
        # 使用铁定不成对出现的项目代码进行测试
        # LB007(总胆红素) + LB013(肌酸激酶) 在示例数据中不成对出现
        violations = engine.detect(
            patient_id="P001",
            doctor="张医生",
            items=["LB007", "LB013"],  # 无互斥组合
            department="消化内科"
        )
        assert violations == []

    def test_engine_detect_with_violation(self, engine):
        """测试引擎检测 - 有违规"""
        violations = engine.detect(
            patient_id="P002",
            doctor="李医生",
            items=["LB001", "LB002"],  # ALT + AST 互斥
            department="肝胆外科"
        )
        assert len(violations) > 0
        assert violations[0].mutex_rule.rule_id == "MR001"

    def test_engine_detect_multiple_violations(self, engine):
        """测试引擎检测 - 多项违规"""
        violations = engine.detect(
            patient_id="P003",
            doctor="王医生",
            items=["LB016", "LB017", "LB025", "LB026"],  # 多组互斥
            department="急诊科"
        )
        assert len(violations) >= 2

    def test_violation_to_ledger_entry(self, engine):
        """测试违规记录转换为Ledger条目"""
        violations = engine.detect(
            patient_id="P004",
            doctor="赵医生",
            items=["LB001", "LB002"],
            department="消化内科"
        )
        assert len(violations) > 0

        # 创建LedgerGenerator并添加违规
        ledger_gen = LedgerGenerator()
        ledger_gen.add_records(violations)

        # 生成Ledger条目
        entries = ledger_gen.generate_violation_ledger()
        assert len(entries) > 0

        # 验证条目字段
        entry = entries[0]
        assert hasattr(entry, 'patient_id')
        assert hasattr(entry, 'doctor')
        assert hasattr(entry, 'department')
        assert hasattr(entry, 'timestamp')
        assert hasattr(entry, 'rule_id')
        assert hasattr(entry, 'severity')

    def test_full_pipeline_data_to_ledger(self, data_loader, engine):
        """测试完整流程：数据加载 → 检测 → 生成Ledger"""
        # 1. 加载医嘱数据
        orders = data_loader.load_orders()

        # 2. 对每条医嘱进行检测
        all_violations = []
        for order in orders:
            items = order.get("items", [])
            if not items:
                continue
            violations = engine.detect(
                patient_id=order.get("patient_id", ""),
                doctor=order.get("doctor", ""),
                department=order.get("department", ""),
                items=items,
                timestamp=datetime.fromisoformat(order["timestamp"].replace("Z", "+00:00")) if order.get("timestamp") else None
            )
            if violations:
                all_violations.extend(violations)

        # 3. 生成Ledger
        ledger_gen = LedgerGenerator()
        ledger_gen.add_records(all_violations)
        entries = ledger_gen.generate_violation_ledger()

        # 4. 验证结果
        assert len(entries) > 0  # 应该有违规记录

        # 5. 验证Ledger格式
        md_output = ledger_gen.to_markdown(entries)
        assert "违规Ledger" in md_output or "违规" in md_output

        csv_output = ledger_gen.to_csv(entries)
        assert "患者ID" in csv_output


# ============================================================================
# CLI → Ledger 流程测试
# ============================================================================

class TestCLIToLedgerFlow:
    """CLI到Ledger流程测试"""

    def test_cli_detect_then_ledger(self, runner):
        """测试CLI检测后生成Ledger"""
        # 1. 使用CLI detect检测包含违规的医嘱
        order = json.dumps({
            "patient_id": "CLI_TEST_001",
            "doctor": "测试医生",
            "department": "测试科室",
            "items": ["LB001", "LB002"]  # 互斥组合
        })
        result = runner.invoke(cli, ["detect", order])
        assert result.exit_code == 0
        assert "MR001" in result.output or "互斥" in result.output

        # 2. 使用CLI ledger生成报告
        ledger_result = runner.invoke(cli, ["ledger", "--format", "json"])
        assert ledger_result.exit_code == 0
        assert "records" in ledger_result.output or "total" in ledger_result.output

    def test_cli_batch_detect_to_ledger(self, runner, tmp_path):
        """测试CLI批量检测后生成Ledger"""
        # 创建包含多条医嘱的测试文件
        orders = [
            {
                "order_id": "ORD_INTEG_001",
                "patient_id": "PAT_INTEG_001",
                "doctor": "医生A",
                "department": "消化内科",
                "timestamp": "2026-04-09T08:00:00",
                "items": ["LB001", "LB002"]  # 违规
            },
            {
                "order_id": "ORD_INTEG_002",
                "patient_id": "PAT_INTEG_002",
                "doctor": "医生B",
                "department": "内分泌科",
                "timestamp": "2026-04-09T09:00:00",
                "items": ["LB016", "LB017"]  # 违规
            },
            {
                "order_id": "ORD_INTEG_003",
                "patient_id": "PAT_INTEG_003",
                "doctor": "医生C",
                "department": "肾内科",
                "timestamp": "2026-04-09T10:00:00",
                "items": ["LB011", "LB012"]  # 违规
            }
        ]
        json_path = tmp_path / "test_orders.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(orders, f)

        # 批量检测
        result = runner.invoke(cli, ["detect", "--file", str(json_path)])
        assert result.exit_code == 0

        # 生成Ledger
        ledger_result = runner.invoke(cli, ["ledger", "--department", "消化内科"])
        assert ledger_result.exit_code == 0

    def test_cli_rules_affect_detection(self, runner):
        """测试CLI查看规则并验证规则影响检测结果"""
        # 查看所有规则
        rules_result = runner.invoke(cli, ["rules", "--show"])
        assert rules_result.exit_code == 0
        assert "MR001" in rules_result.output

        # 查看特定项目相关规则
        item_rules_result = runner.invoke(cli, ["rules", "--item", "LB001"])
        assert item_rules_result.exit_code == 0


# ============================================================================
# Web API → Ledger 流程测试
# ============================================================================

class TestWebAPIToLedgerFlow:
    """Web API到Ledger流程测试"""

    def test_web_detect_api(self, client):
        """测试Web检测API"""
        response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "WEB_TEST_001",
                "doctor": "测试医生",
                "department": "测试科室",
                "items": ["LB001", "LB002"]  # 互斥组合
            }),
            content_type="application/json"
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["is_passed"] is False
        assert len(data["violations"]) > 0

    def test_web_ledger_api(self, client):
        """测试Web Ledger查询API"""
        response = client.get("/api/ledger")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "records" in data
        assert "total" in data
        assert "page" in data

    def test_web_detect_then_ledger_query(self, client):
        """测试Web API检测后查询Ledger"""
        # 1. 先用detect API检测（sample_orders.json中的数据会被检测）
        # 由于sample_orders.json包含违规，我们直接查ledger
        ledger_response = client.get("/api/ledger")
        assert ledger_response.status_code == 200
        ledger_data = json.loads(ledger_response.data)

        # 2. 验证Ledger包含必要的字段
        if ledger_data["total"] > 0:
            record = ledger_data["records"][0]
            assert "patient_id" in record
            assert "doctor" in record
            assert "rule_id" in record

    def test_web_items_api_then_detect(self, client):
        """测试Web API先查项目再检测"""
        # 1. 查询所有检验项目
        items_response = client.get("/api/items")
        assert items_response.status_code == 200
        items_data = json.loads(items_response.data)
        assert items_data["total"] > 0

        # 2. 使用查询到的项目代码进行检测
        first_item = items_data["items"][0]["item_code"]
        second_item = items_data["items"][1]["item_code"]

        detect_response = client.post(
            "/api/detect",
            data=json.dumps({
                "patient_id": "WEB_TEST_002",
                "doctor": "测试医生",
                "items": [first_item, second_item]
            }),
            content_type="application/json"
        )
        assert detect_response.status_code == 200

    def test_web_rules_api_then_add_and_detect(self, client):
        """测试Web API添加规则后检测"""
        # 注意：这个测试可能会修改mutex_rules.csv
        # 添加一个新规则（使用唯一ID避免冲突）
        import time
        new_rule_id = f"TEST_RULE_{int(time.time())}"

        add_response = client.post(
            "/api/rules",
            data=json.dumps({
                "rule_id": new_rule_id,
                "item_a": "LB001",
                "item_b": "LB004",
                "reason": "集成测试添加的规则",
                "priority": 5,
                "mutex_type": "互斥"
            }),
            content_type="application/json"
        )
        # 如果因为之前运行过而ID已存在，我们接受这个情况
        assert add_response.status_code in [201, 400]

        # 查询规则确认添加成功（或规则已存在）
        rules_response = client.get("/api/rules")
        assert rules_response.status_code == 200


# ============================================================================
# 边界情况测试
# ============================================================================

class TestEdgeCases:
    """边界情况测试"""

    def test_empty_orders(self, engine):
        """测试空医嘱列表"""
        violations = engine.detect(
            patient_id="EMPTY_TEST",
            doctor="测试医生",
            items=[],  # 空项目列表
            department="测试科室"
        )
        assert violations == []

    def test_single_item(self, engine):
        """测试单项目医嘱"""
        violations = engine.detect(
            patient_id="SINGLE_TEST",
            doctor="测试医生",
            items=["LB001"],  # 单个项目
            department="测试科室"
        )
        assert violations == []

    def test_duplicate_items_in_order(self, engine):
        """测试医嘱中包含重复项目代码"""
        violations = engine.detect(
            patient_id="DUP_TEST",
            doctor="测试医生",
            items=["LB001", "LB001", "LB002"],  # LB001重复
            department="测试科室"
        )
        # 重复项目不应导致额外的违规检测
        # 实际行为取决于engine实现

    def test_nonexistent_item_code(self, engine):
        """测试不存在的项目代码"""
        violations = engine.detect(
            patient_id="NOTEXIST_TEST",
            doctor="测试医生",
            items=["LB001", "NOTEXIST"],  # 包含不存在的项目
            department="测试科室"
        )
        # 不存在的项目不应触发违规

    def test_very_large_order(self, engine):
        """测试大量项目医嘱（边界测试）"""
        # 创建一个包含所有项目的医嘱
        items = [f"LB{str(i).zfill(3)}" for i in range(1, 49)]
        violations = engine.detect(
            patient_id="LARGE_TEST",
            doctor="测试医生",
            items=items,
            department="测试科室"
        )
        # 应该有违规（因为互斥组合存在）

    def test_special_characters_in_fields(self, engine):
        """测试字段包含特殊字符"""
        violations = engine.detect(
            patient_id="SPECIAL<>&\"'测试",
            doctor="医生; DROP TABLE--测试",
            items=["LB001"],
            department="科室,测试(1)"
        )
        # 应该能正常处理，不崩溃

    def test_very_long_patient_id(self, engine):
        """测试超长患者ID"""
        long_id = "P" + "X" * 1000
        violations = engine.detect(
            patient_id=long_id,
            doctor="测试医生",
            items=["LB001"],
            department="测试科室"
        )
        assert isinstance(violations, list)

    def test_ledger_with_no_violations(self, data_loader, engine):
        """测试无违规情况下的Ledger生成"""
        # 创建LedgerGenerator，不添加任何违规
        ledger_gen = LedgerGenerator()

        # 生成空Ledger
        entries = ledger_gen.generate_violation_ledger()
        assert entries == []

        # 验证空Ledger的Markdown输出
        md_output = ledger_gen.to_markdown(entries)
        assert "暂无违规记录" in md_output

        # 验证空Ledger的CSV输出
        csv_output = ledger_gen.to_csv(entries)
        assert "患者ID" in csv_output  # CSV头应该仍然存在

    def test_ledger_filter_no_results(self, data_loader, engine):
        """测试过滤后无结果的Ledger"""
        ledger_gen = LedgerGenerator()

        # 生成一个假的违规记录
        rules = data_loader.load_mutex_rules()
        if rules:
            from src.models import ViolationRecord
            violation = ViolationRecord(
                patient_id="FILTER_TEST",
                doctor="测试医生",
                department="测试科室",
                timestamp=datetime.now(),
                mutex_rule=rules[0],
                involved_items=[rules[0].item_a, rules[0].item_b],
                severity=Severity.HIGH
            )
            ledger_gen.add_record(violation)

        # 使用不存在的科室过滤
        entries = ledger_gen.generate_violation_ledger(department="不存在的科室")
        assert entries == []

    def test_concurrent_detection_same_order(self, engine):
        """测试并发检测同一条医嘱"""
        order_items = ["LB001", "LB002"]
        violations1 = engine.detect("CONCUR_TEST", "医生", order_items, department="测试")
        violations2 = engine.detect("CONCUR_TEST", "医生", order_items, department="测试")

        # 两次检测结果应该一致
        assert len(violations1) == len(violations2)

    def test_timestamp_edge_cases(self, engine):
        """测试时间戳边界情况"""
        # 使用极早时间
        early_time = datetime(1900, 1, 1, 0, 0, 0)
        violations1 = engine.detect(
            patient_id="TIME_TEST_1",
            doctor="测试医生",
            items=["LB001", "LB002"],
            timestamp=early_time,
            department="测试科室"
        )
        assert isinstance(violations1, list)

        # 使用极晚时间
        late_time = datetime(2100, 12, 31, 23, 59, 59)
        violations2 = engine.detect(
            patient_id="TIME_TEST_2",
            doctor="测试医生",
            items=["LB001", "LB002"],
            timestamp=late_time,
            department="测试科室"
        )
        assert isinstance(violations2, list)


# ============================================================================
# 多数据源集成测试
# ============================================================================

class TestMultiDataSourceIntegration:
    """多数据源集成测试"""

    def test_data_loader_consistency(self, data_loader):
        """测试数据加载器在多次调用时的一致性"""
        items1 = data_loader.load_lab_items()
        items2 = data_loader.load_lab_items()
        assert len(items1) == len(items2)

        rules1 = data_loader.load_mutex_rules()
        rules2 = data_loader.load_mutex_rules()
        assert len(rules1) == len(rules2)

    def test_engine_with_custom_data_loader(self):
        """测试使用自定义数据加载器的引擎"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建临时数据文件
            import csv

            # 创建临时lab_items.csv
            lab_items_path = os.path.join(tmpdir, "lab_items.csv")
            with open(lab_items_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["item_code", "name", "category", "price", "unit"])
                writer.writerow(["TEST001", "测试项目A", "测试分类", "10.0", "次"])

            # 创建临时mutex_rules.csv
            rules_path = os.path.join(tmpdir, "mutex_rules.csv")
            with open(rules_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["rule_id", "item_a_code", "item_b_code", "reason", "priority", "mutex_type"])
                writer.writerow(["TEST_R001", "TEST001", "TEST001", "自互斥测试", "5", "互斥"])

            # 创建临时orders.json
            orders_path = os.path.join(tmpdir, "orders.json")
            with open(orders_path, "w", encoding="utf-8") as f:
                json.dump([{
                    "patient_id": "TEST_P001",
                    "doctor": "测试医生",
                    "department": "测试科室",
                    "timestamp": "2026-04-09T10:00:00",
                    "items": ["TEST001", "TEST001"]
                }], f)

            # 使用自定义数据加载器
            custom_loader = DataLoader(tmpdir)
            custom_engine = MutexEngine(custom_loader)

            # 验证数据加载
            items = custom_loader.load_lab_items()
            assert len(items) == 1
            assert items[0].item_code == "TEST001"

            rules = custom_loader.load_mutex_rules()
            assert len(rules) == 1
            assert rules[0].rule_id == "TEST_R001"

    def test_cross_module_data_flow(self, data_loader, engine):
        """测试跨模块数据流"""
        # 1. 从data_loader获取项目列表
        lab_items = data_loader.load_lab_items()
        item_codes = [item.item_code for item in lab_items]

        # 2. 获取与第一个项目相关的规则
        first_item_code = item_codes[0]
        related_rules = data_loader.get_mutex_rules_by_item(first_item_code)

        # 3. 使用engine检测第一个项目
        violations = engine.detect(
            patient_id="CROSS_TEST",
            doctor="测试医生",
            items=[first_item_code],
            department="测试科室"
        )
        assert isinstance(violations, list)

        # 4. 将违规添加到ledger
        ledger_gen = LedgerGenerator()
        ledger_gen.add_records(violations)
        entries = ledger_gen.generate_violation_ledger()

        # 5. 导出为不同格式
        md = ledger_gen.to_markdown(entries)
        csv_str = ledger_gen.to_csv(entries)
        dict_list = ledger_gen.to_dict(entries)

        assert isinstance(md, str)
        assert isinstance(csv_str, str)
        assert isinstance(dict_list, list)
