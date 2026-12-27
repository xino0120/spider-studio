# 蛛迹 · Spider Studio

在公开网页里找关键词，看蜘蛛逐行定位文字，随时停止并导出已读片段。Python 负责采集，JavaScript 和 SVG 负责浏览器里的动画。

![赤脉、潮汐与星轨三种蜘蛛主题](docs/themes.png)

## 本机运行

需要 Python 3.13。以下命令适用于 Windows PowerShell。

```powershell
git clone https://github.com/xino0120/spider-studio.git
cd spider-studio
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe server.py
```

浏览器打开 http://127.0.0.1:8765/ 。在启动终端按 Ctrl+C 停止服务。

## 第一次体验

1. 点击「运行离线示例」。页面会列出两条包含 Python 的虚构书架记录。
2. 点击「下载 JSON」，查看标题、关键词及匹配片段。
3. 点击「填入练习网站」，使用 Books to Scrape 和关键词 Light。勾选原网页预览，选择主题和速度后开始采集。
4. 在预览右上角换速或停止。停止时只保留已经过的片段，扫到页末自动结束。

## 实现与边界

- `server.py` 提供本机服务，检查目标地址和站点访问规则，使用 Beautiful Soup 提取静态文本。
- `viewer.py` 用 Playwright 打开独立 Chromium 窗口，按网页文字位置安排扫描路径。预览最多定位 100 处，按片段去重。
- `spider.js` 在首页和预览共用三套造型。赤脉采用折线，潮汐采用曲线，星轨采用渐变与圆环。支撑脚记录网页坐标，摆动脚沿弧线前移。
- 启用系统减少动态效果后，预览隐藏移动蜘蛛并暂停自动滚动。关键词定位和停止仍可使用。
- 只在本机运行，选择可信公开网页。站点限制访问时请改为人工查阅。预览会执行目标网页的脚本，页面布局变化可能影响定位。

## 离线验证

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

项目由 xino0120 提出产品需求并迭代视觉设计，Codex 协助编写代码、调试和验证。
