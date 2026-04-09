"""示例数据生成脚本

用于生成随机医嘱数据，支持注入特定违规组合。
可独立运行：python data/generate_samples.py [--count N] [--inject] [--output FILE]

Examples:
    # 生成默认10条医嘱
    python data/generate_samples.py

    # 生成20条医嘱
    python data/generate_samples.py --count 20

    # 生成20条医嘱，其中50%包含违规组合
    python data/generate_samples.py --count 20 --inject

    # 生成30条医嘱，70%包含违规组合，输出到自定义文件
    python data/generate_samples.py --count 30 --inject 0.7 --output my_orders.json
"""
import argparse
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目根目录到路径，以便导入 src 模块
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.data_loader import DataLoader


# 科室列表
DEPARTMENTS = [
    "消化内科", "内分泌科", "肾内科", "肿瘤科", "急诊科",
    "心血管内科", "血液科", "体检科", "呼吸内科", "神经内科",
    "普外科", "骨科", "泌尿外科", "妇科", "儿科"
]

# 医生列表
DOCTORS = [
    "张医生", "李医生", "王医生", "赵医生", "刘医生",
    "周医生", "吴医生", "孙医生", "陈医生", "杨医生",
    "黄医生", "马医生", "朱医生", "胡医生", "郭医生"
]

# 病人ID前缀
PATIENT_PREFIX = "PAT"


def generate_order_id(index: int, base_date: datetime) -> str:
    """生成医嘱ID"""
    date_str = base_date.strftime("%Y%m%d")
    return f"ORD{date_str}{index:03d}"


def generate_patient_id(index: int) -> str:
    """生成病人ID"""
    return f"{PATIENT_PREFIX}{index:05d}"


def generate_timestamp(base_date: datetime, hour_offset: int = 0) -> str:
    """生成时间戳"""
    delta = timedelta(hours=random.randint(8, 18), minutes=random.randint(0, 59))
    if hour_offset:
        delta += timedelta(hours=hour_offset)
    timestamp = base_date + delta
    return timestamp.isoformat()


def select_random_items(lab_items: list, min_items: int = 3, max_items: int = 10) -> list[str]:
    """随机选择检验项目"""
    num_items = random.randint(min_items, max_items)
    selected = random.sample(lab_items, min(num_items, len(lab_items)))
    return [item.item_code for item in selected]


def get_mutex_pairs() -> list[tuple[str, str]]:
    """获取所有互斥项目对"""
    loader = DataLoader()
    rules = loader.load_mutex_rules()
    pairs = []
    for rule in rules:
        if rule.mutex_type.value == "互斥":
            pairs.append((rule.item_a, rule.item_b))
    return pairs


def inject_violation(items: list[str], mutex_pairs: list[tuple[str, str]], probability: float = 0.5) -> list[str]:
    """注入违规组合

    Args:
        items: 当前项目列表
        mutex_pairs: 互斥项目对列表
        probability: 注入概率

    Returns:
        修改后的项目列表
    """
    if not mutex_pairs or random.random() > probability:
        return items

    # 随机选择一个互斥对
    pair = random.choice(mutex_pairs)

    # 随机决定是添加第一个还是第二个项目
    if pair[0] in items:
        items = items + [pair[1]]
    elif pair[1] in items:
        items = items + [pair[0]]
    else:
        # 如果都不在，随机选择一个加入
        items = items + [random.choice(pair)]

    return items


def generate_orders(
    count: int = 10,
    inject_violations: bool = False,
    violation_probability: float = 0.5,
    base_date: datetime = None
) -> list[dict]:
    """生成随机医嘱数据

    Args:
        count: 生成数量
        inject_violations: 是否注入违规组合
        violation_probability: 违规注入概率（当 inject_violations=True 时生效）
        base_date: 基准日期，默认为当天

    Returns:
        医嘱字典列表
    """
    if base_date is None:
        base_date = datetime.now()

    loader = DataLoader()
    lab_items = loader.load_lab_items()
    lab_item_codes = [item.item_code for item in lab_items]

    mutex_pairs = get_mutex_pairs() if inject_violations else []

    orders = []
    for i in range(1, count + 1):
        # 生成基本医嘱
        order = {
            "order_id": generate_order_id(i, base_date),
            "patient_id": generate_patient_id(random.randint(1, 1000)),
            "doctor": random.choice(DOCTORS),
            "department": random.choice(DEPARTMENTS),
            "timestamp": generate_timestamp(base_date),
            "items": select_random_items(lab_items)
        }

        # 注入违规组合
        if inject_violations:
            order["items"] = inject_violation(order["items"], mutex_pairs, violation_probability)

        orders.append(order)

    return orders


def main():
    parser = argparse.ArgumentParser(
        description="生成随机医嘱示例数据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument(
        "--count", "-n",
        type=int,
        default=10,
        help="生成医嘱数量（默认: 10）"
    )
    parser.add_argument(
        "--inject", "-i",
        action="store_true",
        help="是否注入违规组合"
    )
    parser.add_argument(
        "--probability", "-p",
        type=float,
        default=0.5,
        help="违规注入概率（默认: 0.5，即50%%的医嘱包含违规）"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="输出文件路径（默认: data/sample_orders.json）"
    )
    parser.add_argument(
        "--seed", "-s",
        type=int,
        default=None,
        help="随机种子（用于复现）"
    )

    args = parser.parse_args()

    # 设置随机种子
    if args.seed is not None:
        random.seed(args.seed)

    # 生成医嘱
    orders = generate_orders(
        count=args.count,
        inject_violations=args.inject,
        violation_probability=args.probability
    )

    # 确定输出路径
    if args.output:
        output_path = Path(args.output)
    else:
        output_path = project_root / "data" / "sample_orders.json"

    # 写入文件
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2)

    print(f"已生成 {len(orders)} 条医嘱数据")
    if args.inject:
        print(f"违规注入概率: {args.probability * 100:.0f}%")
    print(f"输出文件: {output_path}")


if __name__ == "__main__":
    main()