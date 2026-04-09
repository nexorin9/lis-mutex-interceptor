"""Ledger生成器单元测试"""
import pytest
from datetime import datetime
from src.models import MutexRule, MutexType, ViolationRecord, Severity
from src.ledger import LedgerGenerator, LedgerEntry


class TestLedgerGenerator:
    """Ledger生成器测试类"""

    @pytest.fixture
    def ledger_generator(self):
        """创建Ledger生成器实例"""
        return LedgerGenerator()

    @pytest.fixture
    def sample_violations(self):
        """创建示例违规记录"""
        rule1 = MutexRule(
            rule_id="MR001",
            item_a="LB001",
            item_b="LB002",
            reason="AST与ALT同为肝细胞损伤标志物",
            priority=10,
            mutex_type=MutexType.MUTUAL,
        )
        rule2 = MutexRule(
            rule_id="MR003",
            item_a="LB016",
            item_b="LB017",
            reason="空腹血糖与餐后血糖重复检测",
            priority=9,
            mutex_type=MutexType.MUTUAL,
        )
        rule3 = MutexRule(
            rule_id="MR005",
            item_a="LB020",
            item_b="LB019",
            reason="TG与TC均为血脂指标",
            priority=7,
            mutex_type=MutexType.MUTUAL,
        )

        return [
            ViolationRecord(
                patient_id="P001",
                doctor="张医生",
                department="消化内科",
                timestamp=datetime(2024, 4, 1, 9, 30, 0),
                mutex_rule=rule1,
                involved_items=["LB001", "LB002"],
                severity=Severity.HIGH,
            ),
            ViolationRecord(
                patient_id="P002",
                doctor="李医生",
                department="内分泌科",
                timestamp=datetime(2024, 4, 2, 10, 15, 0),
                mutex_rule=rule2,
                involved_items=["LB016", "LB017"],
                severity=Severity.HIGH,
            ),
            ViolationRecord(
                patient_id="P003",
                doctor="王医生",
                department="心内科",
                timestamp=datetime(2024, 4, 3, 14, 20, 0),
                mutex_rule=rule3,
                involved_items=["LB020", "LB019"],
                severity=Severity.MEDIUM,
            ),
            ViolationRecord(
                patient_id="P004",
                doctor="赵医生",
                department="消化内科",
                timestamp=datetime(2024, 4, 4, 11, 0, 0),
                mutex_rule=rule1,
                involved_items=["LB001", "LB002"],
                severity=Severity.HIGH,
            ),
        ]


