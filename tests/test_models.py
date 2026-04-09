"""数据模型单元测试"""
import pytest
from datetime import datetime
from src.models import LabItem, MutexRule, MutexType, ViolationRecord, Severity


class TestLabItem:
    """检验项目数据模型测试类"""

    def test_lab_item_creation(self):
        """测试 LabItem 创建"""
        item = LabItem(
            item_code="LB001",
            name="丙氨酸氨基转移酶(ALT)",
            category="肝功能",
            price=8.00,
            unit="U/L"
        )
        assert item.item_code == "LB001"
        assert item.name == "丙氨酸氨基转移酶(ALT)"
        assert item.category == "肝功能"
        assert item.price == 8.00
        assert item.unit == "U/L"

    def test_lab_item_repr(self):
        """测试 LabItem __repr__ 方法"""
        item = LabItem(
            item_code="LB001",
            name="丙氨酸氨基转移酶(ALT)",
            category="肝功能",
            price=8.00,
            unit="U/L"
        )
        repr_str = repr(item)
        assert "LB001" in repr_str
        assert "丙氨酸氨基转移酶(ALT)" in repr_str
        assert "肝功能" in repr_str

    def test_lab_item_to_dict(self):
        """测试 LabItem to_dict 方法"""
        item = LabItem(
            item_code="LB001",
            name="丙氨酸氨基转移酶(ALT)",
            category="肝功能",
            price=8.00,
            unit="U/L"
        )
        item_dict = item.to_dict()
        assert isinstance(item_dict, dict)
        assert item_dict["item_code"] == "LB001"
        assert item_dict["name"] == "丙氨酸氨基转移酶(ALT)"
        assert item_dict["category"] == "肝功能"
        assert item_dict["price"] == 8.00
        assert item_dict["unit"] == "U/L"

    def test_lab_item_to_dict_roundtrip(self):
        """测试 LabItem to_dict 往返序列化"""
        original = LabItem(
            item_code="LB002",
            name="天门冬氨酸氨基转移酶(AST)",
            category="肝功能",
            price=8.00,
            unit="U/L"
        )
        data = original.to_dict()
        restored = LabItem(**data)
        assert restored.item_code == original.item_code
        assert restored.name == original.name
        assert restored.category == original.category
        assert restored.price == original.price
        assert restored.unit == original.unit


class TestMutexType:
    """互斥类型枚举测试类"""

    def test_mutex_type_values(self):
        """测试 MutexType 枚举值"""
        assert MutexType.MUTUAL.value == "互斥"
        assert MutexType.CONTAIN.value == "包含"
        assert MutexType.REPLACE.value == "替代"

    def test_mutex_type_from_string(self):
        """测试从字符串创建 MutexType"""
        assert MutexType("互斥") == MutexType.MUTUAL
        assert MutexType("包含") == MutexType.CONTAIN
        assert MutexType("替代") == MutexType.REPLACE


