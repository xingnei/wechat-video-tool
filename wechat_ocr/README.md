# 微信聊天视频OCR识别器

从微信聊天录屏视频中提取关键帧并进行OCR文字识别。

## 功能

- 视频帧提取（可设置间隔）
- SSIM相似度去重（去除重复帧）
- 自动/手动裁剪聊天区域
- PaddleOCR文字识别
- 批量处理支持

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

### 基本用法
```bash
python main.py --video input/chat.mp4
```

### 完整参数
```bash
python main.py \
    --video input/chat.mp4 \
    --interval 3 \
    --output output/ \
    --crop 400,100,800,600 \
    --gpu \
    --min-confidence 0.7 \
    --save-json
```

### 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--video` | 视频文件路径 | 必填 |
| `--interval` | 抽帧间隔（秒） | 2.0 |
| `--output` | 输出目录 | output/ |
| `--crop` | 裁剪坐标 x,y,w,h | 自动检测 |
| `--no-crop` | 不裁剪 | False |
| `--gpu` | 使用GPU加速 | False |
| `--min-confidence` | OCR最小置信度 | 0.6 |
| `--save-json` | 保存JSON结果 | False |

## 输出

- `output/frame_*.jpg` - 提取的帧图片
- `output/frame_*_cropped.jpg` - 裁剪后的帧图片
- `output/ocr_results_*.json` - OCR识别结果（需加 `--save-json`）

## 作为模块使用

```python
from video_processor import VideoProcessor
from ocr_engine import OCREngine

# 提取帧
processor = VideoProcessor("output")
frames = processor.extract_frames("video.mp4", interval=2.0)

# OCR识别
engine = OCREngine()
results = engine.batch_recognize(frames)
```
