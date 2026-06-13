"""
视频帧提取模块
功能：从微信聊天录屏视频中提取关键帧，去除重复帧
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

    def extract_frames(self, video_path, interval=2.0, ssim_threshold=0.95):
        """
        从视频中按时间间隔提取帧，并去除重复帧

        Args:
            video_path: 视频文件路径
            interval: 抽帧间隔（秒），默认2秒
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
    # frames = processor.extract_frames("input/video.mp4", interval=2.0)
    # print(f"提取了 {len(frames)} 帧")

    print("视频处理模块已加载")
