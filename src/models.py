"""数据模型定义"""
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime
from enum import Enum


@dataclass
class LabItem:
    """检验项目数据模型"""
    item_code: str
    name: str
    category: str
    price: float
    unit: str

    def __repr__(self) -> str:
        return (
            f"LabItem(item_code={self.item_code!r}, name={self.name!r}, "
            f"category={self.category!r}, price={self.price}, unit={self.unit!r})"
        )

    def to_dict(self) -> dict:
        return {
            "item_code": self.item_code,
            "name": self.name,
            "category": self.category,
            "price": self.price,
            "unit": self.unit,
        }


class MutexType(Enum):
    """互斥类型枚举"""
    MUTUAL = "互斥"           # 双向互斥，不可同时计费
    CONTAIN = "包含"          # 包含关系，A包含B
    REPLACE = "替代"          # 可替代关系


@dataclass
class MutexRule:
    """互斥规则数据模型"""
    rule_id: str
    item_a: str
    item_b: str
    reason: str
    priority: int
    mutex_type: MutexType = MutexType.MUTUAL

    def __repr__(self) -> str:
        return (
            f"MutexRule(rule_id={self.rule_id!r}, item_a={self.item_a!r}, "
            f"item_b={self.item_b!r}, reason={self.reason!r}, "
            f"priority={self.priority}, mutex_type={self.mutex_type.value!r})"
        )

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "item_a": self.item_a,
            "item_b": self.item_b,
            "reason": self.reason,
            "priority": self.priority,
            "mutex_type": self.mutex_type.value,
        }


class Severity(Enum):
    """违规严重程度枚举"""
    HIGH = "高"
    MEDIUM = "中"
    LOW = "低"


@dataclass
class ViolationRecord:
    """违规记录数据模型"""
    patient_id: str
    doctor: str
    department: str
    timestamp: datetime
    mutex_rule: MutexRule
    involved_items: list[str]
    severity: Severity = Severity.MEDIUM

    def __repr__(self) -> str:
        return (
            f"ViolationRecord(patient_id={self.patient_id!r}, "
            f"doctor={self.doctor!r}, department={self.department!r}, "
            f"timestamp={self.timestamp!r}, "
            f"mutex_rule={self.mutex_rule.rule_id!r}, "
            f"involved_items={self.involved_items!r}, severity={self.severity.value!r})"
        )

    def to_dict(self) -> dict:
        return {
            "patient_id": self.patient_id,
            "doctor": self.doctor,
            "department": self.department,
            "timestamp": self.timestamp.isoformat(),
            "mutex_rule": self.mutex_rule.to_dict(),
            "involved_items": self.involved_items,
            "severity": self.severity.value,
        }
