"""
微信聊天数据解析器 - 命令行入口
功能：将OCR识别结果解析为结构化聊天数据
"""

import argparse
import os
import sys
import json
from datetime import datetime

from chat_parser import ChatParser


def main():
    parser = argparse.ArgumentParser(
        description="微信聊天数据解析器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py --input ocr_results.json
  python main.py --input ocr_results.json --width 1920 --output chat.json
  python main.py --input ocr_results.json --preview
        """
    )

    parser.add_argument("--input", required=True, help="OCR识别结果JSON文件路径")
    parser.add_argument("--output", help="输出文件路径（默认: output/chat_时间戳.json）")
    parser.add_argument("--width", type=int, help="屏幕宽度（用于判断消息发送方）")
    parser.add_argument("--preview", action="store_true", help="显示聊天预览")
    parser.add_argument("--title", help="指定聊天窗口标题")
    parser.add_argument("--self-name", default="我", help="自己的昵称，默认'我'")
    parser.add_argument("--other-name", help="对方的昵称")

    args = parser.parse_args()

    # 检查输入文件
    if not os.path.exists(args.input):
        print(f"错误: 输入文件不存在: {args.input}")
        sys.exit(1)

    print("=" * 50)
    print("微信聊天数据解析器")
    print("=" * 50)
    print(f"输入文件: {args.input}")
    print()

    # 加载OCR结果
    print("[步骤1] 加载OCR结果...")
    with open(args.input, 'r', encoding='utf-8') as f:
        ocr_results = json.load(f)

    print(f"加载了 {len(ocr_results)} 帧数据")
    print()

    # 解析聊天数据
    print("[步骤2] 解析聊天数据...")
    chat_parser = ChatParser()
    chat_data = chat_parser.parse(ocr_results, screen_width=args.width)

    # 覆盖自定义参数
    if args.title:
        chat_data["title"] = args.title
    if args.self_name:
        chat_data["self_name"] = args.self_name
    if args.other_name:
        chat_data["other_name"] = args.other_name

    print(f"解析完成: {chat_data['message_count']} 条消息")
    print()

    # 显示预览
    if args.preview:
        print("[预览]")
        print("-" * 40)
        print(chat_parser.format_preview(chat_data))
        print("-" * 40)
        print()

    # 保存结果
    if args.output:
        output_path = args.output
    else:
        os.makedirs("output", exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"output/chat_{timestamp}.json"

    chat_parser.export_json(chat_data, output_path)

    print("=" * 50)
    print("解析完成！")
    print(f"输出文件: {output_path}")
    print("=" * 50)


if __name__ == "__main__":
    main()
