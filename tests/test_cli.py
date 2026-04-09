"""CLI模块测试"""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest
from click.testing import CliRunner

from src.cli import cli


@pytest.fixture
def runner():
    """创建CLI测试运行器"""
    return CliRunner()


@pytest.fixture
def temp_data_dir():
    """创建临时数据目录"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


class TestDetectCommand:
    """测试 detect 命令"""

    def test_detect_single_order_success(self, runner):
        """测试单条医嘱检测 - 无违规"""
        order = json.dumps({
            "patient_id": "P001",
            "doctor": "张三",
            "department": "消化内科",
            "items": ["LB001", "LB004"]  # 无互斥
        })
        result = runner.invoke(cli, ["detect", order])
        assert result.exit_code == 0
        assert "检测通过" in result.output or "violations" in result.output.lower()

    def test_detect_single_order_with_violation(self, runner):
        """测试单条医嘱检测 - 有违规"""
        # LB001和LB002是互斥的
        order = json.dumps({
            "patient_id": "P002",
            "doctor": "李医生",
            "department": "肝胆外科",
            "items": ["LB001", "LB002"]
        })
        result = runner.invoke(cli, ["detect", order])
        assert result.exit_code == 0
        assert "MR001" in result.output or "互斥" in result.output

    def test_detect_single_order_multiple_violations(self, runner):
        """测试单条医嘱检测 - 多个违规"""
        # 同时触发多个互斥
        order = json.dumps({
            "patient_id": "P003",
            "doctor": "王医生",
            "department": "急诊科",
            "items": ["LB016", "LB017", "LB025", "LB026"]
        })
        result = runner.invoke(cli, ["detect", order])
        assert result.exit_code == 0

    def test_detect_file_json(self, runner, temp_data_dir):
        """测试从JSON文件批量检测"""
        orders = [
            {
                "order_id": "ORD001",
                "patient_id": "PAT001",
                "doctor": "张医生",
                "department": "消化内科",
                "timestamp": "2026-04-09T08:30:00",
                "items": ["LB001", "LB002"]
            },
            {
                "order_id": "ORD002",
                "patient_id": "PAT002",
                "doctor": "李医生",
                "department": "内分泌科",
                "timestamp": "2026-04-09T09:15:00",
                "items": ["LB016", "LB017"]
            }
        ]
        json_path = os.path.join(temp_data_dir, "orders.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(orders, f)

        result = runner.invoke(cli, ["detect", "--file", json_path])
        assert result.exit_code == 0
        assert "检测完成" in result.output

    def test_detect_file_csv(self, runner, temp_data_dir):
        """测试从CSV文件批量检测"""
        csv_content = """patient_id,doctor,department,timestamp,items
