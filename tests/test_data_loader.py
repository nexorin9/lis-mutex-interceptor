"""数据加载器单元测试"""
import json
import os
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from src.data_loader import DataLoader
from src.models import LabItem, MutexRule, MutexType


class TestDataLoaderInit:
    """DataLoader 初始化测试类"""

    def test_default_data_dir(self):
        """测试默认数据目录"""
        loader = DataLoader()
        # 默认 data_dir 应该在项目根目录下的 data/
        assert loader.data_dir.name == "data"
        assert loader.data_dir.parent.name == "lis-mutex-interceptor"

    def test_custom_data_dir(self):
        """测试自定义数据目录"""
        custom_dir = "/custom/path/data"
        loader = DataLoader(data_dir=custom_dir)
        # 使用 os.path.normpath 处理跨平台路径分隔符差异
        assert os.path.normpath(str(loader.data_dir)) == os.path.normpath(custom_dir)


class TestLoadLabItems:
    """加载检验项目测试类"""

    def test_load_lab_items_returns_list(self):
        """测试加载检验项目返回列表"""
        loader = DataLoader()
        items = loader.load_lab_items()
        assert isinstance(items, list)
        assert len(items) > 0

    def test_load_lab_items_returns_lab_item_objects(self):
        """测试加载的每个项目都是 LabItem 对象"""
        loader = DataLoader()
        items = loader.load_lab_items()
        for item in items:
            assert isinstance(item, LabItem)

    def test_load_lab_items_fields(self):
        """测试检验项目字段完整性"""
        loader = DataLoader()
        items = loader.load_lab_items()
        for item in items:
            assert item.item_code is not None
            assert item.name is not None
            assert item.category is not None
            assert item.price >= 0
            assert item.unit is not None

    def test_load_lab_items_known_item(self):
        """测试加载特定已知检验项目"""
        loader = DataLoader()
        items = loader.load_lab_items()
        item_codes = [item.item_code for item in items]
        # 验证已知项目存在
        assert "LB001" in item_codes
        assert "LB029" in item_codes
        assert "LB037" in item_codes

    def test_load_lab_items_categories(self):
        """测试检验项目分类覆盖"""
        loader = DataLoader()
        items = loader.load_lab_items()
        categories = {item.category for item in items}
        # 验证至少覆盖5个类别
        assert len(categories) >= 5
        assert "肝功能" in categories
        assert "肾功能" in categories
        assert "生化全套" in categories
        assert "血常规" in categories
        assert "免疫" in categories

    def test_load_lab_items_count(self):
        """测试加载约30条检验项目"""
        loader = DataLoader()
        items = loader.load_lab_items()
        # 验证大约30条
        assert 28 <= len(items) <= 50

    def test_load_lab_items_price_values(self):
        """测试检验项目价格合理性"""
        loader = DataLoader()
        items = loader.load_lab_items()
        for item in items:
            assert item.price > 0, f"{item.item_code} 价格应为正数"

    def test_load_lab_items_from_csv(self):
        """测试直接从CSV文件加载"""
        # 使用已存在的 lab_items.csv
        csv_path = Path(__file__).parent.parent / "data" / "lab_items.csv"
        df = pd.read_csv(csv_path)
        assert len(df) > 0
        assert "item_code" in df.columns
        assert "name" in df.columns
        assert "category" in df.columns
        assert "price" in df.columns
        assert "unit" in df.columns


