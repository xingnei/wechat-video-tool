"""
聊天渲染模块
功能：使用Selenium注入数据到wxdh并生成聊天截图
"""

import os
import json
import time
import base64
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from PIL import Image


class ChatRenderer:
    def __init__(self, wxdh_path):
        """
        初始化聊天渲染器

        Args:
            wxdh_path: wxdh/index.html 的绝对路径
        """
        self.wxdh_path = os.path.abspath(wxdh_path)
        if not os.path.exists(self.wxdh_path):
            raise FileNotFoundError(f"wxdh文件不存在: {self.wxdh_path}")

        self.driver = None

    def init_browser(self, headless=True):
        """
        初始化 Selenium 浏览器

        Args:
            headless: 是否无头模式
        """
        chrome_options = Options()
        if headless:
            chrome_options.add_argument('--headless')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')

        # 自动下载并管理ChromeDriver
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=chrome_options)

        print("浏览器初始化完成")

    def render(self, chat_data, self_avatar_path=None, other_avatar_path=None, output_path=None):
        """
        渲染聊天截图

        Args:
            chat_data: 结构化聊天数据（来自chat_parser）
            self_avatar_path: 自己的头像图片路径
            other_avatar_path: 对方的头像图片路径
            output_path: 输出图片路径

        Returns:
            生成的截图文件路径
        """
        if self.driver is None:
            self.init_browser()

        # 加载wxdh页面
        wxdh_url = f'file:///{self.wxdh_path}'
        print(f"加载页面: {wxdh_url}")
        self.driver.get(wxdh_url)

        # 等待Vue初始化
        try:
            WebDriverWait(self.driver, 15).until(
                lambda d: d.execute_script("return typeof vm !== 'undefined'")
            )
        except Exception as e:
            print(f"等待Vue初始化超时: {e}")
            # 尝试备用方法
            time.sleep(3)

        # 构建注入数据
        inject_js = self._build_inject_js(chat_data, self_avatar_path, other_avatar_path)

        # 注入数据
        self.driver.execute_script(inject_js)

        # 等待渲染完成
        time.sleep(2)

        # 截图
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"output/chat_{timestamp}.png"

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        # 尝试截取#phone元素
        try:
            phone_element = self.driver.find_element(By.ID, "phone")
            phone_element.screenshot(output_path)
        except Exception:
            # 备用：截取整个页面
            self.driver.save_screenshot(output_path)

        print(f"截图已保存: {output_path}")
        return output_path

    def _image_to_base64(self, image_path):
        """图片文件转 base64 data URL"""
        if image_path is None:
            return None

        with open(image_path, 'rb') as f:
            data = base64.b64encode(f.read()).decode()

        ext = image_path.rsplit('.', 1)[-1].lower()
        mime = 'jpeg' if ext in ('jpg', 'jpeg') else 'png'
        return f"data:image/{mime};base64,{data}"

    def _build_inject_js(self, chat_data, self_avatar_path, other_avatar_path):
        """构建注入Vue数据的JavaScript代码"""

        # 转换消息格式
        dialogs = []
        for i, msg in enumerate(chat_data.get("messages", [])):
            dialog = {
                "id": f"dialog-{i+1}",
                "is_me": msg.get("sender") == "self"
            }

            if msg.get("type") == "text":
                dialog["type"] = "text"
                dialog["content"] = msg["content"]
                dialog["user_id"] = "user-1" if dialog["is_me"] else "user-2"
            elif msg.get("type") in ("notice", "system"):
                dialog["type"] = "notice"
                dialog["content"] = msg["content"]

            dialogs.append(dialog)

        # 处理头像
        self_avatar_b64 = self._image_to_base64(self_avatar_path)
        other_avatar_b64 = self._image_to_base64(other_avatar_path)

        # 构建JS代码
        js_code = f"""
        // 获取Vue实例
        var vm = document.querySelector('#vueApp').__vue__;

        // 设置用户信息
        vm.users[0].name = {json.dumps(chat_data.get('self_name', '我'))};
        vm.users[1].name = {json.dumps(chat_data.get('other_name', '对方'))};

        // 设置头像
        if ('{self_avatar_b64}') {{
            vm.users[0].image = '{self_avatar_b64}';
        }}
        if ('{other_avatar_b64}') {{
            vm.users[1].image = '{other_avatar_b64}';
        }}

        // 设置标题
        vm.setting.title = {json.dumps(chat_data.get('title', '聊天窗口'))};

        // 设置消息列表
        vm.dialogs = {json.dumps(dialogs)};
        """

        return js_code

    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()
            self.driver = None
            print("浏览器已关闭")

    def __del__(self):
        """析构时关闭浏览器"""
        self.close()


if __name__ == "__main__":
    # 测试代码
    print("聊天渲染模块已加载")
    print("使用方法:")
    print('  renderer = ChatRenderer("wxdh/index.html")')
    print('  renderer.init_browser()')
    print('  renderer.render(chat_data, output_path="output.png")')
