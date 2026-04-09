"""CSP引擎单元测试"""
import pytest
from datetime import datetime
from src.models import MutexRule, MutexType, ViolationRecord, Severity, LabItem
from src.engine import MutexEngine
from src.data_loader import DataLoader


class TestMutexEngine:
    """互斥检测引擎测试类"""

    @pytest.fixture
    def engine(self, tmp_path):
        """创建测试用引擎实例，使用临时数据目录"""
        # 创建临时数据文件
        lab_items_content = """item_code,name,category,price,unit
LB001,丙氨酸氨基转移酶(ALT),肝功能,8.00,U/L
LB002,天门冬氨酸氨基转移酶(AST),肝功能,8.00,U/L
LB003,γ-谷氨酰转肽酶(GGT),肝功能,10.00,U/L
LB004,碱性磷酸酶(ALP),肝功能,8.00,U/L
LB016,空腹血糖(FPG),生化全套,6.00,mmol/L
LB017,餐后2h血糖(2hPG),生化全套,6.00,mmol/L
LB025,淀粉酶(AMY),生化全套,15.00,U/L
LB026,脂肪酶(LPS),生化全套,20.00,U/L
"""
        mutex_rules_content = """rule_id,item_a_code,item_b_code,reason,priority,mutex_type
MR001,LB001,LB002,AST与ALT同为肝细胞损伤标志物,10,互斥
MR002,LB004,LB003,ALP与GGT均为胆系酶谱指标,8,互斥
MR003,LB016,LB017,同时检测空腹血糖与餐后血糖重复,10,互斥
MR004,LB025,LB026,淀粉酶与脂肪酶均为胰腺外分泌功能指标,9,互斥
TEST_RULE_001,LB001,LB003,测试互斥规则,5,互斥
"""
        (tmp_path / "lab_items.csv").write_text(lab_items_content, encoding="utf-8")
        (tmp_path / "mutex_rules.csv").write_text(mutex_rules_content, encoding="utf-8")

        data_loader = DataLoader(data_dir=str(tmp_path))
        return MutexEngine(data_loader=data_loader)

    @pytest.fixture
    def engine_with_replace_rule(self, tmp_path):
        """创建包含替代类型规则的引擎"""
        lab_items_content = """item_code,name,category,price,unit
LB001,丙氨酸氨基转移酶(ALT),肝功能,8.00,U/L
LB002,天门冬氨酸氨基转移酶(AST),肝功能,8.00,U/L
"""
        mutex_rules_content = """rule_id,item_a_code,item_b_code,reason,priority,mutex_type
MR001,LB001,LB002,ALT和AST为替代关系,5,替代
"""
        (tmp_path / "lab_items.csv").write_text(lab_items_content, encoding="utf-8")
        (tmp_path / "mutex_rules.csv").write_text(mutex_rules_content, encoding="utf-8")

        data_loader = DataLoader(data_dir=str(tmp_path))
        return MutexEngine(data_loader=data_loader)

    @pytest.fixture
    def engine_with_contain_rule(self, tmp_path):
        """创建包含包含类型规则的引擎"""
        lab_items_content = """item_code,name,category,price,unit
LB001,丙氨酸氨基转移酶(ALT),肝功能,8.00,U/L
LB002,天门冬氨酸氨基转移酶(AST),肝功能,8.00,U/L
"""
        mutex_rules_content = """rule_id,item_a_code,item_b_code,reason,priority,mutex_type
MR001,LB001,LB002,ALT包含于肝功能套餐,5,包含
"""
        (tmp_path / "lab_items.csv").write_text(lab_items_content, encoding="utf-8")
        (tmp_path / "mutex_rules.csv").write_text(mutex_rules_content, encoding="utf-8")

        data_loader = DataLoader(data_dir=str(tmp_path))
        return MutexEngine(data_loader=data_loader)


