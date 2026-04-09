"""Ledger生成器 - 将违规记录转换为合规的Ledger格式"""
import csv
import io
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from src.models import ViolationRecord, Severity


@dataclass
class LedgerEntry:
    """Ledger条目"""
    patient_id: str
    doctor: str
    department: str
    timestamp: str
    rule_id: str
    item_a: str
    item_b: str
    reason: str
    severity: str
    priority: int


class LedgerGenerator:
    """违规记录Ledger生成器"""

    def __init__(self):
        self._records: list[ViolationRecord] = []

    def add_record(self, record: ViolationRecord) -> None:
        """添加违规记录"""
        self._records.append(record)

    def add_records(self, records: list[ViolationRecord]) -> None:
        """批量添加违规记录"""
        self._records.extend(records)

    def clear(self) -> None:
        """清空所有记录"""
        self._records.clear()

    def _to_entry(self, record: ViolationRecord) -> LedgerEntry:
        """将ViolationRecord转换为LedgerEntry"""
        return LedgerEntry(
            patient_id=record.patient_id,
            doctor=record.doctor,
            department=record.department,
            timestamp=record.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            rule_id=record.mutex_rule.rule_id,
            item_a=record.mutex_rule.item_a,
            item_b=record.mutex_rule.item_b,
            reason=record.mutex_rule.reason,
            severity=record.severity.value,
            priority=record.mutex_rule.priority,
        )

    def _compute_summary_from_entries(self, entries: list[LedgerEntry]) -> dict:
        """从Ledger条目列表计算汇总统计

        Args:
            entries: Ledger条目列表

        Returns:
            包含汇总统计信息的字典
        """
        if not entries:
            return {
                "total_count": 0,
                "by_severity": {"高": 0, "中": 0, "低": 0},
                "by_rule": {},
                "by_doctor": {},
                "by_department": {},
            }

        by_severity = {"高": 0, "中": 0, "低": 0}
        by_rule = {}
        by_doctor = {}
        by_department = {}

        for entry in entries:
            by_severity[entry.severity] = by_severity.get(entry.severity, 0) + 1
            by_rule[entry.rule_id] = by_rule.get(entry.rule_id, 0) + 1
            by_doctor[entry.doctor] = by_doctor.get(entry.doctor, 0) + 1
            by_department[entry.department] = by_department.get(entry.department, 0) + 1

        return {
            "total_count": len(entries),
            "by_severity": by_severity,
            "by_rule": by_rule,
            "by_doctor": by_doctor,
            "by_department": by_department,
        }

    def generate_violation_ledger(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        department: Optional[str] = None,
        doctor: Optional[str] = None,
        min_severity: Optional[Severity] = None,
    ) -> list[LedgerEntry]:
        """
        生成违规Ledger列表

        Args:
            start_date: 开始日期筛选
            end_date: 结束日期筛选
            department: 科室筛选
            doctor: 医生筛选
            min_severity: 最低严重程度筛选

        Returns:
            LedgerEntry列表
        """
        entries = []
        for record in self._records:
            # 时间范围过滤
            if start_date and record.timestamp < start_date:
                continue
            if end_date and record.timestamp > end_date:
                continue
            # 科室过滤
            if department and record.department != department:
                continue
            # 医生过滤
            if doctor and record.doctor != doctor:
                continue
            # 严重程度过滤
            if min_severity:
                severity_order = {Severity.LOW: 0, Severity.MEDIUM: 1, Severity.HIGH: 2}
                if severity_order.get(record.severity, 0) < severity_order.get(min_severity, 0):
                    continue

            entries.append(self._to_entry(record))

        # 按时间倒序排序
        entries.sort(key=lambda x: x.timestamp, reverse=True)
        return entries

    def generate_summary_ledger(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        department: Optional[str] = None,
    ) -> dict:
        """
        生成汇总Ledger

        Args:
            start_date: 开始日期筛选
            end_date: 结束日期筛选
            department: 科室筛选

        Returns:
            包含汇总统计信息的字典
        """
        filtered = self.generate_violation_ledger(
            start_date=start_date,
            end_date=end_date,
            department=department,
        )

        if not filtered:
            return {
                "total_count": 0,
                "by_severity": {"高": 0, "中": 0, "低": 0},
                "by_rule": {},
                "by_doctor": {},
                "by_department": {},
                "time_range": {
                    "start": start_date.isoformat() if start_date else None,
                    "end": end_date.isoformat() if end_date else None,
                },
            }

        # 按严重程度统计
        by_severity = {"高": 0, "中": 0, "低": 0}
        for entry in filtered:
            by_severity[entry.severity] = by_severity.get(entry.severity, 0) + 1

        # 按规则统计
        by_rule = {}
        for entry in filtered:
            by_rule[entry.rule_id] = by_rule.get(entry.rule_id, 0) + 1

        # 按医生统计
        by_doctor = {}
        for entry in filtered:
            by_doctor[entry.doctor] = by_doctor.get(entry.doctor, 0) + 1

        # 按科室统计
        by_department = {}
        for entry in filtered:
            by_department[entry.department] = by_department.get(entry.department, 0) + 1

        return {
            "total_count": len(filtered),
            "by_severity": by_severity,
            "by_rule": by_rule,
            "by_doctor": by_doctor,
            "by_department": by_department,
            "time_range": {
                "start": start_date.isoformat() if start_date else None,
                "end": end_date.isoformat() if end_date else None,
            },
        }

    def to_markdown(
        self,
        entries: Optional[list[LedgerEntry]] = None,
        title: str = "检验申请违规Ledger",
    ) -> str:
        """
        输出Markdown格式Ledger

        Args:
            entries: Ledger条目列表，None时生成全部
            title: Ledger标题

        Returns:
            Markdown格式字符串
        """
        if entries is None:
            entries = self.generate_violation_ledger()

        lines = []
        lines.append(f"# {title}")
        lines.append("")
        lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"记录总数: {len(entries)}")
        lines.append("")

        if not entries:
            lines.append("*暂无违规记录*")
            return "\n".join(lines)

        # 从entries计算汇总统计
        summary = self._compute_summary_from_entries(entries)
        lines.append("## 汇总统计")
        lines.append("")
        lines.append(f"- 总违规数: {summary['total_count']}")
        lines.append(f"- 高危: {summary['by_severity']['高']}")
        lines.append(f"- 中危: {summary['by_severity']['中']}")
        lines.append(f"- 低危: {summary['by_severity']['低']}")
        if summary.get('by_department'):
            lines.append("")
            lines.append("### 按科室统计")
            for dept, count in summary['by_department'].items():
                lines.append(f"- {dept}: {count}")
        lines.append("")

        # 明细表格
        lines.append("## 违规明细")
        lines.append("")
        lines.append("| 患者ID | 科室 | 医生 | 时间 | 规则ID | 项目A | 项目B | 原因 | 严重程度 | 优先级 |")
        lines.append("|--------|------|------|------|--------|-------|-------|------|----------|--------|")

        for entry in entries:
            lines.append(
                f"| {entry.patient_id} | {entry.department} | {entry.doctor} | {entry.timestamp} | "
                f"{entry.rule_id} | {entry.item_a} | {entry.item_b} | "
                f"{entry.reason} | {entry.severity} | {entry.priority} |"
            )

        lines.append("")
        return "\n".join(lines)

    def to_csv(self, entries: Optional[list[LedgerEntry]] = None) -> str:
        """
        输出CSV格式Ledger

        Args:
            entries: Ledger条目列表，None时生成全部

        Returns:
            CSV格式字符串
        """
        if entries is None:
            entries = self.generate_violation_ledger()

        output = io.StringIO()
        writer = csv.writer(output)

        # 写入表头
        writer.writerow([
            "患者ID", "科室", "医生", "时间", "规则ID",
            "项目A", "项目B", "原因", "严重程度", "优先级"
        ])

        # 写入数据
        for entry in entries:
            writer.writerow([
                entry.patient_id,
                entry.department,
                entry.doctor,
                entry.timestamp,
                entry.rule_id,
                entry.item_a,
                entry.item_b,
                entry.reason,
                entry.severity,
                entry.priority,
            ])

        return output.getvalue()

    def to_dict(self, entries: Optional[list[LedgerEntry]] = None) -> list[dict]:
        """
        转换为字典列表

        Args:
            entries: Ledger条目列表，None时生成全部

        Returns:
            字典列表
        """
        if entries is None:
            entries = self.generate_violation_ledger()

        return [
            {
                "patient_id": e.patient_id,
                "department": e.department,
                "doctor": e.doctor,
                "timestamp": e.timestamp,
                "rule_id": e.rule_id,
                "item_a": e.item_a,
                "item_b": e.item_b,
                "reason": e.reason,
                "severity": e.severity,
                "priority": e.priority,
            }
            for e in entries
        ]