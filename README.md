# HexLab · 海克斯实验室 0.2.6

<img src="assets/logo.png" width="96" alt="HexLab">

面向 Windows 10/11 x64 的非官方海克斯大乱斗分析工具，使用 Python、PySide6、PaddleOCR、OpenCV 与 SQLite。

- 选人：识别候选及已选英雄，纵向悬浮展示胜率。
- 加载：识别并锁定本局英雄，可手动纠正。
- 强化：识别卡片，按英雄展示原始胜率和样本量；支持离线截图与本地名称库。
- 出装可切换三种流派，查看装备路线、海克斯搭配及英雄胜率统计。
- 桌面：无边框控制中心、图片配色、快捷键、托盘和统计快照更新。

## 安装与卸载

安装版自带 Python 和 OCR 模型。关闭窗口可能只是隐藏到托盘，重复启动会唤醒窗口。升级或卸载前请从托盘退出，旧版尤其需要手动退出。新版检测到运行实例时会请求确认；若仍被占用，请等识别或更新完成再重试。交互卸载可勾选「同时删除个人数据及软件设置」，清除当前用户各版本共用的名称库、统计、主题、设置和启动日志，不删除背景原图。默认及静默卸载保留 `%LOCALAPPDATA%\HexLab` 下的个人数据。安装包由下方命令生成，不存入源码仓库。

## 数据与隐私

统计快照来自 [czgreat/aramhex-data](https://github.com/czgreat/aramhex-data) 常规模式 16.24，按 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) 仅供非商业使用。头像特征来自 Riot Data Dragon。详见 [第三方说明](packaging/NOTICE.txt)。终局持有胜率不区分选择轮次，也不代表因果提升；仅比较有数据的选项，少于 3000 场提示小样本。

自动画面检测在本机执行，可在控制中心关闭。启动检查统计数据更新会联网，可在数据与系统中关闭。请遵守所在服务器使用规则。

## 新机器安装（PowerShell，Python 3.12 x64）
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe prepare_ocr.py
.\.venv\Scripts\python.exe init_db.py
.\Run.cmd
```
requirements.txt 为直接依赖，锁文件为本机测试版本。首次模型准备需联网下载 Paddle 官方 v5 mobile det/rec 到用户 .paddlex 目录，缓存齐全后本地运行。启动失败可在终端运行 main.py 查看错误。

## 导入协议
参考 data/demo.csv 列名。UTF-8 CSV 或相同字段的 JSON 对象数组，每行一个英雄、阶段、候选。ID 建议用字符串，title/aliases/roles 可省略。stage、game_count 是正整数；baseline 是同英雄同阶段相同口径胜率，win_rate 和 pick_rate 分别为强化胜率和选择率，三者均为 0–1。rarity 限白银、黄金、棱彩。updated_at 用 ISO 8601。单文件 source、patch_version、region、sample_scope、updated_at 必须一致，重复快照、重复键、矛盾基准或非法值整批拒绝，旧快照仍可选。用户负责数据授权、统计定义及真实性。大文件导入为同步操作。



## 验证与打包
```powershell
$env:RUN_OCR='1'
.\.venv\Scripts\python.exe -m pytest -q
.\packaging\build.cmd
```
不设 RUN_OCR 则跳过模型测试。NATIVE_TEST=1 会短暂注册 F8 并写入应用窗口预览。运行 packaging/build.cmd 使用 Inno Setup 6（可通过 ISCC 环境变量指定编译器路径），内置 CPython、依赖及本地准备好的 PP-OCRv5 mobile 双模型，生成 dist 下的安装程序。开发任务和限制见 docs/progress.md。

选人榜单：导入完整的 16:9 选人图，匹配顶部 10 个槽位及左侧 5 位已选英雄，冷却期间未匹配的头像暂不上榜。assets/bench.npz 为 Riot Data Dragon 16.24.1 的 173 个英雄头像归一化特征，按英雄数字 ID 对应快照 stage=0 总体胜率。开启自动检测时请确保客户端画面铺满主屏。

统计来源：AramHex 数据（github.com/czgreat/aramhex-data），CC BY-NC 4.0，非商用。下载仓库 main 分支 ZIP、完整解压后，点击「更新 / 导入数据」并选根目录 latest.json。程序校验三份统计文件后导入 SQLite，保留历史版本。未接入其他战绩网站。