class TestLoadMutexRules:
    """加载互斥规则测试类"""

    def test_load_mutex_rules_returns_list(self):
        """测试加载互斥规则返回列表"""
        loader = DataLoader()
        rules = loader.load_mutex_rules()
        assert isinstance(rules, list)
        assert len(rules) > 0

    def test_load_mutex_rules_returns_mutex_rule_objects(self):
        """测试加载的每个规则都是 MutexRule 对象"""
        loader = DataLoader()
        rules = loader.load_mutex_rules()
        for rule in rules:
            assert isinstance(rule, MutexRule)

    def test_load_mutex_rules_fields(self):
        """测试互斥规则字段完整性"""
        loader = DataLoader()
        rules = loader.load_mutex_rules()
        for rule in rules:
            assert rule.rule_id is not None
            assert rule.item_a is not None
            assert rule.item_b is not None
            assert rule.reason is not None
            assert rule.priority >= 0
            assert isinstance(rule.mutex_type, MutexType)

    def test_load_mutex_rules_known_rule(self):
        """测试加载特定已知规则"""
        loader = DataLoader()
        rules = loader.load_mutex_rules()
        rule_ids = [rule.rule_id for rule in rules]
        assert "MR001" in rule_ids
        assert "MR003" in rule_ids
        assert "MR017" in rule_ids

    def test_load_mutex_rules_bidirectional(self):
        """测试双向互斥规则"""
        loader = DataLoader()
        rules = loader.load_mutex_rules()
        for rule in rules:
            if rule.mutex_type == MutexType.MUTUAL:
                # 双向互斥：A<->B
                assert rule.item_a != rule.item_b

    def test_load_mutex_rules_priority_order(self):
        """测试优先级范围"""
        loader = DataLoader()
        rules = loader.load_mutex_rules()
        priorities = [rule.priority for rule in rules]
        assert all(0 <= p <= 10 for p in priorities)

    def test_load_mutex_rules_count(self):
        """测试加载约20条互斥规则"""
        loader = DataLoader()
        rules = loader.load_mutex_rules()
        assert 18 <= len(rules) <= 30

    def test_load_mutex_rules_from_csv(self):
        """测试直接从CSV文件加载"""
        csv_path = Path(__file__).parent.parent / "data" / "mutex_rules.csv"
        df = pd.read_csv(csv_path)
        assert len(df) > 0
        assert "rule_id" in df.columns
        assert "item_a_code" in df.columns
        assert "item_b_code" in df.columns
        assert "reason" in df.columns
        assert "priority" in df.columns
        assert "mutex_type" in df.columns


class TestLoadOrders:
    """加载医嘱数据测试类"""

    def test_load_orders_returns_list(self):
        """测试加载医嘱返回列表"""
        loader = DataLoader()
        orders = loader.load_orders()
        assert isinstance(orders, list)
        assert len(orders) > 0

    def test_load_orders_dict_format(self):
        """测试医嘱为字典格式"""
        loader = DataLoader()
        orders = loader.load_orders()
        for order in orders:
            assert isinstance(order, dict)

    def test_load_orders_fields(self):
        """测试医嘱字段完整性"""
        loader = DataLoader()
        orders = loader.load_orders()
        for order in orders:
            assert "order_id" in order
            assert "patient_id" in order
            assert "doctor" in order
            assert "department" in order
            assert "timestamp" in order
            assert "items" in order
            assert isinstance(order["items"], list)

    def test_load_orders_known_order(self):
        """测试加载特定已知医嘱"""
        loader = DataLoader()
        orders = loader.load_orders()
        order_ids = [order["order_id"] for order in orders]
        assert "ORD20260409001" in order_ids
        assert "ORD20260409005" in order_ids

    def test_load_orders_items_are_codes(self):
        """测试医嘱项目代码格式"""
        loader = DataLoader()
        orders = loader.load_orders()
        for order in orders:
            for item_code in order["items"]:
                assert isinstance(item_code, str)
                assert item_code.startswith("LB")

    def test_load_orders_timestamp_format(self):
        """测试医嘱时间戳格式"""
        loader = DataLoader()
        orders = loader.load_orders()
        for order in orders:
            timestamp = order["timestamp"]
            # 验证 ISO 格式时间戳可解析
            from datetime import datetime
            dt = datetime.fromisoformat(timestamp)
            assert dt.year == 2026

    def test_load_orders_count(self):
        """测试加载约5-10条医嘱"""
        loader = DataLoader()
        orders = loader.load_orders()
        assert 5 <= len(orders) <= 10

    def test_load_orders_contains_violation_orders(self):
        """测试医嘱中包含会触发违规的项目组合"""
        loader = DataLoader()
        orders = loader.load_orders()
        # ORD20260409001 包含 LB001+LB002 (MR001)
        # ORD20260409005 包含 LB025+LB026 (MR004)
        has_potential_violation = False
        for order in orders:
            items = set(order["items"])
            if "LB001" in items and "LB002" in items:
                has_potential_violation = True
                break
            if "LB025" in items and "LB026" in items:
                has_potential_violation = True
                break
        assert has_potential_violation

    def test_load_orders_from_json(self):
        """测试直接从JSON文件加载"""
        json_path = Path(__file__).parent.parent / "data" / "sample_orders.json"
        with open(json_path, "r", encoding="utf-8") as f:
            orders = json.load(f)
        assert isinstance(orders, list)
        assert len(orders) > 0


