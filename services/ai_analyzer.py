"""AI分析服务 - 支持多模型"""
import json
import base64
import time
from pathlib import Path
from typing import Dict, List
from models import get_db
from models.ai_model import AIModel
from services.page_image import extract_pages_batch, extract_page_number

# 分析Prompt模板
ANALYSIS_PROMPT = """你是一个学位论文审核专家。请按照GB/T 7713.1-2025标准对论文进行全面审核。

## 审核维度

### 1. 选题检查
- 范围适中性：选题是否适合学位论文要求
- 专业相关性：选题是否与专业方向相符
- 创新性：选题是否有一定的研究价值

### 2. 摘要检查
- 字数要求：300字以上
- 关键信息完整性：研究目的、方法、结果、结论是否齐全
- 关键词：至少3个，准确反映论文主题

### 3. 结构检查
- 章节完整性：是否包含必要章节（绪论、文献综述、研究方法、结果分析、结论等）
- 逻辑通顺：段落衔接是否自然，章节过渡是否合理
- 图文对应：图表编号是否正确，是否在文中被引用

### 4. 格式检查
- 字体字号：正文、标题是否符合规范
- 行间距：是否使用标准行距
- 标点符号：使用是否正确
- 目录规范：目录层级是否清晰，页码是否准确

### 5. 参考文献检查
- GB/T 7714-2015标准：格式是否符合
- 数量要求：至少10条参考文献
- 时效性：是否包含近5年的文献

### 6. 深度逻辑检查（重点）
#### 6.1 论证一致性检查
- 论点与论据是否匹配：提出的观点是否有充分的论据支撑
- 结论推导是否合理：结论是否从研究方法和结果中合理得出
- 是否存在逻辑谬误：如以偏概全、因果倒置、偷换概念等

#### 6.2 跨章节逻辑验证
- 前后章节内容是否矛盾：检查是否存在前后表述不一致的情况
- 引用数据是否一致：同一数据在不同章节出现时数值是否一致
- 研究方法是否支撑结论：方法部分描述的研究手段是否足以得出所述结论

#### 6.3 学术规范逻辑链检查
- 问题提出→文献综述→研究方法→结果分析→结论，链条是否完整
- 绪论提出的问题是否在结论中得到了回答
- 文献综述是否为研究方法的选择提供了充分依据
- 结果分析是否与研究方法相匹配

#### 6.4 内容逻辑检查
- 概念定义是否清晰：核心概念是否有明确定义，前后使用是否一致
- 论证过程是否严密：是否存在跳跃性推理或逻辑断层
- 理论框架是否完整：是否建立了适合研究的理论框架

## 问题分类
- format: 格式问题
- content: 内容问题
- structure: 结构问题
- reference: 参考文献问题
- logic: 逻辑问题
- consistency: 一致性问题
- argument: 论证问题
- theory: 理论框架问题

## 严重程度
- low: 轻微问题，不影响整体质量
- medium: 中等问题，需要修改
- high: 严重问题，必须修改

## 输出要求
对每个发现的问题，请提供：
- issue_id: 问题编号（如 LOGIC_001, FORMAT_001等）
- category: 问题分类
- severity: 严重程度
- location: 具体位置（如"第3页第2段"）
- description: 详细问题描述
- suggestion: 具体修改建议

请以JSON格式输出分析结果，格式如下：
{
  "basic_info": {
    "title": "论文标题",
    "author": "作者",
    "word_count": "字数",
    "page_count": "页数"
  },
  "logic_analysis": {
    "argument_consistency": "论证一致性评价",
    "cross_chapter_consistency": "跨章节一致性评价",
    "academic_logic_chain": "学术逻辑链完整性评价",
    "content_logic": "内容逻辑严密性评价"
  },
  "issues": [
    {
      "issue_id": "ISSUE_001",
      "category": "logic",
      "severity": "medium",
      "location": "第3页第2段",
      "description": "问题描述",
      "suggestion": "修改建议"
    }
  ],
  "overall_evaluation": "总体评价",
  "logic_score": {
    "total": 85,
    "argument_consistency": 80,
    "cross_chapter_consistency": 90,
    "academic_logic_chain": 85,
    "content_logic": 85
  }
}
"""


