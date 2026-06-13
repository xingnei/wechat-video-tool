"""
聊天结构化解析模块
功能：将OCR识别结果转换为结构化的聊天数据
优化：支持发送方识别、消息合并、截断修复
"""

import re
import json
from collections import defaultdict


class ChatParser:
    def __init__(self):
        """初始化聊天解析器"""
        # 时间格式匹配模式
        self.time_patterns = [
            r'^\d{1,2}:\d{2}$',                    # 14:30
            r'^\d{1,2}:\d{2}:\d{2}$',              # 14:30:25
            r'^上午\d{1,2}:\d{2}$',                 # 上午9:30
            r'^下午\d{1,2}:\d{2}$',                 # 下午2:30
            r'^昨天 \d{1,2}:\d{2}$',                # 昨天 14:30
            r'^今天 \d{1,2}:\d{2}$',                # 今天 14:30
            r'^星期[一二三四五六日] \d{1,2}:\d{2}$',  # 星期一 14:30
            r'^\d{1,2}月\d{1,2}日 \d{1,2}:\d{2}$', # 6月12日 14:30
        ]

        # 系统通知匹配模式
        self.notice_patterns = [
            r'以下是新消息',
            r'以上是打招呼的内容',
            r'你已添加了',
            r'你撤回了一条消息',
            r'对方撤回了一条消息',
            r'拍了拍',
            r'开启了朋友验证',
            r'消息已发出',
        ]

    def parse(self, ocr_results, screen_width=None):
        """
        将OCR结果解析为结构化聊天数据

        Args:
            ocr_results: OCR识别结果列表，每个元素包含:
                - image_path: 图片路径
                - ocr_results: [{text, bbox, confidence, sender?}, ...]
            screen_width: 屏幕宽度（用于判断消息发送方）

        Returns:
            结构化聊天数据
        """
        all_messages = []
        title = None
        self_name = "我"
        other_name = None

        for frame_data in ocr_results:
            frame_results = frame_data.get("ocr_results", [])

            for item in frame_results:
                text = item["text"].strip()
                bbox = item["bbox"]

                if not text:
                    continue

                # 检测窗口标题（通常在顶部）
                if title is None and bbox[1] < 100:
                    if not self._is_status_bar(text):
                        title = text
                        other_name = text

                # 检测时间通知
                if self._is_time_notice(text):
                    all_messages.append({
                        "type": "notice",
                        "content": text,
                        "source_frame": frame_data["image_path"]
                    })
                    continue

                # 检测系统通知
                if self._is_system_notice(text):
                    all_messages.append({
                        "type": "system",
                        "content": text,
                        "source_frame": frame_data["image_path"]
                    })
                    continue

                # 获取发送方：优先使用OCR结果中的sender字段
                sender = item.get("sender")
                if sender is None:
                    if screen_width:
                        sender = self._determine_sender(bbox, screen_width)
                    else:
                        estimated_width = bbox[2] * 1.67
                        sender = self._determine_sender(bbox, estimated_width)

                all_messages.append({
                    "type": "text",
                    "sender": sender,
                    "content": text,
                    "bbox": bbox,
                    "source_frame": frame_data["image_path"]
                })

        # 跨帧去重
        unique_messages = self._deduplicate_messages(all_messages)

        # 合并截断的消息
        merged_messages = self._merge_truncated_messages(unique_messages)

        # 按Y坐标排序
        sorted_messages = self._sort_messages(merged_messages)

        return {
            "title": title or "聊天窗口",
            "self_name": self_name,
            "other_name": other_name or "对方",
            "message_count": len(sorted_messages),
            "messages": sorted_messages
        }

    def _is_time_notice(self, text):
        """判断是否为时间通知"""
        for pattern in self.time_patterns:
            if re.match(pattern, text):
                return True
        return False

    def _is_system_notice(self, text):
        """判断是否为系统通知"""
        for pattern in self.notice_patterns:
            if pattern in text:
                return True
        return False

    def _is_status_bar(self, text):
        """判断是否为状态栏文字"""
        status_keywords = ["中国移动", "中国联通", "中国电信", "WiFi", "电量", "信号"]
        return any(kw in text for kw in status_keywords)

    def _determine_sender(self, bbox, screen_width):
        """
        根据文字框位置判断发送方

        Args:
            bbox: 边界框 [x1, y1, x2, y2]
            screen_width: 屏幕宽度

        Returns:
            "self" (右侧/自己) 或 "other" (左侧/对方)
        """
        center_x = (bbox[0] + bbox[2]) / 2
        return "self" if center_x > screen_width * 0.5 else "other"

    def _deduplicate_messages(self, messages):
        """
        跨帧去重：用 (type, sender, content) 作为唯一键

        Args:
            messages: 消息列表

        Returns:
            去重后的消息列表
        """
        seen = set()
        unique = []

        for msg in messages:
            key = (
                msg.get("type"),
                msg.get("sender"),
                msg.get("content")
            )

            if key not in seen:
                seen.add(key)
                unique.append(msg)

        return unique

    def _merge_truncated_messages(self, messages, y_threshold=50, time_gap=2.0):
        """
        合并截断的消息

        Args:
            messages: 消息列表
            y_threshold: Y坐标阈值
            time_gap: 时间间隔阈值（秒）

        Returns:
            合并后的消息列表
        """
        if not messages:
            return []

        # 只处理文本消息，保留通知和系统消息
        text_messages = [m for m in messages if m["type"] == "text"]
        other_messages = [m for m in messages if m["type"] != "text"]

        if not text_messages:
            return messages

        # 按Y坐标排序
        text_messages.sort(key=lambda m: m["bbox"][1] if "bbox" in m else 0)

        merged = []
        current_group = [text_messages[0]]

        for i in range(1, len(text_messages)):
            prev = current_group[-1]
            curr = text_messages[i]

            # 判断是否需要合并
            should_merge = False

            # 条件1：同一发送方
            if prev.get("sender") == curr.get("sender"):
                # 条件2：Y坐标相近
                prev_y = prev["bbox"][1]
                curr_y = curr["bbox"][1]
                if abs(curr_y - prev_y) < y_threshold:
                    should_merge = True

                # 条件3：文字可能是截断的（前一句的结尾和后一句的开头能拼接）
                if self._is_truncated(prev["content"], curr["content"]):
                    should_merge = True

            if should_merge:
                current_group.append(curr)
            else:
                merged.append(self._merge_group(current_group))
                current_group = [curr]

        # 处理最后一组
        if current_group:
            merged.append(self._merge_group(current_group))

        # 合并回完整列表
        result = other_messages + merged
        result.sort(key=lambda m: m["bbox"][1] if "bbox" in m else 0)

        return result

    def _is_truncated(self, text1, text2):
        """
        判断text2是否是text1的截断延续

        Args:
            text1: 前一句文字
            text2: 后一句文字

        Returns:
            是否是截断
        """
        # 如果前一句以不完整的标点结尾，可能是截断
        incomplete_endings = ['，', '。', '！', '？', '、', '：', '；', ',', '.', '!', '?']
        if text1 and text1[-1] not in incomplete_endings:
            # 前一句没有以标点结尾，可能是截断
            if len(text1) < 20:  # 短句可能是被截断的
                return True

        # 如果后一句以小写字母或数字开头，可能是截断
        if text2 and text2[0].islower():
            return True

        return False

    def _merge_group(self, group):
        """
        合并一组消息

        Args:
            group: 消息组

        Returns:
            合并后的消息
        """
        if len(group) == 1:
            return group[0]

        # 按X坐标排序
        sorted_group = sorted(group, key=lambda m: m["bbox"][0])

        # 合并文字
        merged_text = ''.join(m["content"] for m in sorted_group)

        # 合并边界框
        x1 = min(m["bbox"][0] for m in sorted_group)
        y1 = min(m["bbox"][1] for m in sorted_group)
        x2 = max(m["bbox"][2] for m in sorted_group)
        y2 = max(m["bbox"][3] for m in sorted_group)

        return {
            "type": "text",
            "sender": sorted_group[0].get("sender"),
            "content": merged_text,
            "bbox": [x1, y1, x2, y2],
            "source_frame": sorted_group[0].get("source_frame")
        }

    def _sort_messages(self, messages):
        """
        按Y坐标排序消息

        Args:
            messages: 消息列表

        Returns:
            排序后的消息列表
        """
        def get_y(msg):
            if "bbox" in msg:
                return msg["bbox"][1]
            return 0

        return sorted(messages, key=get_y)

    def export_json(self, chat_data, output_path):
        """
        导出为JSON文件

        Args:
            chat_data: 结构化聊天数据
            output_path: 输出文件路径
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(chat_data, f, ensure_ascii=False, indent=2)
        print(f"聊天数据已导出: {output_path}")

    def import_json(self, json_path):
        """
        从JSON文件导入

        Args:
            json_path: JSON文件路径

        Returns:
            结构化聊天数据
        """
        with open(json_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def format_preview(self, chat_data):
        """
        格式化预览聊天内容

        Args:
            chat_data: 结构化聊天数据

        Returns:
            格式化的文本预览
        """
        lines = []
        lines.append(f"标题: {chat_data['title']}")
        lines.append(f"自己: {chat_data['self_name']}")
        lines.append(f"对方: {chat_data['other_name']}")
        lines.append("-" * 40)

        for msg in chat_data["messages"]:
            if msg["type"] == "notice":
                lines.append(f"  [{msg['content']}]")
            elif msg["type"] == "system":
                lines.append(f"  --- {msg['content']} ---")
            elif msg["type"] == "text":
                prefix = "我:" if msg["sender"] == "self" else "对方:"
                lines.append(f"{prefix} {msg['content']}")

        return "\n".join(lines)


if __name__ == "__main__":
    # 测试代码
    print("聊天解析模块已加载（优化版：支持消息合并和发送方识别）")
    print("使用方法:")
    print('  parser = ChatParser()')
    print('  chat_data = parser.parse(ocr_results, screen_width=1920)')
