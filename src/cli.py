"""CLI入口模块 - 检验申请互斥实时拦截器"""
import json
import sys
from datetime import datetime
from pathlib import Path

import click

from src.data_loader import DataLoader
from src.engine import MutexEngine
from src.ledger import LedgerGenerator
from src.models import Severity


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """LIS检验申请互斥实时拦截器

    在医嘱开立时实时检测不可同时计费的检验项目组合，
    弹出互斥告警，输出检验申请合规Ledger。
    """
    pass


@cli.command("detect")
@click.argument("input_data", required=False)
@click.option("--file", "-f", type=click.Path(exists=True), help="输入文件路径(CSV/JSON)")
@click.option("--format", "-fmt", type=click.Choice(["json", "markdown", "csv"]), default="json", help="输出格式")
@click.option("--output", "-o", type=click.Path(), help="输出文件路径")
@click.option("--verbose", "-v", is_flag=True, help="详细输出模式")
def detect(input_data, file, format, output, verbose):
    """对单条医嘱或文件进行互斥检测

    输入方式：
    \b
      1. 单条医嘱(JSON字符串)：直接传入JSON对象字符串
      2. 文件输入：使用 --file 或 -f 选项指定文件路径

    示例：
    \b
      cli.py detect '{"patient_id":"P001","doctor":"张三","items":["LB001","LB002"]}'
      cli.py detect --file orders.json --format markdown
    """
    # 初始化组件
    data_loader = DataLoader()
    engine = MutexEngine(data_loader)

    # 加载数据
    lab_items = data_loader.load_lab_items()
    mutex_rules = data_loader.load_mutex_rules()

    if verbose:
        click.echo(f"已加载 {len(lab_items)} 条检验项目")
        click.echo(f"已加载 {len(mutex_rules)} 条互斥规则")

    # 处理输入
    orders = []

    if file:
        # 从文件加载
        file_path = Path(file)
        if file_path.suffix.lower() == ".json":
            with open(file_path, "r", encoding="utf-8") as f:
                orders = json.load(f)
        elif file_path.suffix.lower() == ".csv":
            import pandas as pd
            df = pd.read_csv(file_path)
            # CSV格式转换
            orders = _csv_to_orders(df)
        else:
            click.echo("错误：不支持的文件格式，请使用 JSON 或 CSV", err=True)
            sys.exit(1)
    elif input_data:
        # 单条医嘱
        try:
            order = json.loads(input_data)
            orders = [order]
        except json.JSONDecodeError as e:
            click.echo(f"错误：JSON 解析失败 - {e}", err=True)
            sys.exit(1)
    else:
        click.echo("错误：请提供输入数据（单条医嘱JSON字符串或 --file 选项）", err=True)
        click.echo("使用 --help 查看更多帮助信息")
        sys.exit(1)

    # 执行检测
    all_violations = []

    for order in orders:
        patient_id = order.get("patient_id", "UNKNOWN")
        doctor = order.get("doctor", "UNKNOWN")
        department = order.get("department", "")
        items = order.get("items", [])
        timestamp_str = order.get("timestamp")

        if timestamp_str:
            timestamp = datetime.fromisoformat(timestamp_str)
        else:
            timestamp = datetime.now()

        violations = engine.detect(patient_id, doctor, items, timestamp, department)
        all_violations.extend(violations)

        # 单条医嘱输出
        if not file:
            if violations:
                click.echo(f"检测到 {len(violations)} 个互斥违规：")
                for v in violations:
                    click.echo(f"  - {v.mutex_rule.rule_id}: {v.mutex_rule.item_a} + {v.mutex_rule.item_b}")
                    click.echo(f"    原因：{v.mutex_rule.reason}")
                    click.echo(f"    严重程度：{v.severity.value}")
            else:
                click.echo("✓ 检测通过，无互斥违规")

    # 批量检测结果
    if file:
        if format == "json":
            result = {
                "total_orders": len(orders),
                "total_violations": len(all_violations),
                "violations": [v.to_dict() for v in all_violations],
            }
            output_str = json.dumps(result, ensure_ascii=False, indent=2)
        elif format == "markdown":
            ledger_gen = LedgerGenerator()
            ledger_gen.add_records(all_violations)
            output_str = ledger_gen.to_markdown(title="互斥检测结果")
        else:  # csv
            ledger_gen = LedgerGenerator()
            ledger_gen.add_records(all_violations)
            output_str = ledger_gen.to_csv()

        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(output_str)
            click.echo(f"结果已保存到：{output}")
        else:
            click.echo(output_str)

        # 摘要信息
        click.echo(f"\n检测完成：共 {len(orders)} 条医嘱，检测到 {len(all_violations)} 个互斥违规")


