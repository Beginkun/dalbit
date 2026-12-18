# 月读 · 달빛

配合 [LunaTranslator](https://github.com/HIllya51/LunaTranslator) 使用的 Windows 韩→日 Galgame 伴读窗。支持 Luna 的 HOOK 和 OCR 原文日志。点韩文查词，拖选短语看语法，收藏时会一起保存原句。词典附带中文释义，并在汉字词旁显示辞书收录的原汉字表记。

## 使用

1. 装好带 Python Launcher 的 [Python 3.12](https://www.python.org/downloads/windows/)，双击 `setup.cmd` 安装依赖并导入词典。
2. 在 Luna 里抓取韩文，打开历史文本的**自动保存**，保持日志里只有原文。
3. 双击 `start.cmd`。月读默认查找相邻的 `LunaTranslator/cache/history`，也可以在「来源」里选原文日志。

再点同一个词可收起查词结果。「伴读」每句提示最多两条，「精读」显示更多。收藏在本机的 `study.sqlite`。词义来自辞书，语法提示依赖规则，可能漏判。

「日译 ▾」可选 Google 或有道，默认关闭。开启后才会把台词发给所选服务。有道复用本机 Luna 的桌面词典适配器，需要能找到 Luna 目录。目录不相邻时，可将环境变量 `LUNA_TRANSLATOR_DIR` 指向包含 `LunaTranslator.exe` 的文件夹。网页翻译线路可能随服务方更新失效。

可选：如果你的 Luna 尚未配置自定义辞书，可把 `selfbuild_cishu.py` 放到 Luna 的 `userconfig`，并在辞书设置里启用「自定义」。请把仓库放在与 Luna 同级的 `Dalbit` 文件夹里，并保持月读运行。

## 更新说明

- 新增汉字词原字显示，例如 학교（學校）、본론（本論）。同音异义时显示候选汉字及对应词义。
- 已安装的用户请更新程序后关闭月读、重新运行 `setup.cmd`，导入包含汉字字段的词库。原有收藏与学习记录可以继续使用。

## 来源

韩语分析使用 [Kiwi / kiwipiepy](https://github.com/bab2min/kiwipiepy)。安装时从 [Lyroxide 的 KRDICT 词库](https://github.com/Lyroxide/yomitan-ko-dic/releases/tag/2.0.0) 导入韩国国立国语院学习辞典的日韩及中韩双语释义。辞典及其衍生数据适用 [CC BY-SA 2.0 KR](https://creativecommons.org/licenses/by-sa/2.0/kr/)。

Korean-to-Japanese visual novel reading companion for LunaTranslator on Windows. Supports HOOK/OCR logs, Korean morphology, Japanese and Chinese dictionary glosses, Hanja spellings, and local bookmarks.