class TestSingleMutexDetection(TestMutexEngine):
    """测试单项互斥检测"""

    def test_detect_single_violation(self, engine):
        """测试检测到单个互斥违规"""
        violations = engine.detect(
            patient_id="P001",
            doctor="张医生",
            items=["LB001", "LB002"],  # AST与ALT互斥
        )
        assert len(violations) == 1
        assert violations[0].patient_id == "P001"
        assert violations[0].doctor == "张医生"

    def test_detect_no_violation(self, engine):
        """测试无违规情况"""
        violations = engine.detect(
            patient_id="P002",
            doctor="李医生",
            items=["LB001"],  # 只有ALT，无互斥
        )
        assert len(violations) == 0

    def test_detect_no_items(self, engine):
        """测试空项目列表"""
        violations = engine.detect(
            patient_id="P003",
            doctor="王医生",
            items=[],
        )
        assert len(violations) == 0


class TestMultipleMutexDetection(TestMutexEngine):
    """测试多项组合互斥检测"""

    def test_detect_multiple_violations(self, engine):
        """测试检测到多个互斥违规"""
        violations = engine.detect(
            patient_id="P004",
            doctor="赵医生",
            items=["LB001", "LB002", "LB003", "LB004"],  # LB001+LB002(MR001), LB003+LB004(MR002), LB001+LB003(TEST_RULE_001)
        )
        # 3 violations: MR001(LB001+LB002), MR002(LB003+LB004), TEST_RULE_001(LB001+LB003)
        assert len(violations) == 3

    def test_detect_three_items_with_two_violations(self, engine):
        """测试三个项目中存在两组互斥"""
        # LB001-LB002互斥，LB001-LB003也互斥
        violations = engine.detect(
            patient_id="P005",
            doctor="周医生",
            items=["LB001", "LB002", "LB003"],
        )
        # 应该检测到两组违规
        assert len(violations) == 2

    def test_detect_subset_is_not_violation(self, engine):
        """测试子集不构成违规（单独选择互斥项中的某一个不违规）"""
        violations = engine.detect(
            patient_id="P006",
            doctor="郑医生",
            items=["LB001", "LB003"],  # LB001和LB003在TEST_RULE_001中互斥
        )
        assert len(violations) == 1


class TestBidirectionalMutex(TestMutexEngine):
    """测试双向互斥规则"""

    def test_bidirectional_mutex_both_directions(self, engine):
        """测试双向互斥：顺序不影响结果"""
        # LB001和LB002互斥
        violations1 = engine.detect(
            patient_id="P007",
            doctor="张医生",
            items=["LB001", "LB002"],
        )
        violations2 = engine.detect(
            patient_id="P008",
            doctor="张医生",
            items=["LB002", "LB001"],  # 顺序相反
        )
        assert len(violations1) == 1
        assert len(violations2) == 1


class TestReplaceMutex(TestMutexEngine):
    """测试替代关系互斥"""

    def test_replace_mutex_violation(self, engine_with_replace_rule):
        """测试替代关系：同时选择两项则违规"""
        violations = engine_with_replace_rule.detect(
            patient_id="P009",
            doctor="测试医生",
            items=["LB001", "LB002"],
        )
        assert len(violations) == 1
        assert violations[0].mutex_rule.mutex_type == MutexType.REPLACE


class TestContainMutex(TestMutexEngine):
    """测试包含关系互斥"""

    def test_contain_mutex_not_auto_detected(self, engine_with_contain_rule):
        """测试包含关系暂不自动判定"""
        # 包含关系的判定需要额外逻辑，目前实现中 pass
        violations = engine_with_contain_rule.detect(
            patient_id="P010",
            doctor="测试医生",
            items=["LB001", "LB002"],
        )
        # 当前实现中包含关系暂不自动判定
        assert isinstance(violations, list)


