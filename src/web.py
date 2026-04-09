"""Flask Web应用"""
import os
from pathlib import Path
from flask import Flask, redirect, jsonify, request
from datetime import datetime

from .engine import MutexEngine
from .data_loader import DataLoader
from .ledger import LedgerGenerator
from .models import MutexType, MutexRule


def create_app(template_folder=None):
    """创建Flask应用实例

    Args:
        template_folder: 可选，模板文件夹路径，默认为项目根目录的templates文件夹

    Returns:
        Flask: 配置好的Flask应用实例
    """
    # 获取项目根目录
    project_root = Path(__file__).parent.parent

    # 确定模板文件夹路径
    if template_folder is None:
        template_folder = str(project_root / "templates")

    app = Flask(__name__, template_folder=template_folder)

    # 配置 SECRET_KEY（用于会话安全）
    secret_key = os.environ.get("FLASK_SECRET_KEY")
    if not secret_key:
        # 在开发环境下使用默认的密匙，生产环境应设置真实密匙
        secret_key = "dev-secret-key-change-in-production"
    app.config["SECRET_KEY"] = secret_key

    # 配置数据路径（project_root 已在上面定义）
    data_path = os.environ.get("DATA_PATH", str(project_root / "data"))
    app.config["DATA_PATH"] = data_path

    # 初始化引擎和数据加载器
    data_loader = DataLoader(data_path)
    engine = MutexEngine(data_loader)

    # 根路由：重定向到 /index
    @app.route("/")
    def root():
        """根路由，重定向到前端页面"""
        return redirect("/index")

    # 前端页面路由
    @app.route("/index")
    def index():
        """前端页面"""
        from flask import render_template
        return render_template("index.html")

    # 健康检查路由
    @app.route("/health")
    def health():
        """健康检查端点"""
        return jsonify({
            "status": "healthy",
            "service": "LIS检验申请互斥实时拦截器",
            "version": "1.0.0"
        })

    # 实时拦截API
    @app.route("/api/detect", methods=["POST"])
    def detect():
        """POST /api/detect: 单条医嘱互斥检测

        输入JSON:
            {
                "patient_id": str,  # 患者ID（必需）
                "doctor": str,      # 医生姓名（必需）
                "department": str,  # 科室（可选，默认"")
                "items": list[str], # 检验项目代码列表（必需）
                "timestamp": str    # ISO格式时间（可选，默认当前时间）
            }

        输出JSON:
            {
                "violations": [...],  # 违规记录列表
                "is_passed": bool,     # 是否通过（无违规=true）
                "message": str         # 结果消息
            }
        """
        # 获取JSON数据
        data = request.get_json()

        # 输入验证
        if not data:
            return jsonify({
                "error": "请求体不能为空",
                "violations": [],
                "is_passed": False,
                "message": "请提供有效的JSON数据"
            }), 400

        # 验证必需字段
        patient_id = data.get("patient_id")
        doctor = data.get("doctor")
        items = data.get("items")

        if not patient_id:
            return jsonify({
                "error": "patient_id 为必需字段",
                "violations": [],
                "is_passed": False,
                "message": "缺少必需字段: patient_id"
            }), 400

        if not doctor:
            return jsonify({
                "error": "doctor 为必需字段",
                "violations": [],
                "is_passed": False,
                "message": "缺少必需字段: doctor"
            }), 400

        if items is None:
            return jsonify({
                "error": "items 为必需字段",
                "violations": [],
                "is_passed": False,
                "message": "缺少必需字段: items"
            }), 400

        if not isinstance(items, list):
            return jsonify({
                "error": "items 必须为数组",
                "violations": [],
                "is_passed": False,
                "message": "items 必须是检验项目代码数组"
            }), 400

        # 可选字段处理
        department = data.get("department", "")

        # 解析时间戳
        timestamp = None
        if data.get("timestamp"):
            try:
                timestamp = datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                return jsonify({
                    "error": "timestamp 格式错误",
                    "violations": [],
                    "is_passed": False,
                    "message": "timestamp 应为有效的ISO格式时间字符串"
                }), 400

        # 执行检测
        try:
            violations = engine.detect(
                patient_id=patient_id,
                doctor=doctor,
                items=items,
                timestamp=timestamp,
                department=department
            )

            # 构建响应
            is_passed = len(violations) == 0

            if is_passed:
                message = f"检测通过：患者 {patient_id} 的医嘱未发现互斥违规"
            else:
                message = f"检测不通过：发现 {len(violations)} 项互斥违规"

            return jsonify({
                "violations": [v.to_dict() for v in violations],
                "is_passed": is_passed,
                "message": message
            })

        except Exception as e:
            return jsonify({
                "error": f"检测过程出错: {str(e)}",
                "violations": [],
                "is_passed": False,
                "message": "检测过程发生错误，请稍后重试"
            }), 500

    # Ledger查询API
    @app.route("/api/ledger", methods=["GET"])
    def get_ledger():
        """GET /api/ledger: 查询违规记录Ledger

        查询参数:
            start_date: str  ISO格式开始日期（可选）
            end_date: str    ISO格式结束日期（可选）
            department: str  科室名称（可选）
            page: int        页码，从1开始（可选，默认1）
            page_size: int   每页记录数（可选，默认20）

        输出JSON:
            {
                "records": [...],  # Ledger条目列表
                "total": int,       # 总记录数
                "page": int,       # 当前页码
                "page_size": int   # 每页记录数
            }
        """
        try:
            # 解析查询参数
            start_date_str = request.args.get("start_date")
            end_date_str = request.args.get("end_date")
            department = request.args.get("department")
            page = request.args.get("page", 1, type=int)
            page_size = request.args.get("page_size", 20, type=int)

            # 验证分页参数
            if page < 1:
                page = 1
            if page_size < 1:
                page_size = 20
            if page_size > 100:
                page_size = 100

            # 解析日期
            start_date = None
            end_date = None
            if start_date_str:
                try:
                    start_date = datetime.fromisoformat(start_date_str.replace("Z", "+00:00"))
                except ValueError:
                    return jsonify({
                        "error": "start_date 格式错误，应为ISO格式"
                    }), 400
            if end_date_str:
                try:
                    end_date = datetime.fromisoformat(end_date_str.replace("Z", "+00:00"))
                    # 设置为当天结束
                    end_date = end_date.replace(hour=23, minute=59, second=59)
                except ValueError:
                    return jsonify({
                        "error": "end_date 格式错误，应为ISO格式"
                    }), 400

            # 加载医嘱数据并检测
            ledger_gen = LedgerGenerator()
            orders = data_loader.load_orders()

            for order in orders:
                items = order.get("items", [])
                if not items:
                    continue
                violations = engine.detect(
                    patient_id=order.get("patient_id", ""),
                    doctor=order.get("doctor", ""),
                    department=order.get("department", ""),
                    items=items,
                    timestamp=datetime.fromisoformat(order["timestamp"].replace("Z", "+00:00")) if order.get("timestamp") else None
                )
                if violations:
                    ledger_gen.add_records(violations)

            # 生成Ledger条目
            entries = ledger_gen.generate_violation_ledger(
                start_date=start_date,
                end_date=end_date,
                department=department
            )

            # 转换条目为字典
            total = len(entries)
            entry_dicts = ledger_gen.to_dict(entries)

            # 分页
            start_idx = (page - 1) * page_size
            end_idx = start_idx + page_size
            paginated_records = entry_dicts[start_idx:end_idx]

            return jsonify({
                "records": paginated_records,
                "total": total,
                "page": page,
                "page_size": page_size
            })

        except Exception as e:
            return jsonify({
                "error": f"查询Ledger出错: {str(e)}",
                "records": [],
                "total": 0,
                "page": 1,
                "page_size": 20
            }), 500

    # 规则管理API
    @app.route("/api/rules", methods=["GET"])
    def get_rules():
        """GET /api/rules: 列出所有互斥规则

        查询参数:
            item_code: str  检验项目代码（可选，筛选与该项目相关的规则）

        输出JSON:
            {
                "rules": [...],  # 规则列表
                "total": int     # 总数
            }
        """
        try:
            item_code = request.args.get("item_code")

            if item_code:
                # 筛选与指定项目相关的规则
                rules = data_loader.get_mutex_rules_by_item(item_code)
            else:
                # 加载所有规则
                rules = data_loader.load_mutex_rules()

            return jsonify({
                "rules": [r.to_dict() for r in rules],
                "total": len(rules)
            })

        except Exception as e:
            return jsonify({
                "error": f"查询规则出错: {str(e)}",
                "rules": [],
                "total": 0
            }), 500

    @app.route("/api/rules", methods=["POST"])
    def add_rule():
        """POST /api/rules: 添加新互斥规则

        输入JSON:
            {
                "rule_id": str,       # 规则ID（必需）
                "item_a": str,        # 项目A代码（必需）
                "item_b": str,        # 项目B代码（必需）
                "reason": str,        # 互斥原因（必需）
                "priority": int,      # 优先级（必需，默认5）
                "mutex_type": str     # 互斥类型（可选，默认"互斥"）
            }

        输出JSON:
            {
                "success": bool,
                "message": str,
                "rule": {...}  # 新建的规则
            }
        """
        data = request.get_json()

        # 输入验证
        if not data:
            return jsonify({
                "success": False,
                "message": "请求体不能为空",
                "rule": None
            }), 400

        # 验证必需字段
        rule_id = data.get("rule_id")
        item_a = data.get("item_a")
        item_b = data.get("item_b")
        reason = data.get("reason")

        if not rule_id:
            return jsonify({
                "success": False,
                "message": "rule_id 为必需字段",
                "rule": None
            }), 400

        if not item_a:
            return jsonify({
                "success": False,
                "message": "item_a 为必需字段",
                "rule": None
            }), 400

        if not item_b:
            return jsonify({
                "success": False,
                "message": "item_b 为必需字段",
                "rule": None
            }), 400

        if not reason:
            return jsonify({
                "success": False,
                "message": "reason 为必需字段",
                "rule": None
            }), 400

        # 可选字段处理
        priority = data.get("priority", 5)
        if not isinstance(priority, int) or priority < 1:
            priority = 5

        mutex_type_str = data.get("mutex_type", "互斥")
        try:
            mutex_type = MutexType(mutex_type_str)
        except ValueError:
            mutex_type = MutexType.MUTUAL

        # 验证项目是否存在
        lab_items = data_loader.load_lab_items()
        item_codes = [item.item_code for item in lab_items]
        if item_a not in item_codes:
            return jsonify({
                "success": False,
                "message": f"项目A代码 {item_a} 不存在",
                "rule": None
            }), 400
        if item_b not in item_codes:
            return jsonify({
                "success": False,
                "message": f"项目B代码 {item_b} 不存在",
                "rule": None
            }), 400

        # 检查规则ID是否已存在
        existing_rules = data_loader.load_mutex_rules()
        for rule in existing_rules:
            if rule.rule_id == rule_id:
                return jsonify({
                    "success": False,
                    "message": f"规则ID {rule_id} 已存在",
                    "rule": None
                }), 400

        try:
            # 创建新规则
            new_rule = MutexRule(
                rule_id=rule_id,
                item_a=item_a,
                item_b=item_b,
                reason=reason,
                priority=priority,
                mutex_type=mutex_type
            )

            # 添加到规则列表并保存
            existing_rules.append(new_rule)
            data_loader.save_mutex_rules(existing_rules)

            # 重新构建引擎的CSP模型
            engine._build_constraint_model()

            return jsonify({
                "success": True,
                "message": f"规则 {rule_id} 添加成功",
                "rule": new_rule.to_dict()
            }), 201

        except Exception as e:
            return jsonify({
                "success": False,
                "message": f"添加规则出错: {str(e)}",
                "rule": None
            }), 500

    # 检验项目查询API
    @app.route("/api/items", methods=["GET"])
    def get_items():
        """GET /api/items: 列出所有检验项目

        查询参数:
            category: str  分类名称（可选，筛选指定分类）
            search: str    关键词（可选，搜索项目代码或名称）

        输出JSON:
            {
                "items": [...],  # 检验项目列表
                "total": int     # 总数
            }
        """
        try:
            category = request.args.get("category")
            search = request.args.get("search")

            # 加载所有检验项目
            items = data_loader.load_lab_items()

            # 分类过滤
            if category:
                items = [item for item in items if item.category == category]

            # 关键词搜索（匹配项目代码或名称）
            if search:
                search_lower = search.lower()
                items = [
                    item for item in items
                    if search_lower in item.item_code.lower() or search_lower in item.name.lower()
                ]

            return jsonify({
                "items": [item.to_dict() for item in items],
                "total": len(items)
            })

        except Exception as e:
            return jsonify({
                "error": f"查询检验项目出错: {str(e)}",
                "items": [],
                "total": 0
            }), 500

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True)