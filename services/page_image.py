"""PDF页面截图服务"""
import re
from pathlib import Path
from typing import Set, Dict
import fitz  # PyMuPDF


def extract_page_number(location_text: str) -> Optional[int]:
    """
    从位置文本中提取页码

    支持格式：
    - "第3页"
    - "第 3 页"
    - "page 3"
    - "P3"
    """
    if not location_text:
        return None

    patterns = [
        r"第\s*(\d+)\s*页",
        r"page\s*(\d+)",
        r"p(\d+)",
        r"(\d+)页"
    ]

    for pattern in patterns:
        match = re.search(pattern, str(location_text), flags=re.IGNORECASE)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                continue

    return None


def extract_page(pdf_path: str, page_num: int, dpi: int = 180) -> str:
    """
    提取单个页面截图

    Args:
        pdf_path: PDF文件路径
        page_num: 页码（从1开始）
        dpi: 分辨率

    Returns:
        截图文件保存路径
    """
    try:
        doc = fitz.open(pdf_path)

        if page_num < 1 or page_num > len(doc):
            doc.close()
            raise ValueError(f"页码 {page_num} 超出范围")

        page = doc[page_num - 1]
        pix = page.get_pixmap(dpi=dpi)

        # 生成文件名
        output_dir = Path(pdf_path).parent / "page_images"
        output_dir.mkdir(exist_ok=True)

        filename = f"page_{page_num:03d}.png"
        output_path = output_dir / filename

        pix.save(output_path)
        doc.close()

        return str(output_path)

    except Exception as e:
        raise Exception(f"页面截图提取失败: {str(e)}")


def extract_pages_batch(pdf_path: str, page_numbers: Set[int], dpi: int = 180) -> Dict[str, str]:
    """
    批量提取页面截图

    Args:
        pdf_path: PDF文件路径
        page_numbers: 页码集合
        dpi: 分辨率

    Returns:
        {issue_id: image_filename} 映射
    """
    if not page_numbers:
        return {}

    result = {}
    output_dir = Path(pdf_path).parent / "page_images"
    output_dir.mkdir(exist_ok=True)

    try:
        doc = fitz.open(pdf_path)

        for page_num in sorted(page_numbers):
            if page_num < 1 or page_num > len(doc):
                continue

            page = doc[page_num - 1]
            pix = page.get_pixmap(dpi=dpi)

            filename = f"page_{page_num:03d}.png"
            output_path = output_dir / filename
            pix.save(output_path)

            # 使用页码作为key
            result[f"page_{page_num}"] = filename

        doc.close()
        return result

    except Exception as e:
        raise Exception(f"批量页面截图提取失败: {str(e)}")


def crop_page_whitespace(image_path: str) -> str:
    """
    裁剪页面空白区域

    Args:
        image_path: 图像文件路径

    Returns:
        裁剪后的图像路径
    """
    try:
        from PIL import Image, ImageChops

        image_path = Path(image_path)
        crop_path = image_path.with_name(f"crop_{image_path.name}")

        # 如果已存在裁剪版本，直接返回
        if crop_path.exists():
            return str(crop_path)

        with Image.open(image_path) as image:
            rgb = image.convert("RGB")

            # 创建白色背景
            white = Image.new("RGB", rgb.size, (255, 255, 255))

            # 计算差异
            diff = ImageChops.difference(rgb, white)
            diff = diff.point(lambda value: 255 if value > 18 else 0)

            # 获取内容边界
            bbox = diff.getbbox()
            if not bbox:
                return str(image_path)

            # 添加边距
            pad = 28
            left = max(0, bbox[0] - pad)
            top = max(0, bbox[1] - pad)
            right = min(rgb.width, bbox[2] + pad)
            bottom = min(rgb.height, bbox[3] + pad)

            # 裁剪并保存
            rgb.crop((left, top, right, bottom)).save(crop_path)

        return str(crop_path)

    except Exception as e:
        # 裁剪失败时返回原图
        return str(image_path)
