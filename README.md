# My Collection

面向 Codex 和 Claude Code 的收藏室短视频制作技能。按 Instagram 和 TikTok 的可核实样本安排出场顺序，规划角色、藏品和房间，制作 9:16 首帧与可离线打开的 HTML 画廊。

## 安装

将本仓库克隆到对应的技能目录。以 Codex 为例，若已有同名技能，请先检查现有目录和链接。

```sh
git clone https://github.com/FIONN191/my-collection.git ~/.codex/skills/my-collection
```

Claude Code 对应目录为 `~/.claude/skills/my-collection`。使用时可直接说明主题和制作范围。

> 使用 $my-collection 策划一期复古赛车收藏室，先写提示词，再生成八张竖屏首帧和离线画廊。做到首帧为止。

## 画廊与转场验证

需要 Python 3、Pillow、Node.js、Playwright 和 Chromium。可使用已有运行时，或在仓库根目录安装依赖。

```sh
python3 -m pip install Pillow
npm install --no-save playwright
npx playwright install chromium
python3 scripts/test_transitions.py -v
```

按[画廊配置说明](references/publishing.md)准备项目文件。在仓库根目录运行以下命令，将路径替换为实际项目路径。

```sh
python3 scripts/build_gallery.py /path/to/project/gallery.json
python3 scripts/check_transitions.py /path/to/project/gallery.json
```

生成器先检查相邻展位、通用提示词和内嵌图片顺序，再在桌面与手机宽度测试复制按钮。检查失败会保留原画廊。角色动作能否自然完成仍需逐段看图确认。

[技能入口](SKILL.md) · [首帧设计](references/images.md) · [人气排序](references/popularity.md) · [视频接续](references/video-chain.md)

外部生成服务需要单独配置。仓库包含 Fotor 品牌预设，使用时请确认授权范围。
