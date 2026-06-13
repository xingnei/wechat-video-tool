"""
视频帧提取模块
功能：从微信聊天录屏视频中提取关键帧，检测气泡，识别发送方
优化：高频抽帧 + 气泡检测 + 发送方识别
"""

import cv2
import os
import numpy as np
from skimage.metrics import structural_similarity as ssim
from datetime import datetime


class VideoProcessor:
    def __init__(self, output_dir="output"):
        """
        初始化视频处理器

        Args:
            output_dir: 输出目录路径
        """
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def extract_frames(self, video_path, interval=1.0, ssim_threshold=0.92):
        """
        从视频中按时间间隔提取帧，并去除重复帧

        Args:
            video_path: 视频文件路径
            interval: 抽帧间隔（秒），默认1秒（优化后）
            ssim_threshold: SSIM相似度阈值，超过此值视为重复帧

        Returns:
            去重后的关键帧图片路径列表
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"无法打开视频文件: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps

        print(f"视频信息: {duration:.1f}秒, {fps:.1f}FPS, {total_frames}帧")

        # 计算抽帧间隔（帧数）
        frame_interval = int(fps * interval)

        frame_paths = []
        prev_frame = None
        frame_count = 0
        saved_count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # 按间隔抽帧
            if frame_count % frame_interval == 0:
                # SSIM去重：与上一帧比较
                if prev_frame is not None:
                    similarity = self._calculate_ssim(prev_frame, frame)
                    if similarity > ssim_threshold:
                        frame_count += 1
                        continue

                # 保存帧
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"frame_{timestamp}_{saved_count:04d}.jpg"
                filepath = os.path.join(self.output_dir, filename)
                cv2.imwrite(filepath, frame, [cv2.IMWRITE_JPEG_QUALITY, 95])

                frame_paths.append(filepath)
                prev_frame = frame.copy()
                saved_count += 1

                if saved_count % 10 == 0:
                    print(f"已提取 {saved_count} 帧...")

            frame_count += 1

        cap.release()
        print(f"提取完成: 共 {saved_count} 个关键帧")
        return frame_paths

    def detect_bubbles(self, frame_path):
        """
        检测聊天气泡并识别发送方

        Args:
            frame_path: 帧图片路径

        Returns:
            气泡列表: [{
                'bbox': (x, y, w, h),
                'sender': 'self' | 'other',
                'color': 'green' | 'white',
                'text_region': (x, y, w, h)  # 气泡内的文字区域
            }, ...]
        """
        frame = cv2.imread(frame_path)
        if frame is None:
            return []

        # 转换为HSV颜色空间
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # 微信绿色气泡范围（自己发的消息）
        # 微信绿色: #95EC69 -> HSV约 (H:40, S:60%, V:93%)
        green_lower = np.array([35, 50, 180])
        green_upper = np.array([50, 180, 255])

        # 白色/浅灰色气泡范围（对方发的消息）
        white_lower = np.array([0, 0, 200])
        white_upper = np.array([180, 30, 255])

        # 检测绿色区域（自己）
        green_mask = cv2.inRange(hsv, green_lower, green_upper)

        # 检测白色区域（对方）
        white_mask = cv2.inRange(hsv, white_lower, white_upper)

        # 形态学操作，去除噪点
        kernel = np.ones((5, 5), np.uint8)
        green_mask = cv2.morphologyEx(green_mask, cv2.MORPH_CLOSE, kernel)
        green_mask = cv2.morphologyEx(green_mask, cv2.MORPH_OPEN, kernel)
        white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_CLOSE, kernel)
        white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_OPEN, kernel)

        bubbles = []

        # 查找绿色轮廓（自己）
        green_contours, _ = cv2.findContours(green_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in green_contours:
            area = cv2.contourArea(contour)
            if area > 5000:  # 过滤小区域
                x, y, w, h = cv2.boundingRect(contour)
                # 微信气泡通常是矩形，宽高比有一定范围
                aspect_ratio = w / h if h > 0 else 0
                if 0.3 < aspect_ratio < 10:
                    bubbles.append({
                        'bbox': (x, y, w, h),
                        'sender': 'self',
                        'color': 'green',
                        'text_region': (x + 10, y + 5, w - 20, h - 10)
                    })

        # 查找白色轮廓（对方）
        white_contours, _ = cv2.findContours(white_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in white_contours:
            area = cv2.contourArea(contour)
            if area > 5000:  # 过滤小区域
                x, y, w, h = cv2.boundingRect(contour)
                aspect_ratio = w / h if h > 0 else 0
                if 0.3 < aspect_ratio < 10:
                    bubbles.append({
                        'bbox': (x, y, w, h),
                        'sender': 'other',
                        'color': 'white',
                        'text_region': (x + 10, y + 5, w - 20, h - 10)
                    })

        # 按Y坐标排序（从上到下）
        bubbles.sort(key=lambda b: b['bbox'][1])

        return bubbles

    def crop_chat_area(self, frame_path, crop_coords=None):
        """
        裁剪聊天窗口区域

        Args:
            frame_path: 帧图片路径
            crop_coords: 裁剪坐标 (x, y, w, h)，None则自动检测

        Returns:
            裁剪后的图片路径
        """
        frame = cv2.imread(frame_path)
        if frame is None:
            raise ValueError(f"无法读取图片: {frame_path}")

        if crop_coords is None:
            # 自动检测：假设聊天窗口在屏幕右侧
            h, w = frame.shape[:2]
            # 裁剪右侧60%区域
            x = int(w * 0.4)
            y = int(h * 0.1)  # 去掉顶部状态栏
            crop_w = int(w * 0.58)
            crop_h = int(h * 0.85)
            crop_coords = (x, y, crop_w, crop_h)

        x, y, w, h = crop_coords
        cropped = frame[y:y+h, x:x+w]

        # 保存裁剪结果
        output_path = frame_path.replace(".jpg", "_cropped.jpg")
        cv2.imwrite(output_path, cropped, [cv2.IMWRITE_JPEG_QUALITY, 95])

        return output_path

    def crop_bubble_region(self, frame_path, bubble):
        """
        裁剪单个气泡区域

        Args:
            frame_path: 帧图片路径
            bubble: 气泡信息字典

        Returns:
            裁剪后的气泡图片路径
        """
        frame = cv2.imread(frame_path)
        if frame is None:
            return None

        x, y, w, h = bubble['bbox']
        # 扩展边界，确保包含完整气泡
        padding = 5
        x1 = max(0, x - padding)
        y1 = max(0, y - padding)
        x2 = min(frame.shape[1], x + w + padding)
        y2 = min(frame.shape[0], y + h + padding)

        cropped = frame[y1:y2, x1:x2]

        # 保存
        sender = bubble['sender']
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"bubble_{sender}_{timestamp}.jpg"
        filepath = os.path.join(self.output_dir, filename)
        cv2.imwrite(filepath, cropped, [cv2.IMWRITE_JPEG_QUALITY, 95])

        return filepath

    def _calculate_ssim(self, frame1, frame2):
        """计算两帧之间的SSIM相似度"""
        # 转换为灰度图
        gray1 = cv2.cvtColor(frame1, cv2.COLOR_BGR2GRAY)
        gray2 = cv2.cvtColor(frame2, cv2.COLOR_BGR2GRAY)

        # 调整尺寸一致
        if gray1.shape != gray2.shape:
            gray2 = cv2.resize(gray2, (gray1.shape[1], gray1.shape[0]))

        # 计算SSIM
        score, _ = ssim(gray1, gray2, full=True)
        return score

    def batch_crop(self, frame_paths, crop_coords=None):
        """
        批量裁剪

        Args:
            frame_paths: 帧图片路径列表
            crop_coords: 裁剪坐标

        Returns:
            裁剪后的图片路径列表
        """
        cropped_paths = []
        for path in frame_paths:
            try:
                cropped = self.crop_chat_area(path, crop_coords)
                cropped_paths.append(cropped)
            except Exception as e:
                print(f"裁剪失败 {path}: {e}")

        return cropped_paths


if __name__ == "__main__":
    # 测试代码
    processor = VideoProcessor(output_dir="output")

    # 示例：提取视频帧
    # frames = processor.extract_frames("input/video.mp4", interval=1.0)
    # print(f"提取了 {len(frames)} 帧")

    # 示例：检测气泡
    # bubbles = processor.detect_bubbles("frame.jpg")
    # for b in bubbles:
    #     print(f"{b['sender']}: {b['bbox']}")

    print("视频处理模块已加载（优化版：支持气泡检测）")
