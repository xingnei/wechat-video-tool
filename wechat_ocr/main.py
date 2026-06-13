"""
微信聊天视频OCR识别器 - 命令行入口
功能：从视频中提取帧，检测气泡，进行OCR识别，区分发送方
优化：高频抽帧 + 气泡检测 + 消息合并
"""

import argparse
import os
import sys
from datetime import datetime

from video_processor import VideoProcessor
from ocr_engine import OCREngine


def main():
    parser = argparse.ArgumentParser(
        description="微信聊天视频OCR识别器（优化版）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py --video input/chat.mp4
  python main.py --video input/chat.mp4 --interval 1 --output output/
  python main.py --video input/chat.mp4 --crop 400,100,800,600
  python main.py --video input/chat.mp4 --detect-bubbles
        """
    )

    parser.add_argument("--video", required=True, help="视频文件路径")
    parser.add_argument("--interval", type=float, default=1.0, help="抽帧间隔（秒），默认1秒")
    parser.add_argument("--output", default="output", help="输出目录，默认output/")
    parser.add_argument("--crop", help="裁剪坐标 x,y,w,h（可选）")
    parser.add_argument("--no-crop", action="store_true", help="不裁剪，使用完整帧")
    parser.add_argument("--gpu", action="store_true", help="使用GPU加速OCR")
    parser.add_argument("--min-confidence", type=float, default=0.6, help="OCR最小置信度，默认0.6")
    parser.add_argument("--save-json", action="store_true", help="保存识别结果为JSON")
    parser.add_argument("--detect-bubbles", action="store_true", help="检测聊天气泡并识别发送方")
    parser.add_argument("--merge-text", action="store_true", help="合并截断的文字")

    args = parser.parse_args()

    # 检查视频文件
    if not os.path.exists(args.video):
        print(f"错误: 视频文件不存在: {args.video}")
        sys.exit(1)

    # 创建输出目录
    os.makedirs(args.output, exist_ok=True)

    print("=" * 50)
    print("微信聊天视频OCR识别器（优化版）")
    print("=" * 50)
    print(f"视频文件: {args.video}")
    print(f"抽帧间隔: {args.interval}秒")
    print(f"输出目录: {args.output}")
    print(f"气泡检测: {'开启' if args.detect_bubbles else '关闭'}")
    print(f"文字合并: {'开启' if args.merge_text else '关闭'}")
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
    cropped_paths = frame_paths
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

        cropped_paths = processor.batch_crop(frame_paths, crop_coords)
        print(f"裁剪完成: {len(cropped_paths)} 帧")
    else:
        print("[步骤2] 跳过裁剪")
    print()

    # 步骤3：气泡检测（可选）
    bubbles_map = {}
    if args.detect_bubbles:
        print("[步骤3] 检测聊天气泡...")
        for i, frame_path in enumerate(frame_paths):
            bubbles = processor.detect_bubbles(frame_path)
            if bubbles:
                # 将气泡映射到裁剪后的图片
                cropped_path = cropped_paths[i] if i < len(cropped_paths) else frame_path
                bubbles_map[cropped_path] = bubbles
                print(f"  帧 {i+1}: 检测到 {len(bubbles)} 个气泡")
        print(f"气泡检测完成: {len(bubbles_map)} 帧有气泡")
    else:
        print("[步骤3] 跳过气泡检测")
    print()

    # 步骤4：OCR识别
    print("[步骤4] OCR文字识别...")
    engine = OCREngine(use_gpu=args.gpu)
    results = engine.batch_recognize(
        cropped_paths,
        min_confidence=args.min_confidence,
        bubbles_map=bubbles_map if args.detect_bubbles else None
    )

    # 文字合并（可选）
    if args.merge_text:
        print("[步骤5] 合并截断文字...")
        for frame_result in results:
            frame_result["ocr_results"] = engine.merge_text_lines(frame_result["ocr_results"])
        print("文字合并完成")

    # 统计识别结果
    total_texts = sum(len(r["ocr_results"]) for r in results)
    texts_with_sender = sum(1 for r in results for t in r["ocr_results"] if t.get("sender"))
    print(f"识别完成: {total_texts} 条文字，其中 {texts_with_sender} 条有发送方信息")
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
