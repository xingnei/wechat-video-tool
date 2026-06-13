# 微信聊天视频 → 对话图片生成器 项目包

## 包含内容

### 1. docs/实现方案.md
完整的程序设计方案，包含架构、模块设计、API接口等。

### 2. wxdh/ （核心依赖）
微信对话生成器 - 纯前端Vue.js项目
- index.html — 主页面
- static/app/ — CSS/JS/图片资源
- 这是生成微信聊天截图的核心引擎
- 项目来源: https://github.com/zixiwangluo/wxdh

### 3. wxchat_source/ （参考）
wxchat Electron版本的解包源码（仅供参考）
- main.js — Electron主进程
- src/ — Vue.js前端代码（已混淆）
- 项目来源: https://gitee.com/lifeixue/weixin-chat

## 新电脑上手步骤

### 1. 安装Python 3.9+
下载地址: https://www.python.org/downloads/

### 2. 安装依赖
`
pip install opencv-python paddleocr paddlepaddle selenium Pillow flask flask-cors scikit-image numpy webdriver-manager
`

### 3. 安装Chrome浏览器
下载地址: https://www.google.cn/chrome/
ChromeDriver会由webdriver-manager自动下载。

### 4. 按 docs/实现方案.md 开始编写代码
方案中已包含完整的模块设计、数据结构和API接口说明。

## 注意
- wxdh 是纯前端项目，不需要Node.js运行环境
- 直接用浏览器打开 wxdh/index.html 即可预览
- 程序通过Selenium无头浏览器加载wxdh并注入数据
