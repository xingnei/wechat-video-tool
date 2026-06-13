"""
微信聊天视频OCR识别器 - 命令行入口
功能：从视频中提取帧并进行OCR识别
"""

import argparse
import os
import sys
from datetime import datetime

from video_processor import VideoProcessor
from ocr_engine import OCREngine


def main():
    parser = argparse.ArgumentParser(
        description="微信聊天视频OCR识别器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py --video input/chat.mp4
  python main.py --video input/chat.mp4 --interval 3 --output output/
  python main.py --video input/chat.mp4 --crop 400,100,800,600
        """
    )

    parser.add_argument("--video", required=True, help="视频文件路径")
    parser.add_argument("--interval", type=float, default=2.0, help="抽帧间隔（秒），默认2秒")
    parser.add_argument("--output", default="output", help="输出目录，默认output/")
    parser.add_argument("--crop", help="裁剪坐标 x,y,w,h（可选）")
    parser.add_argument("--no-crop", action="store_true", help="不裁剪，使用完整帧")
    parser.add_argument("--gpu", action="store_true", help="使用GPU加速OCR")
    parser.add_argument("--min-confidence", type=float, default=0.6, help="OCR最小置信度，默认0.6")
    parser.add_argument("--save-json", action="store_true", help="保存识别结果为JSON")

    args = parser.parse_args()

    # 检查视频文件
    if not os.path.exists(args.video):
        print(f"错误: 视频文件不存在: {args.video}")
        sys.exit(1)

    # 创建输出目录
    os.makedirs(args.output, exist_ok=True)

    print("=" * 50)
    print("微信聊天视频OCR识别器")
    print("=" * 50)
    print(f"视频文件: {args.video}")
    print(f"抽帧间隔: {args.interval}秒")
    print(f"输出目录: {args.output}")
    print()

    # 步骤1：提取视频帧
    print("[步骤1] 提取视频帧...")
    processor = VideoProcessor(output_dir=args.output)
    frame_paths = processor.extract_frames(args.video, interval=args.interval)

    if not frame_paths:
        print("错误: 未能提取到任何帧")
        sys.exit(1)

    print(f"成功提取 {len(frame_paths)} 帧")
    print()

    # 步骤2：裁剪聊天区域
    if not args.no_crop:
        print("[步骤2] 裁剪聊天区域...")
        crop_coords = None
        if args.crop:
            try:
                crop_coords = tuple(map(int, args.crop.split(",")))
                if len(crop_coords) != 4:
                    raise ValueError
            except ValueError:
                print("错误: 裁剪坐标格式错误，应为 x,y,w,h")
                sys.exit(1)

        frame_paths = processor.batch_crop(frame_paths, crop_coords)
        print(f"裁剪完成: {len(frame_paths)} 帧")
    else:
        print("[步骤2] 跳过裁剪")
    print()

    # 步骤3：OCR识别
    print("[步骤3] OCR文字识别...")
    engine = OCREngine(use_gpu=args.gpu)
    results = engine.batch_recognize(frame_paths, min_confidence=args.min_confidence)

    # 统计识别结果
    total_texts = sum(len(r["ocr_results"]) for r in results)
    print(f"识别完成: {total_texts} 条文字")
    print()

    # 保存结果
    if args.save_json:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = os.path.join(args.output, f"ocr_results_{timestamp}.json")
        engine.save_results(results, json_path)

    print("=" * 50)
    print("处理完成！")
    print(f"输出目录: {args.output}")
    print("=" * 50)


if __name__ == "__main__":
    main()