class TestLedgerEntryCreation(TestLedgerGenerator):
    """测试Ledger条目创建"""

    def test_add_single_record(self, ledger_generator, sample_violations):
        """测试添加单条违规记录"""
        ledger_generator.add_record(sample_violations[0])
        entries = ledger_generator.generate_violation_ledger()
        assert len(entries) == 1
        assert entries[0].patient_id == "P001"

    def test_add_multiple_records(self, ledger_generator, sample_violations):
        """测试批量添加违规记录"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        assert len(entries) == 4

    def test_clear_records(self, ledger_generator, sample_violations):
        """测试清空记录"""
        ledger_generator.add_records(sample_violations)
        ledger_generator.clear()
        entries = ledger_generator.generate_violation_ledger()
        assert len(entries) == 0


class TestViolationLedgerGeneration(TestLedgerGenerator):
    """测试违规Ledger生成"""

    def test_generate_all_violations(self, ledger_generator, sample_violations):
        """测试生成全部违规Ledger"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        assert len(entries) == 4

    def test_filter_by_department(self, ledger_generator, sample_violations):
        """测试按科室过滤"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(department="消化内科")
        assert len(entries) == 2
        assert all(e.department == "消化内科" for e in entries)

    def test_filter_by_doctor(self, ledger_generator, sample_violations):
        """测试按医生过滤"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(doctor="张医生")
        assert len(entries) == 1
        assert entries[0].doctor == "张医生"

    def test_filter_by_start_date(self, ledger_generator, sample_violations):
        """测试按开始日期过滤"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(
            start_date=datetime(2024, 4, 2, 0, 0, 0)
        )
        assert len(entries) == 3  # P002, P003, P004

    def test_filter_by_end_date(self, ledger_generator, sample_violations):
        """测试按结束日期过滤"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(
            end_date=datetime(2024, 4, 3, 23, 59, 59)
        )
        assert len(entries) == 3  # P001, P002, P003

    def test_filter_by_date_range(self, ledger_generator, sample_violations):
        """测试按日期范围过滤"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(
            start_date=datetime(2024, 4, 2, 0, 0, 0),
            end_date=datetime(2024, 4, 3, 23, 59, 59),
        )
        assert len(entries) == 2  # P002, P003

    def test_filter_by_min_severity_high(self, ledger_generator, sample_violations):
        """测试按最低严重程度过滤（高）"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(min_severity=Severity.HIGH)
        assert len(entries) == 3  # P001, P002, P004 (HIGH)
        assert all(e.severity == "高" for e in entries)

    def test_filter_by_min_severity_medium(self, ledger_generator, sample_violations):
        """测试按最低严重程度过滤（中）"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(min_severity=Severity.MEDIUM)
        assert len(entries) == 4  # 所有记录

    def test_filter_no_results(self, ledger_generator, sample_violations):
        """测试过滤后无结果"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(department="不存在的科室")
        assert len(entries) == 0

    def test_entries_sorted_by_timestamp_desc(self, ledger_generator, sample_violations):
        """测试条目按时间倒序排序"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        timestamps = [e.timestamp for e in entries]
        assert timestamps == sorted(timestamps, reverse=True)


class TestSummaryLedgerGeneration(TestLedgerGenerator):
    """测试汇总Ledger生成"""

    def test_generate_summary_all(self, ledger_generator, sample_violations):
        """测试生成全部汇总Ledger"""
        ledger_generator.add_records(sample_violations)
        summary = ledger_generator.generate_summary_ledger()
        assert summary["total_count"] == 4
        assert summary["by_severity"]["高"] == 3
        assert summary["by_severity"]["中"] == 1
        assert summary["by_severity"]["低"] == 0

    def test_generate_summary_by_department_filter(self, ledger_generator, sample_violations):
        """测试按科室过滤的汇总"""
        ledger_generator.add_records(sample_violations)
        summary = ledger_generator.generate_summary_ledger(department="消化内科")
        assert summary["total_count"] == 2
        assert summary["by_department"]["消化内科"] == 2

    def test_generate_summary_by_date_range(self, ledger_generator, sample_violations):
        """测试按日期范围的汇总"""
        ledger_generator.add_records(sample_violations)
        summary = ledger_generator.generate_summary_ledger(
            start_date=datetime(2024, 4, 1, 0, 0, 0),
            end_date=datetime(2024, 4, 2, 23, 59, 59),
        )
        assert summary["total_count"] == 2

    def test_generate_summary_empty(self, ledger_generator):
        """测试空记录的汇总"""
        summary = ledger_generator.generate_summary_ledger()
        assert summary["total_count"] == 0
        assert summary["by_severity"]["高"] == 0
        assert summary["by_severity"]["中"] == 0
        assert summary["by_severity"]["低"] == 0

    def test_summary_by_rule(self, ledger_generator, sample_violations):
        """测试按规则统计"""
        ledger_generator.add_records(sample_violations)
        summary = ledger_generator.generate_summary_ledger()
        assert summary["by_rule"]["MR001"] == 2  # P001和P004都违反MR001
        assert summary["by_rule"]["MR003"] == 1
        assert summary["by_rule"]["MR005"] == 1

    def test_summary_by_doctor(self, ledger_generator, sample_violations):
        """测试按医生统计"""
        ledger_generator.add_records(sample_violations)
        summary = ledger_generator.generate_summary_ledger()
        assert summary["by_doctor"]["张医生"] == 1
        assert summary["by_doctor"]["李医生"] == 1
        assert summary["by_doctor"]["王医生"] == 1
        assert summary["by_doctor"]["赵医生"] == 1

    def test_summary_by_department(self, ledger_generator, sample_violations):
        """测试按科室统计"""
        ledger_generator.add_records(sample_violations)
        summary = ledger_generator.generate_summary_ledger()
        assert summary["by_department"]["消化内科"] == 2
        assert summary["by_department"]["内分泌科"] == 1
        assert summary["by_department"]["心内科"] == 1

    def test_summary_time_range(self, ledger_generator, sample_violations):
        """测试汇总中的时间范围"""
        ledger_generator.add_records(sample_violations)
        summary = ledger_generator.generate_summary_ledger(
            start_date=datetime(2024, 4, 1, 0, 0, 0),
            end_date=datetime(2024, 4, 30, 23, 59, 59),
        )
        assert summary["time_range"]["start"] is not None
        assert summary["time_range"]["end"] is not None


class TestMarkdownOutput(TestLedgerGenerator):
    """测试Markdown格式输出"""

    def test_to_markdown_empty(self, ledger_generator):
        """测试空Ledger的Markdown输出"""
        md = ledger_generator.to_markdown()
        assert "# 检验申请违规Ledger" in md
        assert "记录总数: 0" in md
        assert "*暂无违规记录*" in md

    def test_to_markdown_with_entries(self, ledger_generator, sample_violations):
        """测试有记录的Markdown输出"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        md = ledger_generator.to_markdown(entries=entries)
        assert "# 检验申请违规Ledger" in md
        assert "记录总数: 4" in md
        assert "## 汇总统计" in md
        assert "## 违规明细" in md

    def test_to_markdown_contains_table(self, ledger_generator, sample_violations):
        """测试Markdown包含表格"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        md = ledger_generator.to_markdown(entries=entries)
        assert "| 患者ID | 科室 | 医生 | 时间 |" in md
        assert "|--------|------|------|------|" in md
        assert "P001" in md
        assert "LB001" in md

    def test_to_markdown_custom_title(self, ledger_generator, sample_violations):
        """测试自定义标题"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        md = ledger_generator.to_markdown(entries=entries, title="自定义标题")
        assert "# 自定义标题" in md

    def test_to_markdown_summary_stats(self, ledger_generator, sample_violations):
        """测试Markdown包含汇总统计"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        md = ledger_generator.to_markdown(entries=entries)
        assert "总违规数: 4" in md
        assert "高危: 3" in md
        assert "中危: 1" in md

    def test_to_markdown_department_stats(self, ledger_generator, sample_violations):
        """测试Markdown包含按科室统计"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        md = ledger_generator.to_markdown(entries=entries)
        assert "### 按科室统计" in md
        assert "消化内科: 2" in md


