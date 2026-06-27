"""最终报告生成服务"""
import json
from pathlib import Path
from typing import Dict
from datetime import datetime

def build_final_report(case_dir: Path, report_id: str) -> Dict:
    """
    构建最终报告

    Args:
        case_dir: 案例目录
        report_id: 报告ID

    Returns:
        最终报告数据
    """
    # 读取AI分析结果
    ai_result_path = case_dir / "ai_analysis.json"
    with open(ai_result_path, 'r', encoding='utf-8') as f:
        ai_result = json.load(f)

    # 读取人工审核结果
    human_review_path = case_dir / "human_review.json"
    with open(human_review_path, 'r', encoding='utf-8') as f:
        human_review = json.load(f)

    # 筛选已采纳的问题
    confirmed_issues = []
    for decision in human_review.get("decisions", []):
        if decision.get("decision") in ["accept", "accept_with_edits"]:
            # 获取对应的截图文件名
            issue_id = decision.get("item_id", "")
            page_num = extract_page_number(decision.get("location", ""))
            image_filename = f"page_{page_num:03d}.png" if page_num else None

            confirmed_issues.append({
                "issue_id": issue_id,
                "category": decision.get("category", ""),
                "severity": decision.get("severity", ""),
                "location": decision.get("location", ""),
                "description": decision.get("description", ""),
                "suggestion": decision.get("suggestion", ""),
                "decision": decision.get("decision", ""),
                "note": decision.get("note", ""),
                "image_filename": image_filename
            })

    # 构建最终报告
    final_report = {
        "report_id": report_id,
        "basic_info": ai_result.get("basic_info", {}),
        "confirmed_issues": confirmed_issues,
        "summary": {
            "total_issues": len(ai_result.get("issues", [])),
            "confirmed_issues": len(confirmed_issues),
            "rejected_issues": len(human_review.get("decisions", [])) - len(confirmed_issues)
        },
        "reviewer": human_review.get("reviewer", ""),
        "reviewed_at": human_review.get("reviewed_at", ""),
        "generated_at": datetime.now().isoformat()
    }

    return final_report


def extract_page_number(location_text: str) -> int:
    """从位置文本中提取页码"""
    import re
    if not location_text:
        return 0

    patterns = [
        r"第\s*(\d+)\s*页",
        r"page\s*(\d+)",
        r"(\d+)页"
    ]

    for pattern in patterns:
        match = re.search(pattern, str(location_text), flags=re.IGNORECASE)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                continue

    return 0


def export_html_report(final_report: Dict, output_path: Path):
    """导出HTML格式报告"""
    html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>学位论文审核报告 - {report_id}</title>
    <style>
        body {{ font-family: "Microsoft YaHei", Arial, sans-serif; line-height: 1.6; margin: 20px; }}
        .header {{ background: #f0f0f0; padding: 20px; margin-bottom: 30px; }}
        .summary {{ display: flex; gap: 20px; margin: 20px 0; }}
        .summary-item {{ flex: 1; background: #f9f9f9; padding: 15px; border-radius: 5px; }}
        .issue {{ margin: 20px 0; padding: 15px; border-left: 4px solid #ddd; background: #fafafa; }}
        .issue.high {{ border-left-color: #dc3545; }}
        .issue.medium {{ border-left-color: #ffc107; }}
        .issue.low {{ border-left-color: #28a745; }}
        .issue h4 {{ margin: 0 0 10px 0; color: #333; }}
        .issue img {{ max-width: 100%; margin: 10px 0; border: 1px solid #ddd; }}
        .badge {{ display: inline-block; padding: 3px 8px; border-radius: 3px; font-size: 12px; }}
        .badge.high {{ background: #dc3545; color: white; }}
        .badge.medium {{ background: #ffc107; color: black; }}
        .badge.low {{ background: #28a745; color: white; }}
        .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>学位论文审核报告</h1>
        <p><strong>论文标题：</strong>{title}</p>
        <p><strong>作者：</strong>{author}</p>
        <p><strong>报告ID：</strong>{report_id}</p>
        <p><strong>生成时间：</strong>{generated_at}</p>
    </div>

    <div class="summary">
        <div class="summary-item">
            <h3>问题总数</h3>
            <p style="font-size: 24px;">{total_issues}</p>
        </div>
        <div class="summary-item">
            <h3>确认问题</h3>
            <p style="font-size: 24px; color: #dc3545;">{confirmed_issues}</p>
        </div>
        <div class="summary-item">
            <h3>驳回问题</h3>
            <p style="font-size: 24px; color: #28a745;">{rejected_issues}</p>
        </div>
    </div>

    <h2>确认问题详情</h2>
    {issues_html}

    <div class="footer">
        <p>审核人：{reviewer} | 审核时间：{reviewed_at}</p>
        <p>本报告由 学位论文AI初核系统 生成，包含AI分析和人工审核结果。</p>
    </div>
</body>
</html>
    """

    # 构建问题HTML
    issues_html = ""
    for issue in final_report.get("confirmed_issues", []):
        severity_class = issue.get("severity", "medium")
        image_html = ""
        if issue.get("image_filename"):
            image_html = f'<figure><img src="images/{issue["image_filename"]}" alt="论文截图"></figure>'

        issues_html += f"""
        <div class="issue {severity_class}">
            <h4>{issue.get('issue_id')} · {issue.get('category')} <span class="badge {severity_class}">{issue.get('severity')}</span></h4>
            <p><strong>位置：</strong>{issue.get('location')}</p>
            <p><strong>问题描述：</strong>{issue.get('description')}</p>
            <p><strong>修改建议：</strong>{issue.get('suggestion')}</p>
            {image_html}
            {f'<p><strong>人工备注：</strong>{issue.get("note")}</p>' if issue.get('note') else ''}
        </div>
        """

    # 填充模板
    html_content = html_template.format(
        report_id=final_report.get("report_id"),
        title=final_report.get("basic_info", {}).get("title", "未知"),
        author=final_report.get("basic_info", {}).get("author", "未知"),
        generated_at=final_report.get("generated_at", ""),
        total_issues=final_report.get("summary", {}).get("total_issues", 0),
        confirmed_issues=final_report.get("summary", {}).get("confirmed_issues", 0),
        rejected_issues=final_report.get("summary", {}).get("rejected_issues", 0),
        issues_html=issues_html,
        reviewer=final_report.get("reviewer", ""),
        reviewed_at=final_report.get("reviewed_at", "")
    )

    output_path.write_text(html_content, encoding='utf-8')
