"""
微信聊天渲染器 - Web服务入口
功能：提供Web控制面板和API接口
"""

import os
import json
import uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS

from chat_renderer import ChatRenderer

app = Flask(__name__)
CORS(app)

# 配置
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'output'
WXDH_PATH = os.path.join(os.path.dirname(__file__), '..', 'wxdh', 'index.html')

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# 全局渲染器实例
renderer = None


def get_renderer():
    """获取或创建渲染器实例"""
    global renderer
    if renderer is None:
        # 尝试查找wxdh路径
        wxdh_path = WXDH_PATH
        if not os.path.exists(wxdh_path):
            # 尝试其他可能的路径
            alt_paths = [
                '../wxdh/index.html',
                '../../wxdh/index.html',
                '../微信聊天视频生成器_项目包/wxdh/index.html',
            ]
            for alt in alt_paths:
                if os.path.exists(alt):
                    wxdh_path = alt
                    break

        renderer = ChatRenderer(wxdh_path)
        renderer.init_browser(headless=True)

    return renderer


@app.route('/')
def index():
    """主页"""
    return render_template('index.html')


@app.route('/api/render', methods=['POST'])
def render_chat():
    """渲染聊天截图API"""
    try:
        # 获取JSON数据
        data = request.json

        if not data:
            return jsonify({"error": "请提供聊天数据"}), 400

        chat_data = data.get('chat_data')
        if not chat_data:
            return jsonify({"error": "缺少chat_data字段"}), 400

        # 获取头像文件
        self_avatar = data.get('self_avatar')
        other_avatar = data.get('other_avatar')

        # 保存头像到临时文件
        self_avatar_path = None
        other_avatar_path = None

        if self_avatar:
            self_avatar_path = os.path.join(UPLOAD_FOLDER, f"self_{uuid.uuid4().hex[:8]}.png")
            _save_base64_image(self_avatar, self_avatar_path)

        if other_avatar:
            other_avatar_path = os.path.join(UPLOAD_FOLDER, f"other_{uuid.uuid4().hex[:8]}.png")
            _save_base64_image(other_avatar, other_avatar_path)

        # 生成输出路径
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(OUTPUT_FOLDER, f"chat_{timestamp}.png")

        # 渲染
        r = get_renderer()
        result_path = r.render(chat_data, self_avatar_path, other_avatar_path, output_path)

        # 清理临时头像文件
        if self_avatar_path and os.path.exists(self_avatar_path):
            os.remove(self_avatar_path)
        if other_avatar_path and os.path.exists(other_avatar_path):
            os.remove(other_avatar_path)

        return jsonify({
            "success": True,
            "image_path": result_path,
            "message": "渲染完成"
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/upload-json', methods=['POST'])
def upload_json():
    """上传聊天JSON文件"""
    try:
        if 'file' not in request.files:
            return jsonify({"error": "没有文件"}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "未选择文件"}), 400

        if not file.filename.endswith('.json'):
            return jsonify({"error": "请上传JSON文件"}), 400

        # 保存文件
        filename = f"chat_{uuid.uuid4().hex[:8]}.json"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)

        # 读取并返回内容
        with open(filepath, 'r', encoding='utf-8') as f:
            chat_data = json.load(f)

        return jsonify({
            "success": True,
            "chat_data": chat_data,
            "message": "上传成功"
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/download/<filename>')
def download_file(filename):
    """下载生成的图片"""
    filepath = os.path.join(OUTPUT_FOLDER, filename)
    if os.path.exists(filepath):
        return send_file(filepath, mimetype='image/png')
    return jsonify({"error": "文件不存在"}), 404


@app.route('/api/preview', methods=['POST'])
def preview_chat():
    """预览聊天内容"""
    try:
        data = request.json
        chat_data = data.get('chat_data', {})

        # 生成预览文本
        lines = []
        lines.append(f"标题: {chat_data.get('title', '聊天窗口')}")
        lines.append(f"自己: {chat_data.get('self_name', '我')}")
        lines.append(f"对方: {chat_data.get('other_name', '对方')}")
        lines.append("-" * 30)

        for msg in chat_data.get('messages', []):
            if msg.get('type') == 'notice':
                lines.append(f"  [{msg['content']}]")
            elif msg.get('type') == 'system':
                lines.append(f"  --- {msg['content']} ---")
            elif msg.get('type') == 'text':
                prefix = "我:" if msg.get('sender') == 'self' else "对方:"
                lines.append(f"{prefix} {msg['content']}")

        return jsonify({
            "success": True,
            "preview": "\n".join(lines)
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


def _save_base64_image(base64_data, filepath):
    """保存base64图片到文件"""
    import base64

    # 移除data URL前缀
    if ',' in base64_data:
        base64_data = base64_data.split(',')[1]

    # 解码并保存
    img_data = base64.b64decode(base64_data)
    with open(filepath, 'wb') as f:
        f.write(img_data)


def main():
    """启动Web服务"""
    import argparse

    parser = argparse.ArgumentParser(description="微信聊天渲染器Web服务")
    parser.add_argument("--port", type=int, default=5000, help="端口号，默认5000")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址，默认0.0.0.0")
    parser.add_argument("--debug", action="store_true", help="调试模式")

    args = parser.parse_args()

    print("=" * 50)
    print("微信聊天渲染器 Web 服务")
    print("=" * 50)
    print(f"访问地址: http://localhost:{args.port}")
    print("=" * 50)

    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