class TestCSVOutput(TestLedgerGenerator):
    """测试CSV格式输出"""

    def test_to_csv_empty(self, ledger_generator):
        """测试空Ledger的CSV输出"""
        csv_output = ledger_generator.to_csv()
        lines = csv_output.strip().split("\n")
        assert len(lines) == 1  # 只有表头
        assert "患者ID" in lines[0]

    def test_to_csv_with_entries(self, ledger_generator, sample_violations):
        """测试有记录的CSV输出"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        csv_output = ledger_generator.to_csv(entries=entries)
        lines = csv_output.strip().split("\n")
        assert len(lines) == 5  # 1表头 + 4数据

    def test_to_csv_header(self, ledger_generator):
        """测试CSV表头"""
        csv_output = ledger_generator.to_csv()
        header = csv_output.strip().split("\n")[0]
        assert "患者ID" in header
        assert "科室" in header
        assert "医生" in header
        assert "规则ID" in header
        assert "项目A" in header
        assert "项目B" in header

    def test_to_csv_data_content(self, ledger_generator, sample_violations):
        """测试CSV数据内容"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        csv_output = ledger_generator.to_csv(entries=entries)
        assert "P001" in csv_output
        assert "LB001" in csv_output
        assert "LB002" in csv_output
        assert "MR001" in csv_output


