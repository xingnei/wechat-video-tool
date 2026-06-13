"""
OCR文字识别模块
功能：使用PaddleOCR识别聊天截图中的文字和位置
优化：支持气泡区域识别、文字合并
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

    def recognize_with_sender(self, image_path, bubbles=None):
        """
        识别图片中的文字，并关联发送方

        Args:
            image_path: 图片文件路径
            bubbles: 气泡列表（来自video_processor.detect_bubbles）

        Returns:
            识别结果列表，包含发送方信息
        """
        ocr_results = self.recognize(image_path)

        if bubbles is None:
            # 没有气泡信息时，根据位置判断
            img = Image.open(image_path)
            width = img.size[0]
            for result in ocr_results:
                center_x = (result['bbox'][0] + result['bbox'][2]) / 2
                result['sender'] = 'self' if center_x > width * 0.5 else 'other'
            return ocr_results

        # 有气泡信息时，将OCR结果关联到气泡
        for result in ocr_results:
            result['sender'] = None
            text_center_x = (result['bbox'][0] + result['bbox'][2]) / 2
            text_center_y = (result['bbox'][1] + result['bbox'][3]) / 2

            # 找到包含该文字的气泡
            for bubble in bubbles:
                bx, by, bw, bh = bubble['bbox']
                # 扩大检测范围
                padding = 20
                if (bx - padding <= text_center_x <= bx + bw + padding and
                    by - padding <= text_center_y <= by + bh + padding):
                    result['sender'] = bubble['sender']
                    break

            # 如果没有匹配到气泡，根据位置判断
            if result['sender'] is None:
                img = Image.open(image_path)
                width = img.size[0]
                result['sender'] = 'self' if text_center_x > width * 0.5 else 'other'

        return ocr_results

    def batch_recognize(self, image_paths, min_confidence=0.6, bubbles_map=None):
        """
        批量识别多张图片

        Args:
            image_paths: 图片路径列表
            min_confidence: 最小置信度过滤阈值
            bubbles_map: 气泡映射 {image_path: bubbles}

        Returns:
            每张图片的识别结果列表
        """
        all_results = []

        for i, path in enumerate(image_paths):
            print(f"识别进度: {i+1}/{len(image_paths)} - {os.path.basename(path)}")

            try:
                bubbles = bubbles_map.get(path) if bubbles_map else None
                results = self.recognize_with_sender(path, bubbles)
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

    def merge_text_lines(self, ocr_results, y_threshold=30):
        """
        合并相邻的文字行（修复截断问题）

        Args:
            ocr_results: OCR识别结果列表
            y_threshold: Y坐标阈值，小于此值认为是同一行

        Returns:
            合并后的结果列表
        """
        if not ocr_results:
            return []

        # 按Y坐标排序
        sorted_results = sorted(ocr_results, key=lambda r: r['bbox'][1])

        merged = []
        current_group = [sorted_results[0]]

        for i in range(1, len(sorted_results)):
            prev = current_group[-1]
            curr = sorted_results[i]

            # 判断是否是同一行或相邻行
            prev_y_center = (prev['bbox'][1] + prev['bbox'][3]) / 2
            curr_y_center = (curr['bbox'][1] + curr['bbox'][3]) / 2

            if abs(curr_y_center - prev_y_center) < y_threshold:
                # 同一行或相邻行，合并
                current_group.append(curr)
            else:
                # 新行，处理当前组
                merged.append(self._merge_group(current_group))
                current_group = [curr]

        # 处理最后一组
        if current_group:
            merged.append(self._merge_group(current_group))

        return merged

    def _merge_group(self, group):
        """
        合并一组文字

        Args:
            group: 文字组

        Returns:
            合并后的文字信息
        """
        if len(group) == 1:
            return group[0]

        # 按X坐标排序
        sorted_group = sorted(group, key=lambda r: r['bbox'][0])

        # 合并文字
        merged_text = ''.join(r['text'] for r in sorted_group)

        # 合并边界框
        x1 = min(r['bbox'][0] for r in sorted_group)
        y1 = min(r['bbox'][1] for r in sorted_group)
        x2 = max(r['bbox'][2] for r in sorted_group)
        y2 = max(r['bbox'][3] for r in sorted_group)

        # 平均置信度
        avg_confidence = sum(r['confidence'] for r in sorted_group) / len(sorted_group)

        # 获取发送方（如果有的话）
        sender = sorted_group[0].get('sender')

        return {
            "text": merged_text,
            "bbox": [x1, y1, x2, y2],
            "confidence": avg_confidence,
            "sender": sender
        }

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
    print("OCR引擎模块已加载（优化版：支持气泡关联和文字合并）")
    print("使用方法:")
    print("  engine = OCREngine()")
    print("  results = engine.recognize_with_sender('image.jpg', bubbles)")
    print("  merged = engine.merge_text_lines(results)")
