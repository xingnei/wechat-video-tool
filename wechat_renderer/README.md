# 微信聊天渲染器 Web 面板

提供Web控制面板，用于预览和生成微信聊天截图。

## 功能

- Web控制面板（暗色工业风）
- JSON数据上传/粘贴
- 实时预览聊天内容
- 自定义昵称和头像
- Selenium自动渲染截图
- 图片下载

## 安装

```bash
pip install -r requirements.txt
```

还需要安装 Chrome 浏览器。

## 使用方法

### 启动Web服务
```bash
python server.py --port 5000
```

然后访问 http://localhost:5000

### 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--port` | 端口号 | 5000 |
| `--host` | 监听地址 | 0.0.0.0 |
| `--debug` | 调试模式 | False |

## API接口

### POST /api/render
渲染聊天截图

**请求体:**
```json
{
    "chat_data": {
        "title": "张三",
        "self_name": "我",
        "other_name": "张三",
        "messages": [...]
    },
    "self_avatar": "data:image/png;base64,...",
    "other_avatar": "data:image/png;base64,..."
}
```

**响应:**
```json
{
    "success": true,
    "image_path": "output/chat_20240612_143022.png"
}
```

### POST /api/upload-json
上传聊天JSON文件

### GET /api/download/<filename>
下载生成的图片

### POST /api/preview
预览聊天内容

## 依赖项目

- `wxdh/` - 微信对话生成器（纯前端）
- 项目1 `wechat_ocr/` - 视频OCR识别
- 项目2 `wechat_parser/` - 聊天数据解析

## 项目结构

```
wechat_renderer/
├── server.py           # Web服务入口
├── chat_renderer.py    # 渲染模块
├── requirements.txt    # 依赖清单
├── templates/
│   └── index.html      # Web控制面板
├── static/
│   ├── css/
│   └── js/
├── uploads/            # 临时上传文件
└── output/             # 生成的截图
```