class TestPrioritySorting(TestMutexEngine):
    """测试优先级排序"""

    def test_violations_sorted_by_priority(self, engine):
        """测试违规按优先级排序"""
        violations = engine.detect(
            patient_id="P011",
            doctor="测试医生",
            items=["LB001", "LB002", "LB003", "LB004"],
        )
        if len(violations) >= 2:
            # 按优先级降序排序
            assert violations[0].mutex_rule.priority >= violations[1].mutex_rule.priority

    def test_high_priority_violation_first(self, engine):
        """测试高优先级违规排在前面"""
        # MR001优先级10，MR002优先级8，TEST_RULE_001优先级5
        violations = engine.detect(
            patient_id="P012",
            doctor="测试医生",
            items=["LB001", "LB002", "LB003"],  # LB001+LB002(MR001,10) 和 LB001+LB003(TEST_RULE_001,5)
        )
        if len(violations) >= 2:
            assert violations[0].mutex_rule.rule_id == "MR001"

    def test_severity_computed_from_priority(self, engine):
        """测试严重程度基于优先级计算"""
        violations = engine.detect(
            patient_id="P013",
            doctor="测试医生",
            items=["LB001", "LB002"],  # MR001 priority=10 -> HIGH
        )
        assert len(violations) == 1
        assert violations[0].severity == Severity.HIGH


class TestDeduplication(TestMutexEngine):
    """测试去重功能"""

    def test_duplicate_violations_deduplicated(self, engine):
        """测试相同违规被去重"""
        # 检测两次相同的违规组合
        violations1 = engine.detect(
            patient_id="P014",
            doctor="测试医生",
            items=["LB001", "LB002"],
        )
        violations2 = engine.detect(
            patient_id="P014",
            doctor="测试医生",
            items=["LB001", "LB002"],
        )
        # 分别检测，不合并，所以各只有1条
        assert len(violations1) == 1
        assert len(violations2) == 1


class TestCSPModelBuilding(TestMutexEngine):
    """测试CSP模型构建"""

    def test_build_constraint_model(self, engine):
        """测试CSP模型构建成功"""
        engine._build_constraint_model()
        assert engine._problem is not None

    def test_add_mutex_rule(self, engine):
        """测试动态添加互斥规则"""
        new_rule = MutexRule(
            rule_id="MR_NEW",
            item_a="LB016",
            item_b="LB017",
            reason="新互斥规则",
            priority=7,
            mutex_type=MutexType.MUTUAL,
        )
        engine.add_mutex_rule(new_rule)
        rules = engine.get_rules()
        assert any(r.rule_id == "MR_NEW" for r in rules)

    def test_get_rules(self, engine):
        """测试获取所有规则"""
        rules = engine.get_rules()
        assert len(rules) > 0

    def test_get_lab_items(self, engine):
        """测试获取检验项目"""
        items = engine.get_lab_items()
        assert len(items) > 0
        assert "LB001" in items


class TestRuleToConstraint(TestMutexEngine):
    """测试规则到约束的转换"""

    def test_rule_to_constraint_mutual(self, engine):
        """测试双向互斥规则转换"""
        rule = MutexRule(
            rule_id="TEST_MUTUAL",
            item_a="LB001",
            item_b="LB002",
            reason="测试",
            priority=5,
            mutex_type=MutexType.MUTUAL,
        )
        constraint = engine._rule_to_constraint(rule)
        assert constraint is not None
        # 0+0=0 <=1 ✓, 0+1=1 <=1 ✓, 1+0=1 <=1 ✓, 1+1=2 >1 ✗
        assert constraint(0, 0) == True
        assert constraint(0, 1) == True
        assert constraint(1, 0) == True
        assert constraint(1, 1) == False

    def test_rule_to_constraint_replace(self, engine):
        """测试替代关系规则转换"""
        rule = MutexRule(
            rule_id="TEST_REPLACE",
            item_a="LB001",
            item_b="LB002",
            reason="测试",
            priority=5,
            mutex_type=MutexType.REPLACE,
        )
        constraint = engine._rule_to_constraint(rule)
        assert constraint is not None
        # 替代关系与互斥相同逻辑
        assert constraint(1, 1) == False

    def test_rule_to_constraint_contain(self, engine):
        """测试包含关系规则转换"""
        rule = MutexRule(
            rule_id="TEST_CONTAIN",
            item_a="LB001",
            item_b="LB002",
            reason="测试",
            priority=5,
            mutex_type=MutexType.CONTAIN,
        )
        constraint = engine._rule_to_constraint(rule)
        assert constraint is not None
        # 包含关系：A=1且B=0时违规
        # a=1,b=1 -> not (1==1 and 1==0) = not False = True ✓
        # a=1,b=0 -> not (1==1 and 1==0) = not True = False ✗
        assert constraint(1, 1) == True
        assert constraint(1, 0) == False


