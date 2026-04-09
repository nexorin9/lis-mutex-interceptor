"""数据加载模块"""
import csv
import json
import os
from pathlib import Path
from typing import Optional

import pandas as pd

from .models import LabItem, MutexRule, MutexType


class DataLoader:
    """数据加载器，用于加载检验项目、互斥规则和医嘱数据"""

    def __init__(self, data_dir: Optional[str] = None):
        """初始化数据加载器

        Args:
            data_dir: 数据目录路径，默认为项目根目录下的 data/
        """
        if data_dir is None:
            # 获取项目根目录（假设 data_loader.py 在 src/ 目录下）
            project_root = Path(__file__).parent.parent
            self.data_dir = project_root / "data"
        else:
            self.data_dir = Path(data_dir)

    def load_lab_items(self) -> list[LabItem]:
        """加载检验项目数据

        Returns:
            LabItem 对象列表
        """
        csv_path = self.data_dir / "lab_items.csv"
        items = []

        # 使用 pandas 优化 CSV 加载
        df = pd.read_csv(csv_path)

        for _, row in df.iterrows():
            item = LabItem(
                item_code=str(row["item_code"]),
                name=str(row["name"]),
                category=str(row["category"]),
                price=float(row["price"]),
                unit=str(row["unit"]),
            )
            items.append(item)

        return items

    def load_mutex_rules(self) -> list[MutexRule]:
        """加载互斥规则数据

        Returns:
            MutexRule 对象列表
        """
        csv_path = self.data_dir / "mutex_rules.csv"
        rules = []

        # 使用 pandas 优化 CSV 加载
        df = pd.read_csv(csv_path)

        for _, row in df.iterrows():
            # 将 mutex_type 字符串转换为 MutexType 枚举
            mutex_type_str = str(row["mutex_type"])
            try:
                mutex_type = MutexType(mutex_type_str)
            except ValueError:
                mutex_type = MutexType.MUTUAL

            rule = MutexRule(
                rule_id=str(row["rule_id"]),
                item_a=str(row["item_a_code"]),
                item_b=str(row["item_b_code"]),
                reason=str(row["reason"]),
                priority=int(row["priority"]),
                mutex_type=mutex_type,
            )
            rules.append(rule)

        return rules

    def load_orders(self) -> list[dict]:
        """加载医嘱数据

        Returns:
            医嘱字典列表
        """
        json_path = self.data_dir / "sample_orders.json"

        with open(json_path, "r", encoding="utf-8") as f:
            orders = json.load(f)

        return orders

    def get_lab_item_by_code(self, code: str, items: Optional[list[LabItem]] = None) -> Optional[LabItem]:
        """根据检验项目代码获取检验项目

        Args:
            code: 检验项目代码
            items: 检验项目列表，如果为 None 则自动加载

        Returns:
            LabItem 对象，如果未找到则返回 None
        """
        if items is None:
            items = self.load_lab_items()

        for item in items:
            if item.item_code == code:
                return item
        return None

    def get_mutex_rules_by_item(self, item_code: str, rules: Optional[list[MutexRule]] = None) -> list[MutexRule]:
        """获取与指定检验项目相关的所有互斥规则

        Args:
            item_code: 检验项目代码
            rules: 互斥规则列表，如果为 None 则自动加载

        Returns:
            相关的 MutexRule 对象列表
        """
        if rules is None:
            rules = self.load_mutex_rules()

        related_rules = []
        for rule in rules:
            if rule.item_a == item_code or rule.item_b == item_code:
                related_rules.append(rule)

        return related_rules

    def save_mutex_rules(self, rules: list[MutexRule]) -> None:
        """保存互斥规则到CSV文件

        Args:
            rules: MutexRule 对象列表
        """
        csv_path = self.data_dir / "mutex_rules.csv"

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["rule_id", "item_a_code", "item_b_code", "reason", "priority", "mutex_type"])
            for rule in rules:
                writer.writerow([
                    rule.rule_id,
                    rule.item_a,
                    rule.item_b,
                    rule.reason,
                    rule.priority,
                    rule.mutex_type.value,
                ])