class TestDictOutput(TestLedgerGenerator):
    """测试字典格式输出"""

    def test_to_dict_empty(self, ledger_generator):
        """测试空Ledger的字典输出"""
        result = ledger_generator.to_dict()
        assert result == []

    def test_to_dict_with_entries(self, ledger_generator, sample_violations):
        """测试有记录的字典输出"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        result = ledger_generator.to_dict(entries=entries)
        assert len(result) == 4
        # 按时间倒序，P004是最新的
        assert result[0]["patient_id"] == "P004"
        assert result[0]["rule_id"] == "MR001"

    def test_to_dict_fields(self, ledger_generator, sample_violations):
        """测试字典包含所有字段"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger()
        result = ledger_generator.to_dict(entries=entries)
        first = result[0]
        assert "patient_id" in first
        assert "department" in first
        assert "doctor" in first
        assert "timestamp" in first
        assert "rule_id" in first
        assert "item_a" in first
        assert "item_b" in first
        assert "reason" in first
        assert "severity" in first
        assert "priority" in first


class TestLedgerEntry(TestLedgerGenerator):
    """测试LedgerEntry数据结构"""

    def test_ledger_entry_fields(self, ledger_generator, sample_violations):
        """测试LedgerEntry包含所有字段"""
        ledger_generator.add_record(sample_violations[0])
        entries = ledger_generator.generate_violation_ledger()
        entry = entries[0]
        assert hasattr(entry, "patient_id")
        assert hasattr(entry, "doctor")
        assert hasattr(entry, "department")
        assert hasattr(entry, "timestamp")
        assert hasattr(entry, "rule_id")
        assert hasattr(entry, "item_a")
        assert hasattr(entry, "item_b")
        assert hasattr(entry, "reason")
        assert hasattr(entry, "severity")
        assert hasattr(entry, "priority")

    def test_ledger_entry_timestamp_format(self, ledger_generator, sample_violations):
        """测试LedgerEntry时间戳格式"""
        ledger_generator.add_record(sample_violations[0])
        entries = ledger_generator.generate_violation_ledger()
        entry = entries[0]
        # 应该格式化为 YYYY-MM-DD HH:MM:SS
        assert entry.timestamp == "2024-04-01 09:30:00"


class TestCombinedFilters(TestLedgerGenerator):
    """测试组合过滤"""

    def test_filter_by_department_and_doctor(self, ledger_generator, sample_violations):
        """测试按科室和医生组合过滤"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(
            department="消化内科",
            doctor="张医生",
        )
        assert len(entries) == 1
        assert entries[0].patient_id == "P001"

    def test_filter_by_department_and_severity(self, ledger_generator, sample_violations):
        """测试按科室和严重程度组合过滤"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(
            department="消化内科",
            min_severity=Severity.HIGH,
        )
        assert len(entries) == 2
        assert all(e.severity == "高" for e in entries)

    def test_filter_by_all_criteria(self, ledger_generator, sample_violations):
        """测试多条件组合过滤"""
        ledger_generator.add_records(sample_violations)
        entries = ledger_generator.generate_violation_ledger(
            start_date=datetime(2024, 4, 1, 0, 0, 0),
            end_date=datetime(2024, 4, 4, 23, 59, 59),
            department="消化内科",
            min_severity=Severity.HIGH,
        )
        assert len(entries) == 2
        assert all(e.department == "消化内科" for e in entries)
        assert all(e.severity == "高" for e in entries)