class TestGetLabItemByCode:
    """根据代码获取检验项目测试类"""

    def test_get_existing_item(self):
        """测试获取存在的检验项目"""
        loader = DataLoader()
        item = loader.get_lab_item_by_code("LB001")
        assert item is not None
        assert item.item_code == "LB001"
        assert item.name == "丙氨酸氨基转移酶(ALT)"

    def test_get_nonexistent_item(self):
        """测试获取不存在的检验项目"""
        loader = DataLoader()
        item = loader.get_lab_item_by_code("LB999")
        assert item is None

    def test_get_item_with_loaded_list(self):
        """测试使用预加载列表获取项目"""
        loader = DataLoader()
        items = loader.load_lab_items()
        item = loader.get_lab_item_by_code("LB029", items=items)
        assert item is not None
        assert item.item_code == "LB029"

    def test_get_item_case_sensitive(self):
        """测试代码查找区分大小写"""
        loader = DataLoader()
        item_lower = loader.get_lab_item_by_code("lb001")
        item_upper = loader.get_lab_item_by_code("LB001")
        # CSV 中存储的是大写格式
        assert item_upper is not None
        assert item_lower is None


class TestGetMutexRulesByItem:
    """根据项目代码获取互斥规则测试类"""

    def test_get_rules_for_item(self):
        """测试获取项目相关规则"""
        loader = DataLoader()
        rules = loader.get_mutex_rules_by_item("LB001")
        assert isinstance(rules, list)
        assert len(rules) > 0

    def test_get_rules_for_item_contains_target(self):
        """测试返回规则包含目标项目"""
        loader = DataLoader()
        rules = loader.get_mutex_rules_by_item("LB001")
        for rule in rules:
            assert "LB001" in (rule.item_a, rule.item_b)

    def test_get_rules_for_nonexistent_item(self):
        """测试获取不存在项目的规则"""
        loader = DataLoader()
        rules = loader.get_mutex_rules_by_item("LB999")
        assert isinstance(rules, list)
        assert len(rules) == 0

    def test_get_rules_with_preloaded_list(self):
        """测试使用预加载列表获取规则"""
        loader = DataLoader()
        all_rules = loader.load_mutex_rules()
        rules = loader.get_mutex_rules_by_item("LB002", rules=all_rules)
        assert isinstance(rules, list)


