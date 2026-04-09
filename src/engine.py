"""CSP互斥检测引擎核心"""
from constraint import Problem, Constraint

from .models import MutexRule, MutexType, ViolationRecord, Severity, LabItem
from .data_loader import DataLoader
from datetime import datetime


class MutexEngine:
    """基于 python-constraint 的 CSP 互斥检测引擎"""

    def __init__(self, data_loader: DataLoader = None):
        """初始化互斥检测引擎

        Args:
            data_loader: 数据加载器实例，如果为 None 则创建默认实例
        """
        self.data_loader = data_loader or DataLoader()
        self._rules: list[MutexRule] = []
        self._lab_items: dict[str, LabItem] = {}  # item_code -> LabItem
        self._problem: Problem | None = None
        self._variables: list[str] = []  # 跟踪CSP变量

    def _load_data(self):
        """加载检验项目和规则数据"""
        if not self._rules:
            self._rules = self.data_loader.load_mutex_rules()
        if not self._lab_items:
            items = self.data_loader.load_lab_items()
            self._lab_items = {item.item_code: item for item in items}

    def _build_constraint_model(self):
        """构建CSP问题模型

        使用 python-constraint 构建互斥检测问题：
        - 变量：每个检验项目代码
        - 域：0 或 1（未选择 / 已选择）
        - 约束：互斥规则约束
        """
        self._problem = Problem()
        self._load_data()

        # 获取所有涉及的项目代码作为变量
        all_items = set()
        for rule in self._rules:
            all_items.add(rule.item_a)
            all_items.add(rule.item_b)

        # 设置变量和域（每个项目可选 0 或 1）
        self._variables = list(all_items)
        if self._variables:
            self._problem.addVariables(self._variables, [0, 1])

        # 添加互斥约束
        for rule in self._rules:
            self._add_constraint_for_rule(rule)

    def _add_constraint_for_rule(self, rule: MutexRule):
        """将单个互斥规则转换为CSP约束并添加到问题模型

        Args:
            rule: 互斥规则
        """
        constraint = self._rule_to_constraint(rule)
        if constraint is not None:
            self._problem.addConstraint(constraint, (rule.item_a, rule.item_b))

    def _rule_to_constraint(self, rule: MutexRule):
        """将单个互斥规则转换为python-constraint约束函数

        Args:
            rule: 互斥规则

        Returns:
            约束函数，接受(item_a, item_b)两个参数
        """
        if rule.mutex_type == MutexType.MUTUAL:
            # 双向互斥：A和B不能同时为1
            # 优先级权重用于严重程度计算，不影响约束本身
            return lambda a, b: a + b <= 1
        elif rule.mutex_type == MutexType.REPLACE:
            # 替代关系：A和B不能同时为1
            return lambda a, b: a + b <= 1
        elif rule.mutex_type == MutexType.CONTAIN:
            # 包含关系：如果A为1则B必须为1，即A=1且B=0是违规
            return lambda a, b: not (a == 1 and b == 0)
        return None

    def _batch_rules_to_constraints(self, rules: list[MutexRule]) -> list[tuple]:
        """批量将互斥规则转换为CSP约束

        Args:
            rules: 互斥规则列表

        Returns:
            约束元组列表: [(constraint_func, (var_a, var_b)), ...]
        """
        constraints = []
        for rule in rules:
            constraint = self._rule_to_constraint(rule)
            if constraint is not None:
                constraints.append((constraint, (rule.item_a, rule.item_b)))
        return constraints

    def add_mutex_rule(self, rule: MutexRule):
        """添加互斥规则到引擎

        Args:
            rule: 互斥规则
        """
        self._rules.append(rule)
        # 如果问题已构建，需要重新构建以包含新规则
        if self._problem is not None:
            self._build_constraint_model()

    def _check_mutex_violations(self, selected_items: list[str]) -> list[tuple[MutexRule, list[str]]]:
        """检查选中项目列表中的互斥违规

        Args:
            selected_items: 选中的检验项目代码列表

        Returns:
            违规元组列表: (MutexRule, [违规涉及的项目代码])
        """
        self._load_data()
        violations = []

        for rule in self._rules:
            has_a = rule.item_a in selected_items
            has_b = rule.item_b in selected_items

            if has_a and has_b:
                if rule.mutex_type == MutexType.MUTUAL:
                    # 双向互斥，两者同时存在即为违规
                    violations.append((rule, [rule.item_a, rule.item_b]))
                elif rule.mutex_type == MutexType.REPLACE:
                    # 替代关系，两者同时存在即为违规
                    violations.append((rule, [rule.item_a, rule.item_b]))
                elif rule.mutex_type == MutexType.CONTAIN:
                    # 包含关系：需要A包含B，如果只有A没有B则违规
                    # 即：选择了A项但没有选择B项（A包含B，但B不存在）
                    # 这里需要额外逻辑判断，简化处理：如果选A不选B则违规
                    pass  # 包含关系暂不自动判定

        return violations

    def detect(self, patient_id: str, doctor: str, items: list[str],
               timestamp: datetime = None, department: str = "") -> list[ViolationRecord]:
        """对单条医嘱执行互斥检测

        Args:
            patient_id: 患者ID
            doctor: 医生姓名
            items: 检验项目代码列表
            timestamp: 医嘱时间，如果为 None 则使用当前时间
            department: 科室名称

        Returns:
            ViolationRecord 列表
        """
        if timestamp is None:
            timestamp = datetime.now()

        # 重新构建模型以包含所有规则
        self._build_constraint_model()

        violations_found = []

        # 直接通过规则检查违规（高效且可靠）
        rule_violations = self._check_mutex_violations(items)

        for rule, involved_codes in rule_violations:
            # 计算严重程度
            severity = self._compute_severity(rule)

            # 生成违规描述
            message = self._format_violation_message(rule, involved_codes)

            violation = ViolationRecord(
                patient_id=patient_id,
                doctor=doctor,
                department=department,
                timestamp=timestamp,
                mutex_rule=rule,
                involved_items=involved_codes,
                severity=severity,
            )
            violations_found.append(violation)

        # 后处理：去重和排序
        violations_found = self._deduplicate_violations(violations_found)
        violations_found = self._sort_by_priority(violations_found)

        return violations_found

    def _deduplicate_violations(self, violations: list[ViolationRecord]) -> list[ViolationRecord]:
        """去除重复的违规记录

        同一患者、同一医生、同一互斥规则、相同涉及项目视为重复

        Args:
            violations: 原始违规记录列表

        Returns:
            去重后的违规记录列表
        """
        seen: set[tuple] = set()
        unique: list[ViolationRecord] = []

        for v in violations:
            # 构建去重键：patient_id + doctor + rule_id + frozenset(involved_items)
            key = (
                v.patient_id,
                v.doctor,
                v.mutex_rule.rule_id,
                frozenset(v.involved_items),
            )
            if key not in seen:
                seen.add(key)
                unique.append(v)

        return unique

    def _sort_by_priority(self, violations: list[ViolationRecord]) -> list[ViolationRecord]:
        """按优先级排序违规记录

        排序规则：
        1. 首先按严重程度降序（高 > 中 > 低）
        2. 然后按规则优先级降序
        3. 最后按时间升序（早的在前）

        Args:
            violations: 违规记录列表

        Returns:
            排序后的违规记录列表
        """
        severity_order = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}

        return sorted(
            violations,
            key=lambda v: (
                severity_order.get(v.severity, 2),
                -v.mutex_rule.priority,
                v.timestamp,
            )
        )

    def _compute_severity(self, rule: MutexRule) -> Severity:
        """计算违规严重程度

        Args:
            rule: 互斥规则

        Returns:
            严重程度枚举
        """
        # 基于优先级计算严重程度
        if rule.priority >= 8:
            return Severity.HIGH
        elif rule.priority >= 5:
            return Severity.MEDIUM
        else:
            return Severity.LOW

    def _format_violation_message(self, rule: MutexRule, involved_items: list[str]) -> str:
        """生成违规描述消息

        Args:
            rule: 互斥规则
            involved_items: 涉及的检验项目代码列表

        Returns:
            违规描述字符串
        """
        item_names = []
        for code in involved_items:
            if code in self._lab_items:
                item_names.append(f"{self._lab_items[code].name}({code})")
            else:
                item_names.append(code)

        return f"违反互斥规则 {rule.rule_id}: {' + '.join(item_names)}，原因：{rule.reason}"

    def get_rules(self) -> list[MutexRule]:
        """获取所有互斥规则"""
        self._load_data()
        return self._rules

    def get_lab_items(self) -> dict[str, LabItem]:
        """获取所有检验项目"""
        self._load_data()
        return self._lab_items
