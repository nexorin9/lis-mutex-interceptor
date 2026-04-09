#!/usr/bin/env python
"""LIS检验申请互斥实时拦截器 - Web服务运行脚本

用法:
    python run_web.py
    python run_web.py --help

默认启动开发服务器: http://localhost:5000
"""
import sys
from pathlib import Path

# 将项目根目录添加到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.web import create_app


if __name__ == "__main__":
    app = create_app()
    print("=" * 60)
    print("LIS检验申请互斥实时拦截器 - Web服务")
    print("=" * 60)
    print("启动开发服务器: http://localhost:5000")
    print("前端页面: http://localhost:5000/index")
    print("API文档: http://localhost:5000/health")
    print("按 Ctrl+C 停止服务器")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=True)