PAT001,张医生,消化内科,2026-04-09T08:30:00,LB001;LB002
PAT002,李医生,内分泌科,2026-04-09T09:15:00,LB016;LB017"""
        csv_path = os.path.join(temp_data_dir, "orders.csv")
        with open(csv_path, "w", encoding="utf-8") as f:
            f.write(csv_content)

        result = runner.invoke(cli, ["detect", "--file", csv_path])
        assert result.exit_code == 0

    def test_detect_output_format_json(self, runner, temp_data_dir):
        """测试 --format json 输出"""
        orders = [
            {
                "patient_id": "PAT001",
                "doctor": "张医生",
                "department": "消化内科",
                "timestamp": "2026-04-09T08:30:00",
                "items": ["LB001", "LB002"]
            }
        ]
        json_path = os.path.join(temp_data_dir, "orders.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(orders, f)

        result = runner.invoke(cli, ["detect", "--file", json_path, "--format", "json"])
        assert result.exit_code == 0
        # 输出应该是JSON格式
        assert '"total_orders"' in result.output or '"total_violations"' in result.output

    def test_detect_output_format_markdown(self, runner, temp_data_dir):
        """测试 --format markdown 输出"""
        orders = [
            {
                "patient_id": "PAT001",
                "doctor": "张医生",
                "department": "消化内科",
                "timestamp": "2026-04-09T08:30:00",
                "items": ["LB001", "LB002"]
            }
        ]
        json_path = os.path.join(temp_data_dir, "orders.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(orders, f)

        result = runner.invoke(cli, ["detect", "--file", json_path, "--format", "markdown"])
        assert result.exit_code == 0

    def test_detect_output_to_file(self, runner, temp_data_dir):
        """测试 --output 输出到文件"""
        orders = [
            {
                "patient_id": "PAT001",
                "doctor": "张医生",
                "department": "消化内科",
                "timestamp": "2026-04-09T08:30:00",
                "items": ["LB001", "LB002"]
            }
        ]
        json_path = os.path.join(temp_data_dir, "orders.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(orders, f)

        output_path = os.path.join(temp_data_dir, "output.json")
        result = runner.invoke(cli, ["detect", "--file", json_path, "--output", output_path])
        assert result.exit_code == 0
        assert "已保存" in result.output
        assert os.path.exists(output_path)

    def test_detect_verbose_mode(self, runner):
        """测试 --verbose 详细输出"""
        order = json.dumps({
            "patient_id": "P001",
            "doctor": "张三",
            "department": "消化内科",
            "items": ["LB001", "LB002"]
        })
        result = runner.invoke(cli, ["detect", order, "--verbose"])
        assert result.exit_code == 0
        assert "已加载" in result.output

    def test_detect_no_input_error(self, runner):
        """测试无输入时的错误提示"""
        result = runner.invoke(cli, ["detect"])
        assert result.exit_code != 0
        assert "错误" in result.output or "请提供" in result.output

    def test_detect_invalid_json_error(self, runner):
        """测试无效JSON输入错误"""
        result = runner.invoke(cli, ["detect", "not a valid json"])
        assert result.exit_code != 0
        assert "错误" in result.output or "JSON" in result.output


class TestLedgerCommand:
    """测试 ledger 命令"""

    def test_ledger_default(self, runner):
        """测试默认ledger生成"""
        result = runner.invoke(cli, ["ledger"])
        assert result.exit_code == 0

    def test_ledger_format_json(self, runner):
        """测试 --format json"""
        result = runner.invoke(cli, ["ledger", "--format", "json"])
        assert result.exit_code == 0

    def test_ledger_format_markdown(self, runner):
        """测试 --format markdown"""
        result = runner.invoke(cli, ["ledger", "--format", "markdown"])
        assert result.exit_code == 0

    def test_ledger_format_csv(self, runner):
        """测试 --format csv"""
        result = runner.invoke(cli, ["ledger", "--format", "csv"])
        assert result.exit_code == 0

    def test_ledger_with_date_filter(self, runner):
        """测试日期过滤"""
        result = runner.invoke(cli, ["ledger", "--start-date", "2026-01-01", "--end-date", "2026-12-31"])
        assert result.exit_code == 0

    def test_ledger_with_department_filter(self, runner):
        """测试科室过滤"""
        result = runner.invoke(cli, ["ledger", "--department", "消化内科"])
        assert result.exit_code == 0

    def test_ledger_with_doctor_filter(self, runner):
        """测试医生过滤"""
        result = runner.invoke(cli, ["ledger", "--doctor", "张医生"])
        assert result.exit_code == 0

    def test_ledger_with_severity_filter(self, runner):
        """测试严重程度过滤"""
        result = runner.invoke(cli, ["ledger", "--severity", "高"])
        assert result.exit_code == 0

    def test_ledger_output_to_file(self, runner, temp_data_dir):
        """测试 --output 输出到文件"""
        output_path = os.path.join(temp_data_dir, "ledger.md")
        result = runner.invoke(cli, ["ledger", "--output", output_path])
        assert result.exit_code == 0
        assert "已保存" in result.output
        assert os.path.exists(output_path)


class TestRulesCommand:
    """测试 rules 命令"""

    def test_rules_show(self, runner):
        """测试 --show 显示所有规则"""
        result = runner.invoke(cli, ["rules", "--show"])
        assert result.exit_code == 0
        assert "MR001" in result.output or "规则ID" in result.output

    def test_rules_item_filter(self, runner):
        """测试 --item 按项目查看相关规则"""
        result = runner.invoke(cli, ["rules", "--item", "LB001"])
        assert result.exit_code == 0

    def test_rules_item_no_result(self, runner):
        """测试 --item 查询不存在的项目"""
        result = runner.invoke(cli, ["rules", "--item", "NOTEXIST"])
        assert result.exit_code == 0

    def test_rules_no_args_shows_help(self, runner):
        """测试无参数时显示帮助"""
        result = runner.invoke(cli, ["rules"])
        assert result.exit_code == 0
        assert "请使用" in result.output or "--show" in result.output


class TestItemsCommand:
    """测试 items 命令"""

    def test_items_default(self, runner):
        """测试默认显示所有项目"""
        result = runner.invoke(cli, ["items"])
        assert result.exit_code == 0
        assert "LB" in result.output or "项目代码" in result.output

    def test_items_category_filter(self, runner):
        """测试 --category 分类筛选"""
        result = runner.invoke(cli, ["items", "--category", "肝功能"])
        assert result.exit_code == 0

    def test_items_search(self, runner):
        """测试 --search 关键词搜索"""
        result = runner.invoke(cli, ["items", "--search", "ALT"])
        assert result.exit_code == 0

    def test_items_search_no_result(self, runner):
        """测试搜索无结果"""
        result = runner.invoke(cli, ["items", "--search", "NOTEXIST"])
        assert result.exit_code == 0
        assert "未找到" in result.output


class TestHelpCommand:
    """测试 --help"""

    def test_help(self, runner):
        """测试主帮助"""
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "互斥" in result.output or "LIS" in result.output

    def test_detect_help(self, runner):
        """测试 detect 子命令帮助"""
        result = runner.invoke(cli, ["detect", "--help"])
        assert result.exit_code == 0
        assert "医嘱" in result.output or "detect" in result.output.lower()

    def test_ledger_help(self, runner):
        """测试 ledger 子命令帮助"""
        result = runner.invoke(cli, ["ledger", "--help"])
        assert result.exit_code == 0
        assert "Ledger" in result.output or "ledger" in result.output.lower()

    def test_rules_help(self, runner):
        """测试 rules 子命令帮助"""
        result = runner.invoke(cli, ["rules", "--help"])
        assert result.exit_code == 0
        assert "规则" in result.output or "rules" in result.output.lower()

    def test_items_help(self, runner):
        """测试 items 子命令帮助"""
        result = runner.invoke(cli, ["items", "--help"])
        assert result.exit_code == 0
        assert "检验项目" in result.output or "items" in result.output.lower()


class TestVersionCommand:
    """测试 --version"""

    def test_version(self, runner):
        """测试版本号显示"""
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "1.0.0" in result.output