class TestMutexRule:
    """互斥规则数据模型测试类"""

    def test_mutex_rule_creation(self):
        """测试 MutexRule 创建"""
        rule = MutexRule(
            rule_id="MR001",
            item_a="LB001",
            item_b="LB002",
            reason="AST与ALT同为肝细胞损伤标志物",
            priority=10,
            mutex_type=MutexType.MUTUAL
        )
        assert rule.rule_id == "MR001"
        assert rule.item_a == "LB001"
        assert rule.item_b == "LB002"
        assert rule.reason == "AST与ALT同为肝细胞损伤标志物"
        assert rule.priority == 10
        assert rule.mutex_type == MutexType.MUTUAL

    def test_mutex_rule_default_mutex_type(self):
        """测试 MutexRule 默认互斥类型"""
        rule = MutexRule(
            rule_id="MR002",
            item_a="LB003",
            item_b="LB004",
            reason="测试规则",
            priority=5
        )
        assert rule.mutex_type == MutexType.MUTUAL

    def test_mutex_rule_repr(self):
        """测试 MutexRule __repr__ 方法"""
        rule = MutexRule(
            rule_id="MR001",
            item_a="LB001",
            item_b="LB002",
            reason="AST与ALT同为肝细胞损伤标志物",
            priority=10,
            mutex_type=MutexType.MUTUAL
        )
        repr_str = repr(rule)
        assert "MR001" in repr_str
        assert "LB001" in repr_str
        assert "LB002" in repr_str
        assert "互斥" in repr_str

    def test_mutex_rule_to_dict(self):
        """测试 MutexRule to_dict 方法"""
        rule = MutexRule(
            rule_id="MR001",
            item_a="LB001",
            item_b="LB002",
            reason="AST与ALT同为肝细胞损伤标志物",
            priority=10,
            mutex_type=MutexType.MUTUAL
        )
        rule_dict = rule.to_dict()
        assert isinstance(rule_dict, dict)
        assert rule_dict["rule_id"] == "MR001"
        assert rule_dict["item_a"] == "LB001"
        assert rule_dict["item_b"] == "LB002"
        assert rule_dict["reason"] == "AST与ALT同为肝细胞损伤标志物"
        assert rule_dict["priority"] == 10
        assert rule_dict["mutex_type"] == "互斥"

    def test_mutex_rule_to_dict_roundtrip(self):
        """测试 MutexRule to_dict 往返序列化"""
        original = MutexRule(
            rule_id="MR003",
            item_a="LB005",
            item_b="LB006",
            reason="测试往返序列化",
            priority=7,
            mutex_type=MutexType.REPLACE
        )
        data = original.to_dict()
        # mutex_type 在 to_dict 时被转换为字符串，需要手动转换回枚举
        data["mutex_type"] = MutexType(data["mutex_type"])
        restored = MutexRule(**data)
        assert restored.rule_id == original.rule_id
        assert restored.item_a == original.item_a
        assert restored.item_b == original.item_b
        assert restored.reason == original.reason
        assert restored.priority == original.priority
        assert restored.mutex_type == original.mutex_type

    def test_mutex_rule_contain_type(self):
        """测试包含类型规则"""
        rule = MutexRule(
            rule_id="MR004",
            item_a="LB007",
            item_b="LB008",
            reason="A包含B",
            priority=3,
            mutex_type=MutexType.CONTAIN
        )
        assert rule.mutex_type == MutexType.CONTAIN


class TestSeverity:
    """违规严重程度枚举测试类"""

    def test_severity_values(self):
        """测试 Severity 枚举值"""
        assert Severity.HIGH.value == "高"
        assert Severity.MEDIUM.value == "中"
        assert Severity.LOW.value == "低"

    def test_severity_from_string(self):
        """测试从字符串创建 Severity"""
        assert Severity("高") == Severity.HIGH
        assert Severity("中") == Severity.MEDIUM
        assert Severity("低") == Severity.LOW