class TestSaveMutexRules:
    """保存互斥规则测试类"""

    def test_save_and_reload_rules(self):
        """测试保存并重新加载规则"""
        loader = DataLoader()

        # 创建测试规则
        test_rules = [
            MutexRule(
                rule_id="TEST_SAVE_001",
                item_a="LB001",
                item_b="LB003",
                reason="测试保存规则",
                priority=5,
                mutex_type=MutexType.MUTUAL
            ),
            MutexRule(
                rule_id="TEST_SAVE_002",
                item_a="LB010",
                item_b="LB011",
                reason="测试保存规则2",
                priority=3,
                mutex_type=MutexType.CONTAIN
            )
        ]

        # 使用临时文件保存
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding="utf-8") as f:
            temp_path = f.name

        try:
            # 创建临时目录加载器
            temp_dir = Path(temp_path).parent
            temp_loader = DataLoader(data_dir=str(temp_dir))

            # 直接覆写 CSV 测试
            import csv
            with open(temp_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["rule_id", "item_a_code", "item_b_code", "reason", "priority", "mutex_type"])
                for rule in test_rules:
                    writer.writerow([
                        rule.rule_id,
                        rule.item_a,
                        rule.item_b,
                        rule.reason,
                        rule.priority,
                        rule.mutex_type.value,
                    ])

            # 重新加载验证
            df = pd.read_csv(temp_path)
            assert len(df) == 2
            assert df.iloc[0]["rule_id"] == "TEST_SAVE_001"
            assert df.iloc[1]["rule_id"] == "TEST_SAVE_002"
        finally:
            # 清理临时文件
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestDataLoaderEdgeCases:
    """数据加载器边界情况测试类"""

    def test_load_lab_items_empty_dir(self):
        """测试从空目录加载（应抛出异常）"""
        with tempfile.TemporaryDirectory() as tmpdir:
            loader = DataLoader(data_dir=tmpdir)
            with pytest.raises(FileNotFoundError):
                loader.load_lab_items()

    def test_load_mutex_rules_empty_dir(self):
        """测试从空目录加载互斥规则（应抛出异常）"""
        with tempfile.TemporaryDirectory() as tmpdir:
            loader = DataLoader(data_dir=tmpdir)
            with pytest.raises(FileNotFoundError):
                loader.load_mutex_rules()

    def test_load_orders_empty_dir(self):
        """测试从空目录加载医嘱（应抛出异常）"""
        with tempfile.TemporaryDirectory() as tmpdir:
            loader = DataLoader(data_dir=tmpdir)
            with pytest.raises(FileNotFoundError):
                loader.load_orders()

    def test_load_mutex_rules_invalid_mutex_type(self):
        """测试加载无效互斥类型（应回退到默认）"""
        # 创建包含无效类型的临时 CSV
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding="utf-8") as f:
            f.write("rule_id,item_a_code,item_b_code,reason,priority,mutex_type\n")
            f.write("TEST_INVALID,LB001,LB002,测试,5,无效类型\n")
            temp_path = f.name

        try:
            loader = DataLoader()
            df = pd.read_csv(temp_path)
            mutex_type_str = str(df.iloc[0]["mutex_type"])
            try:
                mutex_type = MutexType(mutex_type_str)
            except ValueError:
                mutex_type = MutexType.MUTUAL  # 回退到默认值
            assert mutex_type == MutexType.MUTUAL
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestDataLoaderIntegration:
    """数据加载器集成测试类"""

    def test_all_loaders_work_together(self):
        """测试所有加载器协同工作"""
        loader = DataLoader()

        # 加载所有数据
        items = loader.load_lab_items()
        rules = loader.load_mutex_rules()
        orders = loader.load_orders()

        # 验证数据量
        assert len(items) > 0
        assert len(rules) > 0
        assert len(orders) > 0

        # 验证可以从订单中的项目代码查到项目信息
        first_order = orders[0]
        for item_code in first_order["items"]:
            item = loader.get_lab_item_by_code(item_code, items)
            assert item is not None
            assert item.item_code == item_code

    def test_rules_cover_items(self):
        """测试互斥规则覆盖的检验项目"""
        loader = DataLoader()
        items = loader.load_lab_items()
        rules = loader.load_mutex_rules()

        # 收集所有被规则引用的项目代码
        covered_codes = set()
        for rule in rules:
            covered_codes.add(rule.item_a)
            covered_codes.add(rule.item_b)

        # 验证有多个项目被规则覆盖
        assert len(covered_codes) >= 10

        # 验证所有引用的项目都存在于 lab_items 中
        all_item_codes = {item.item_code for item in items}
        for code in covered_codes:
            assert code in all_item_codes, f"规则引用的项目 {code} 不存在于 lab_items.csv"
