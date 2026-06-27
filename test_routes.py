"""检查所有注册的路由"""
import sys
import os

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(__file__))

# 导入应用
from app import app

print("\n=== 所有注册的路由 ===")
for rule in app.url_map.iter_rules():
    print(f"{rule.rule:40} -> {rule.endpoint} [{', '.join(rule.methods - {'HEAD', 'OPTIONS'})}]")

print(f"\n=== 包含'admin'的路由 ===")
admin_routes = [r for r in app.url_map.iter_rules() if 'admin' in r.rule.lower()]
if admin_routes:
    for rule in admin_routes:
        print(f"{rule.rule:40} -> {rule.endpoint}")
else:
    print("没有找到包含'admin'的路由！")
