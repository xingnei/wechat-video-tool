# 微信聊天数据解析器

将OCR识别结果转换为结构化的聊天数据，可导出为JSON格式。

## 功能

- 解析OCR识别结果
- 自动识别时间通知和系统消息
- 根据位置判断消息发送方（左侧=对方，右侧=自己）
- 跨帧去重
- 按时间顺序排列消息
- JSON导入/导出

## 安装

本项目是纯Python实现，无需额外依赖。

## 使用方法

### 基本用法
```bash
python main.py --input ocr_results.json
```

### 完整参数
```bash
python main.py \
    --input ocr_results.json \
    --width 1920 \
    --title "张三" \
    --self-name "我" \
    --other-name "张三" \
    --output chat.json \
    --preview
```

### 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--input` | OCR结果JSON文件 | 必填 |
| `--output` | 输出文件路径 | output/chat_时间戳.json |
| `--width` | 屏幕宽度 | 自动估算 |
| `--title` | 聊天窗口标题 | 自动检测 |
| `--self-name` | 自己的昵称 | 我 |
| `--other-name` | 对方的昵称 | 自动检测 |
| `--preview` | 显示聊天预览 | False |

## 输入格式

OCR结果JSON文件格式（来自项目1 wechat_ocr）:

```json
[
  {
    "image_path": "frame_001.jpg",
    "ocr_results": [
      {
        "text": "在吗？",
        "bbox": [100, 200, 300, 250],
        "confidence": 0.95
      }
    ]
  }
]
```

## 输出格式

```json
{
  "title": "张三",
  "self_name": "我",
  "other_name": "张三",
  "message_count": 10,
  "messages": [
    {
      "type": "notice",
      "content": "14:30"
    },
    {
      "type": "text",
      "sender": "other",
      "content": "在吗？",
      "bbox": [100, 200, 300, 250]
    },
    {
      "type": "text",
      "sender": "self",
      "content": "在的",
      "bbox": [500, 250, 700, 300]
    }
  ]
}
```

## 作为模块使用

```python
from chat_parser import ChatParser

# 创建解析器
parser = ChatParser()

# 解析OCR结果
chat_data = parser.parse(ocr_results, screen_width=1920)

# 格式化预览
print(parser.format_preview(chat_data))

# 导出JSON
parser.export_json(chat_data, "output/chat.json")
```