def get_active_model() -> AIModel:
    """获取当前激活的AI模型"""
    db = next(get_db())
    model = db.query(AIModel).filter_by(is_active=True).first()

    if not model:
        raise Exception("没有激活的AI模型，请在管理控制台中激活一个模型")

    return model


def analyze_pdf(pdf_path: str, org_id: int, report_id: str) -> Dict:
    """
    分析PDF论文

    Args:
        pdf_path: PDF文件路径
        org_id: 租户ID
        report_id: 报告ID

    Returns:
        分析结果字典
    """
    try:
        # 获取当前激活的模型
        model = get_active_model()

        # 1. 提取PDF文本和页面图像
        text_content = extract_pdf_text(pdf_path)
        page_images = convert_pdf_to_images(pdf_path)

        # 2. 调用AI进行分析
        analysis_result = call_ai_analysis(model, text_content, page_images[:3])

        # 3. 根据问题位置提取相关页面截图
        relevant_pages = extract_relevant_pages(pdf_path, analysis_result)

        # 4. 组合结果
        result = {
            "basic_info": analysis_result.get("basic_info", {}),
            "issues": analysis_result.get("issues", []),
            "overall_evaluation": analysis_result.get("overall_evaluation", ""),
            "page_images": relevant_pages,
            "model_used": f"{model.name} ({model.model_id})",
            "org_id": org_id,
            "report_id": report_id
        }

        return result

    except Exception as e:
        raise Exception(f"AI分析失败: {str(e)}")


def extract_pdf_text(pdf_path: str) -> str:
    """提取PDF文本内容"""
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(pdf_path)
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()
        return text
    except Exception as e:
        raise Exception(f"PDF文本提取失败: {str(e)}")


def convert_pdf_to_images(pdf_path: str, dpi: int = 150) -> List[str]:
    """将PDF页面转换为图像（Base64编码）"""
    try:
        import fitz
        doc = fitz.open(pdf_path)
        images = []

        for page_num in range(len(doc)):
            page = doc[page_num]
            pix = page.get_pixmap(dpi=dpi)
            img_bytes = pix.tobytes("png")
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')
            images.append({
                "page": page_num + 1,
                "image": img_base64
            })

        doc.close()
        return images

    except Exception as e:
        raise Exception(f"PDF图像转换失败: {str(e)}")


def call_ai_analysis(model: AIModel, text_content: str, page_images: List[Dict]) -> Dict:
    """调用AI进行分析"""
    try:
        if model.provider == 'openrouter':
            return call_openrouter(model, text_content, page_images)
        elif model.provider == 'anthropic':
            return call_anthropic(model, text_content, page_images)
        elif model.provider == 'google':
            return call_google(model, text_content, page_images)
        elif model.provider == 'openai':
            return call_openai(model, text_content, page_images)
        else:
            raise Exception(f"不支持的提供商: {model.provider}")
    except Exception as e:
        raise Exception(f"AI调用失败 ({model.provider}): {str(e)}")


def call_openrouter(model: AIModel, text_content: str, page_images: List[Dict]) -> Dict:
    """通过OpenRouter调用AI"""
    import openai

    client = openai.OpenAI(
        base_url=model.api_endpoint or "https://openrouter.ai/api/v1",
        api_key=model.api_key
    )

    return call_openai_format(client, model.model_id, text_content, page_images, model.max_tokens)


def call_openai(model: AIModel, text_content: str, page_images: List[Dict]) -> Dict:
    """调用OpenAI"""
    import openai

    client = openai.OpenAI(
        api_key=model.api_key,
        base_url=model.api_endpoint or "https://api.openai.com/v1"
    )

    return call_openai_format(client, model.model_id, text_content, page_images, model.max_tokens)


