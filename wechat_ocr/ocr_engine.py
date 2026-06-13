"""
OCR文字识别模块
功能：使用PaddleOCR识别聊天截图中的文字和位置
"""

import os
import json
from PIL import Image


class OCREngine:
    def __init__(self, use_gpu=False):
        """
        初始化OCR引擎

        Args:
            use_gpu: 是否使用GPU加速
        """
        try:
            from paddleocr import PaddleOCR
            self.ocr = PaddleOCR(
                use_angle_cls=True,  # 使用方向分类器
                lang='ch',           # 中文模式
                use_gpu=use_gpu,
                show_log=False       # 关闭日志
            )
            print("PaddleOCR 初始化完成")
        except ImportError:
            raise ImportError("请安装 PaddleOCR: pip install paddleocr paddlepaddle")

    def recognize(self, image_path):
        """
        识别单张图片中的所有文字

        Args:
            image_path: 图片文件路径

        Returns:
            识别结果列表: [{text, bbox, confidence}, ...]
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"图片文件不存在: {image_path}")

        result = self.ocr.ocr(image_path)

        if result is None or len(result) == 0:
            return []

        # 解析结果
        parsed_results = []
        for line in result[0]:
            bbox = line[0]  # [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
            text = line[1][0]  # 识别的文字
            confidence = line[1][1]  # 置信度

            # 转换bbox格式为 [x1, y1, x2, y2]
            x1 = min(p[0] for p in bbox)
            y1 = min(p[1] for p in bbox)
            x2 = max(p[0] for p in bbox)
            y2 = max(p[1] for p in bbox)

            parsed_results.append({
                "text": text,
                "bbox": [x1, y1, x2, y2],
                "confidence": confidence
            })

        return parsed_results

    def batch_recognize(self, image_paths, min_confidence=0.6):
        """
        批量识别多张图片

        Args:
            image_paths: 图片路径列表
            min_confidence: 最小置信度过滤阈值

        Returns:
            每张图片的识别结果列表
        """
        all_results = []

        for i, path in enumerate(image_paths):
            print(f"识别进度: {i+1}/{len(image_paths)} - {os.path.basename(path)}")

            try:
                results = self.recognize(path)
                # 过滤低置信度结果
                filtered = [r for r in results if r["confidence"] >= min_confidence]
                all_results.append({
                    "image_path": path,
                    "ocr_results": filtered
                })
            except Exception as e:
                print(f"识别失败 {path}: {e}")
                all_results.append({
                    "image_path": path,
                    "ocr_results": [],
                    "error": str(e)
                })

        return all_results

    def save_results(self, results, output_path):
        """
        保存识别结果到JSON文件

        Args:
            results: 识别结果列表
            output_path: 输出文件路径
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"结果已保存到: {output_path}")


if __name__ == "__main__":
    # 测试代码
    print("OCR引擎模块已加载")
    print("使用方法:")
    print("  engine = OCREngine()")
    print("  results = engine.recognize('image.jpg')")