@cli.command("ledger")
@click.option("--start-date", type=str, help="开始日期 (YYYY-MM-DD)")
@click.option("--end-date", type=str, help="结束日期 (YYYY-MM-DD)")
@click.option("--department", type=str, help="科室过滤")
@click.option("--doctor", type=str, help="医生过滤")
@click.option("--severity", type=click.Choice(["高", "中", "低"]), help="最低严重程度")
@click.option("--format", "-fmt", type=click.Choice(["json", "markdown", "csv"]), default="markdown", help="输出格式")
@click.option("--output", "-o", type=click.Path(), help="输出文件路径")
def ledger(start_date, end_date, department, doctor, severity, format, output):
    """生成违规Ledger报告

    示例：
    \b
      cli.py ledger
      cli.py ledger --start-date 2026-01-01 --end-date 2026-12-31
      cli.py ledger --severity 高 --format json
    """
    # 解析日期（start_date 00:00:00, end_date 23:59:59 使其包含整天）
    if start_date:
        start = datetime.fromisoformat(start_date)
    else:
        start = None
    if end_date:
        end_dt = datetime.fromisoformat(end_date)
        # 如果时间部分为0，说明是日期-only，设置为当天23:59:59
        if end_dt.hour == 0 and end_dt.minute == 0 and end_dt.second == 0:
            end = end_dt.replace(hour=23, minute=59, second=59)
        else:
            end = end_dt
    else:
        end = None

    # 解析严重程度
    min_severity = None
    if severity:
        severity_map = {"高": Severity.HIGH, "中": Severity.MEDIUM, "低": Severity.LOW}
        min_severity = severity_map.get(severity)

    # 初始化组件
    data_loader = DataLoader()
    engine = MutexEngine(data_loader)

    # 加载所有医嘱数据
    orders = data_loader.load_orders()

    # 检测所有医嘱，收集违规记录
    ledger_gen = LedgerGenerator()

    for order in orders:
        patient_id = order.get("patient_id", "UNKNOWN")
        doctor_name = order.get("doctor", "UNKNOWN")
        order_department = order.get("department", "")
        items = order.get("items", [])
        timestamp_str = order.get("timestamp")

        if timestamp_str:
            timestamp = datetime.fromisoformat(timestamp_str)
        else:
            timestamp = datetime.now()

        violations = engine.detect(patient_id, doctor_name, items, timestamp, order_department)
        ledger_gen.add_records(violations)

    # 生成Ledger
    entries = ledger_gen.generate_violation_ledger(
        start_date=start,
        end_date=end,
        department=department,
        doctor=doctor,
        min_severity=min_severity,
    )

    summary = ledger_gen.generate_summary_ledger(start_date=start, end_date=end, department=department)

    # 输出
    if format == "json":
        result = {
            "summary": summary,
            "entries": ledger_gen.to_dict(entries),
        }
        output_str = json.dumps(result, ensure_ascii=False, indent=2)
    elif format == "markdown":
        output_str = ledger_gen.to_markdown(entries=entries, title="检验申请违规Ledger")
    else:  # csv
        output_str = ledger_gen.to_csv(entries=entries)

    if output:
        with open(output, "w", encoding="utf-8") as f:
            f.write(output_str)
        click.echo(f"Ledger已保存到：{output}")
    else:
        click.echo(output_str)


@cli.command("rules")
@click.option("--show", "-s", is_flag=True, help="显示所有互斥规则")
@click.option("--item", "-i", type=str, help="查看与指定项目相关的规则")
def rules(show, item):
    """管理互斥规则

    示例：
    \b
      cli.py rules --show
      cli.py rules --item LB001
    """
    data_loader = DataLoader()
    all_rules = data_loader.load_mutex_rules()

    if show:
        click.echo(f"共 {len(all_rules)} 条互斥规则：\n")
        click.echo(f"{'规则ID':<10} {'项目A':<10} {'项目B':<10} {'类型':<8} {'优先级':<8} {'原因'}")
        click.echo("-" * 80)

        for rule in all_rules:
            click.echo(
                f"{rule.rule_id:<10} {rule.item_a:<10} {rule.item_b:<10} "
                f"{rule.mutex_type.value:<8} {rule.priority:<8} {rule.reason}"
            )
    elif item:
        related = data_loader.get_mutex_rules_by_item(item)
        if related:
            click.echo(f"与项目 {item} 相关的互斥规则：\n")
            for rule in related:
                click.echo(f"  {rule.rule_id}: {rule.item_a} + {rule.item_b}")
                click.echo(f"    类型：{rule.mutex_type.value}，优先级：{rule.priority}")
                click.echo(f"    原因：{rule.reason}")
                click.echo()
        else:
            click.echo(f"未找到与项目 {item} 相关的互斥规则")
    else:
        click.echo("请使用 --show 显示所有规则，或 --item 查看特定项目相关规则")
        click.echo("使用 --help 查看更多帮助信息")


@cli.command("items")
@click.option("--category", "-c", type=str, help="按分类筛选")
@click.option("--search", "-s", type=str, help="关键词搜索")
def items(category, search):
    """查看检验项目

    示例：
    \b
      cli.py items
      cli.py items --category 生化全套
      cli.py items --search 肝功能
    """
    data_loader = DataLoader()
    all_items = data_loader.load_lab_items()

    # 过滤
    filtered = all_items
    if category:
        filtered = [item for item in filtered if item.category == category]
    if search:
        filtered = [
            item for item in filtered
            if search in item.name or search in item.item_code
        ]

    if filtered:
        click.echo(f"共 {len(filtered)} 个检验项目：\n")
        click.echo(f"{'项目代码':<10} {'名称':<20} {'分类':<12} {'价格':<10} {'单位'}")
        click.echo("-" * 70)

        for item in filtered:
            click.echo(
                f"{item.item_code:<10} {item.name:<20} {item.category:<12} "
                f"¥{item.price:<9.2f} {item.unit}"
            )
    else:
        click.echo("未找到匹配的检验项目")


def _csv_to_orders(df):
    """将DataFrame转换为医嘱格式"""
    orders = []
    for _, row in df.iterrows():
        order = {
            "patient_id": str(row.get("patient_id", "UNKNOWN")),
            "doctor": str(row.get("doctor", "UNKNOWN")),
            "department": str(row.get("department", "")),
            "timestamp": row.get("timestamp", datetime.now().isoformat()),
            "items": str(row.get("items", "")).split(","),  # 假设items以逗号分隔
        }
        # 清理items列表
        order["items"] = [item.strip() for item in order["items"] if item.strip()]
        orders.append(order)
    return orders


if __name__ == "__main__":
    cli()