def call_openai_format(client, model_id: str, text_content: str, page_images: List[Dict], max_tokens: int) -> Dict:
    """使用OpenAI格式调用"""
    # 构建消息内容
    content = [{"type": "text", "text": ANALYSIS_PROMPT}]

    # 添加文本内容
    content.append({
        "type": "text",
        "text": f"\n论文文本内容（前5000字符）：\n{text_content[:5000]}"
    })

    # 添加页面图像
    for img in page_images:
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/png;base64,{img['image']}"
            }
        })

    # 调用模型
    response = client.chat.completions.create(
        model=model_id,
        messages=[{"role": "user", "content": content}],
        temperature=0.3,
        max_tokens=max_tokens
    )

    # 解析响应
    result_text = response.choices[0].message.content

    # 尝试提取JSON
    if "```json" in result_text:
        result_text = result_text.split("```json")[1].split("```")[0].strip()
    elif "```" in result_text:
        result_text = result_text.split("```")[1].split("```")[0].strip()

    return json.loads(result_text)


def call_anthropic(model: AIModel, text_content: str, page_images: List[Dict]) -> Dict:
    """直接调用Anthropic Claude"""
    try:
        from anthropic import Anthropic

        client = Anthropic(api_key=model.api_key)

        # 构建消息
        message_content = [{"type": "text", "text": ANALYSIS_PROMPT}]

        # 添加文本
        message_content.append({
            "type": "text",
            "text": f"\n论文文本内容（前5000字符）：\n{text_content[:5000]}"
        })

        # 添加图像
        for img in page_images:
            message_content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": img['image']
                }
            })

        # 调用模型
        response = client.messages.create(
            model=model.model_id,
            max_tokens=model.max_tokens,
            messages=[{"role": "user", "content": message_content}],
            temperature=0.3
        )

        # 解析响应
        result_text = response.content[0].text

        # 尝试提取JSON
        if "```json" in result_text:
            result_text = result_text.split("```json")[1].split("```")[0].strip()
        elif "```" in result_text:
            result_text = result_text.split("```")[1].split("```")[0].strip()

        return json.loads(result_text)

    except ImportError:
        raise Exception("需要安装 anthropic 库: pip install anthropic")
    except Exception as e:
        raise Exception(f"Anthropic调用失败: {str(e)}")


def call_google(model: AIModel, text_content: str, page_images: List[Dict]) -> Dict:
    """调用Google Gemini"""
    try:
        import google.generativeai as genai

        genai.configure(api_key=model.api_key)
        genai_model = genai.GenerativeModel(model.model_id)

        # 构建内容
        prompt = ANALYSIS_PROMPT + f"\n\n论文文本内容（前5000字符）：\n{text_content[:5000]}"

        # Gemini处理图片的方式不同，需要传递图片路径
        # 这里简化处理，只传文本
        response = genai_model.generate_content(prompt)

        # 解析响应
        result_text = response.text

        # 尝试提取JSON
        if "```json" in result_text:
            result_text = result_text.split("```json")[1].split("```")[0].strip()
        elif "```" in result_text:
            result_text = result_text.split("```")[1].split("```")[0].strip()

        return json.loads(result_text)

    except ImportError:
        raise Exception("需要安装 google-generativeai 库: pip install google-generativeai")
    except Exception as e:
        raise Exception(f"Google调用失败: {str(e)}")


def extract_relevant_pages(pdf_path: str, analysis_result: Dict) -> Dict:
    """
    根据问题位置提取相关页面截图

    Returns:
        Dict: {issue_id: image_filename} 映射
    """
    page_numbers = set()

    # 从问题列表中提取页码
    for issue in analysis_result.get("issues", []):
        location = issue.get("location", "")
        page_num = extract_page_number(location)
        if page_num:
            page_numbers.add(page_num)

    # 批量提取页面截图
    return extract_pages_batch(pdf_path, page_numbers)
