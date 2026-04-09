#!/usr/bin/env python
"""LIS检验申请互斥实时拦截器 - CLI运行脚本

用法:
    python run.py --help
    python run.py detect ...
    python run.py ledger ...
    python run.py rules ...
    python run.py items ...
"""
import sys
from pathlib import Path

# 将项目根目录添加到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.cli import cli


if __name__ == "__main__":
    cli()