class TestViolationRecord:
    """违规记录数据模型测试类"""

    @pytest.fixture
    def sample_mutex_rule(self):
        """创建示例互斥规则"""
        return MutexRule(
            rule_id="MR001",
            item_a="LB001",
            item_b="LB002",
            reason="AST与ALT同为肝细胞损伤标志物",
            priority=10,
            mutex_type=MutexType.MUTUAL
        )

    @pytest.fixture
    def sample_timestamp(self):
        """创建示例时间戳"""
        return datetime(2024, 4, 9, 10, 30, 0)

    def test_violation_record_creation(self, sample_mutex_rule, sample_timestamp):
        """测试 ViolationRecord 创建"""
        record = ViolationRecord(
            patient_id="P001",
            doctor="张医生",
            department="消化内科",
            timestamp=sample_timestamp,
            mutex_rule=sample_mutex_rule,
            involved_items=["LB001", "LB002"],
            severity=Severity.HIGH
        )
        assert record.patient_id == "P001"
        assert record.doctor == "张医生"
        assert record.department == "消化内科"
        assert record.timestamp == sample_timestamp
        assert record.mutex_rule == sample_mutex_rule
        assert record.involved_items == ["LB001", "LB002"]
        assert record.severity == Severity.HIGH

    def test_violation_record_default_severity(self, sample_mutex_rule, sample_timestamp):
        """测试 ViolationRecord 默认严重程度"""
        record = ViolationRecord(
            patient_id="P002",
            doctor="李医生",
            department="内分泌科",
            timestamp=sample_timestamp,
            mutex_rule=sample_mutex_rule,
            involved_items=["LB001", "LB002"]
        )
        assert record.severity == Severity.MEDIUM

    def test_violation_record_repr(self, sample_mutex_rule, sample_timestamp):
        """测试 ViolationRecord __repr__ 方法"""
        record = ViolationRecord(
            patient_id="P003",
            doctor="王医生",
            department="肾内科",
            timestamp=sample_timestamp,
            mutex_rule=sample_mutex_rule,
            involved_items=["LB001", "LB002"],
            severity=Severity.HIGH
        )
        repr_str = repr(record)
        assert "P003" in repr_str
        assert "王医生" in repr_str
        assert "MR001" in repr_str

    def test_violation_record_to_dict(self, sample_mutex_rule, sample_timestamp):
        """测试 ViolationRecord to_dict 方法"""
        record = ViolationRecord(
            patient_id="P004",
            doctor="赵医生",
            department="肿瘤科",
            timestamp=sample_timestamp,
            mutex_rule=sample_mutex_rule,
            involved_items=["LB001", "LB002"],
            severity=Severity.HIGH
        )
        record_dict = record.to_dict()
        assert isinstance(record_dict, dict)
        assert record_dict["patient_id"] == "P004"
        assert record_dict["doctor"] == "赵医生"
        assert record_dict["department"] == "肿瘤科"
        assert record_dict["timestamp"] == sample_timestamp.isoformat()
        assert record_dict["mutex_rule"]["rule_id"] == "MR001"
        assert record_dict["involved_items"] == ["LB001", "LB002"]
        assert record_dict["severity"] == "高"

    def test_violation_record_to_dict_roundtrip(self, sample_mutex_rule, sample_timestamp):
        """测试 ViolationRecord to_dict 往返序列化"""
        original = ViolationRecord(
            patient_id="P005",
            doctor="周医生",
            department="急诊科",
            timestamp=sample_timestamp,
            mutex_rule=sample_mutex_rule,
            involved_items=["LB001", "LB002"],
            severity=Severity.MEDIUM
        )
        # 序列化时嵌套的 MutexRule 会被转换为 dict
        data = original.to_dict()
        # 需要手动重建 ViolationRecord（因为 MutexRule 序列化后是 dict）
        restored = ViolationRecord(
            patient_id=data["patient_id"],
            doctor=data["doctor"],
            department=data["department"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            mutex_rule=MutexRule(**data["mutex_rule"]),
            involved_items=data["involved_items"],
            severity=Severity(data["severity"])
        )
        assert restored.patient_id == original.patient_id
        assert restored.doctor == original.doctor
        assert restored.department == original.department
        assert restored.timestamp == original.timestamp
        assert restored.mutex_rule.rule_id == original.mutex_rule.rule_id
        assert restored.involved_items == original.involved_items
        assert restored.severity == original.severity

    def test_violation_record_multiple_involved_items(self, sample_mutex_rule, sample_timestamp):
        """测试包含多个违规项目的记录"""
        record = ViolationRecord(
            patient_id="P006",
            doctor="郑医生",
            department="血液科",
            timestamp=sample_timestamp,
            mutex_rule=sample_mutex_rule,
            involved_items=["LB001", "LB002", "LB003"],
            severity=Severity.LOW
        )
        assert len(record.involved_items) == 3
        assert record.severity == Severity.LOW


class TestDataModelIntegration:
    """数据模型集成测试"""

    def test_all_models_work_together(self):
        """测试所有数据模型协同工作"""
        # 创建检验项目
        alt = LabItem(
            item_code="LB001",
            name="丙氨酸氨基转移酶(ALT)",
            category="肝功能",
            price=8.00,
            unit="U/L"
        )
        ast = LabItem(
            item_code="LB002",
            name="天门冬氨酸氨基转移酶(AST)",
            category="肝功能",
            price=8.00,
            unit="U/L"
        )

        # 创建互斥规则
        rule = MutexRule(
            rule_id="MR001",
            item_a=alt.item_code,
            item_b=ast.item_code,
            reason="ALT与AST同为肝细胞损伤标志物",
            priority=10,
            mutex_type=MutexType.MUTUAL
        )

        # 创建违规记录
        timestamp = datetime.now()
        violation = ViolationRecord(
            patient_id="P100",
            doctor="综合测试医生",
            department="测试科室",
            timestamp=timestamp,
            mutex_rule=rule,
            involved_items=[alt.item_code, ast.item_code],
            severity=Severity.HIGH
        )

        # 验证所有数据模型
        assert alt.item_code == "LB001"
        assert ast.item_code == "LB002"
        assert rule.item_a == "LB001"
        assert rule.item_b == "LB002"
        assert violation.patient_id == "P100"
        assert len(violation.involved_items) == 2
        assert violation.severity == Severity.HIGH

        # 测试序列化
        alt_dict = alt.to_dict()
        rule_dict = rule.to_dict()
        violation_dict = violation.to_dict()

        assert alt_dict["item_code"] == "LB001"
        assert rule_dict["rule_id"] == "MR001"
        assert violation_dict["patient_id"] == "P100"
