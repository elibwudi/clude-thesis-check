"""初始化全国开放大学组织数据"""
from models import get_db, engine
from models.base import Base
from models.organization import Organization

# 全国开放大学列表
OPEN_UNIVERSITIES = [
    # 国家级
    {"name": "国家开放大学", "code": "OUchn", "quota_balance": 1000},

    # 华北地区
    {"name": "北京开放大学", "code": "BJOU", "quota_balance": 500},
    {"name": "天津开放大学", "code": "TJOU", "quota_balance": 500},
    {"name": "河北开放大学", "code": "HEOU", "quota_balance": 500},
    {"name": "山西开放大学", "code": "SXOU", "quota_balance": 500},
    {"name": "内蒙古开放大学", "code": "IMOU", "quota_balance": 500},

    # 东北地区
    {"name": "辽宁开放大学", "code": "LNOU", "quota_balance": 500},
    {"name": "沈阳开放大学", "code": "SYOU", "quota_balance": 300},
    {"name": "大连开放大学", "code": "DLOU", "quota_balance": 300},
    {"name": "吉林开放大学", "code": "JLOU", "quota_balance": 500},
    {"name": "黑龙江开放大学", "code": "HLOU", "quota_balance": 500},
    {"name": "哈尔滨开放大学", "code": "HBOU", "quota_balance": 300},

    # 华东地区
    {"name": "上海开放大学", "code": "SHOU", "quota_balance": 500},
    {"name": "江苏开放大学", "code": "JSOU", "quota_balance": 500},
    {"name": "南京开放大学", "code": "NJOU", "quota_balance": 300},
    {"name": "浙江开放大学", "code": "ZJOU", "quota_balance": 500},
    {"name": "杭州开放大学", "code": "HZOU", "quota_balance": 300},
    {"name": "宁波开放大学", "code": "NBOU", "quota_balance": 300},
    {"name": "安徽开放大学", "code": "AHO", "quota_balance": 500},
    {"name": "福建开放大学", "code": "FJO", "quota_balance": 500},
    {"name": "厦门开放大学", "code": "XMOU", "quota_balance": 300},
    {"name": "江西开放大学", "code": "JXOU", "quota_balance": 500},
    {"name": "山东开放大学", "code": "SDOU", "quota_balance": 500},
    {"name": "青岛开放大学", "code": "QDOU", "quota_balance": 300},

    # 华中地区
    {"name": "河南开放大学", "code": "HENAU", "quota_balance": 500},
    {"name": "湖北开放大学", "code": "HBO", "quota_balance": 500},
    {"name": "武汉开放大学", "code": "WHOU", "quota_balance": 300},
    {"name": "湖南开放大学", "code": "HNOU", "quota_balance": 500},
    {"name": "长沙开放大学", "code": "CSOU", "quota_balance": 300},

    # 华南地区
    {"name": "广东开放大学", "code": "GDOU", "quota_balance": 500},
    {"name": "广州开放大学", "code": "GZOU", "quota_balance": 500},
    {"name": "深圳开放大学", "code": "SZOU", "quota_balance": 300},
    {"name": "珠海开放大学", "code": "ZHOU", "quota_balance": 200},
    {"name": "东莞开放大学", "code": "DGOU", "quota_balance": 200},
    {"name": "佛山开放大学", "code": "FSOU", "quota_balance": 200},
    {"name": "汕头开放大学", "code": "STOU", "quota_balance": 200},
    {"name": "广西开放大学", "code": "GXOU", "quota_balance": 500},
    {"name": "海南开放大学", "code": "HAI", "quota_balance": 500},

    # 西南地区
    {"name": "重庆开放大学", "code": "CQOU", "quota_balance": 500},
    {"name": "四川开放大学", "code": "SCOU", "quota_balance": 500},
    {"name": "成都开放大学", "code": "CDU", "quota_balance": 300},
    {"name": "贵州开放大学", "code": "GZOU2", "quota_balance": 500},
    {"name": "云南开放大学", "code": "YNOU", "quota_balance": 500},
    {"name": "西藏开放大学", "code": "XZOU", "quota_balance": 500},

    # 西北地区
    {"name": "陕西开放大学", "code": "SNHOU", "quota_balance": 500},
    {"name": "西安开放大学", "code": "XAOU", "quota_balance": 300},
    {"name": "甘肃开放大学", "code": "GSOU", "quota_balance": 500},
    {"name": "青海开放大学", "code": "QHO", "quota_balance": 500},
    {"name": "宁夏开放大学", "code": "NXOU", "quota_balance": 500},
    {"name": "新疆开放大学", "code": "XJOU", "quota_balance": 500},
]


def init_organizations():
    """初始化组织数据"""
    db = next(get_db())

    try:
        # 检查现有组织
        existing_codes = {o.code for o in db.query(Organization).all()}
        print(f"现有组织数量: {len(existing_codes)}")

        # 添加新组织
        added_count = 0
        for org_data in OPEN_UNIVERSITIES:
            if org_data["code"] not in existing_codes:
                org = Organization(**org_data)
                db.add(org)
                added_count += 1
                print(f"添加: {org_data['name']} ({org_data['code']})")
            else:
                # 更新现有组织的名称（防止名称变化）
                existing = db.query(Organization).filter_by(code=org_data["code"]).first()
                if existing.name != org_data["name"]:
                    existing.name = org_data["name"]
                    print(f"更新: {org_data['name']} ({org_data['code']})")

        db.commit()
        print(f"\n✅ 完成! 新增 {added_count} 个组织")

        # 显示统计
        total = db.query(Organization).count()
        print(f"📊 总组织数量: {total}")

    except Exception as e:
        db.rollback()
        print(f"❌ 错误: {e}")
        raise


if __name__ == "__main__":
    init_organizations()