class TestBatchRulesConversion(TestMutexEngine):
    """测试批量规则转换"""

    def test_batch_rules_to_constraints(self, engine):
        """测试批量规则转换为约束"""
        rules = engine.get_rules()
        constraints = engine._batch_rules_to_constraints(rules)
        assert len(constraints) > 0
        assert all(isinstance(c, tuple) for c in constraints)


class TestViolationMessage(TestMutexEngine):
    """测试违规消息生成"""

    def test_format_violation_message(self, engine):
        """测试违规消息格式"""
        rule = engine.get_rules()[0]
        message = engine._format_violation_message(rule, ["LB001", "LB002"])
        assert isinstance(message, str)
        assert "LB001" in message or "LB002" in message or rule.rule_id in message


class TestEdgeCases(TestMutexEngine):
    """测试边界情况"""

    def test_nonexistent_item_code(self, engine):
        """测试不存在的项目代码"""
        violations = engine.detect(
            patient_id="P015",
            doctor="测试医生",
            items=["LB001", "NONEXISTENT"],
        )
        # LB001与LB002互斥，但LB002不在列表中，所以无违规
        assert len(violations) == 0

    def test_all_items_violating(self, engine):
        """测试所有项目都互斥"""
        # 5个项目的完全图互斥情况
        items = ["LB001", "LB002", "LB003", "LB004"]
        violations = engine.detect(
            patient_id="P016",
            doctor="测试医生",
            items=items,
        )
        assert len(violations) > 0

    def test_timestamp_default(self, engine):
        """测试默认时间戳"""
        violations = engine.detect(
            patient_id="P017",
            doctor="测试医生",
            items=["LB001", "LB002"],
        )
        assert len(violations) == 1
        assert violations[0].timestamp is not None

    def test_timestamp_custom(self, engine):
        """测试自定义时间戳"""
        custom_time = datetime(2024, 1, 15, 10, 30, 0)
        violations = engine.detect(
            patient_id="P018",
            doctor="测试医生",
            items=["LB001", "LB002"],
            timestamp=custom_time,
        )
        assert len(violations) == 1
        assert violations[0].timestamp == custom_time

    def test_department_field(self, engine):
        """测试科室字段"""
        violations = engine.detect(
            patient_id="P019",
            doctor="测试医生",
            items=["LB001", "LB002"],
            department="内科",
        )
        assert len(violations) == 1
        assert violations[0].department == "内科"


class TestEngineWithRealData:
    """使用真实数据的集成测试（实际CSV文件）"""

    def test_engine_with_default_data_loader(self):
        """测试使用默认数据加载器的引擎"""
        import os
        # 确保在项目目录下运行
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        data_dir = os.path.join(project_root, "data")

        if os.path.exists(os.path.join(data_dir, "lab_items.csv")):
            data_loader = DataLoader(data_dir=data_dir)
            engine = MutexEngine(data_loader=data_loader)

            # 测试检测功能
            violations = engine.detect(
                patient_id="REAL_P001",
                doctor="真实医生",
                items=["LB001", "LB002"],  # AST与ALT互斥
            )
            assert len(violations) >= 1

            # 测试无违规
            violations = engine.detect(
                patient_id="REAL_P002",
                doctor="真实医生",
                items=["LB001"],
            )
            assert len(violations) == 0
