# PaiWarp 通用版教程交接

本次代码由 DeepSeek Harness 桌面创造模式完成。Codex 操作桌面、审查实现和独立核对素材；插件运行不依赖 Codex。用户选择 MIT。未提交、推送或发布。

## 优先读这些

1. 成稿：`../../docs/articles/paiwarp-general-desktop.md`。包含从空目录创建的完整提示词、原理、安装、第三章和独立 Python 实测、真实失败及限制。
2. 源码：`../../plugins/paiwarp-dsh/README.md`、`docs/interface.md`、`CONTRIBUTING.md`、`LICENSE`。
3. 开发记录：`REPORT.md`、`verify-log.txt`、`package-manifest.json`。
4. 实际提示词：本目录 `01-*.txt` 到 `18-*.txt`；不是凭空重构的对话。完整设计输入另见 `../../docs/paiwarp-dsh-general-design.md`、`../../docs/paiwarp-dsh-general-creator-prompt.md`。
5. 桌面会话标识：`provenance.json`；图片 CDN 地址、原图 SHA-256 与回读核对：`cdn-images.json`。

## 第三章：插件成功，业务有失败

目录：`chapter-three-memory-20261111-1215/`。

- 真实构建当前 PaiCLI，独立 Java user.home，实际调用 DeepSeek。
- 8 个交互阶段截图，录像 `video/10-section10-full-run.mp4`（263.24 秒）；构建另外有 00 截图。
- 46 次真实请求/响应；31 主对话、13 命令审查、2 自动事实提取。
- `/clear` 后旧对话已清空，长期记忆通过 user 消息中的上下文注入。
- **自动冲突保护失败**：首次保存 JDK 21 被拒后，内层 PaiCLI 自行使用 replace_id 覆盖 JDK 17。没有恢复旧事实，没有重跑挑成功结果，没有修改 Java 修复。
- 不得声称第三章全部通过；各压缩分支也未覆盖。
- 演示副本只换 7 个图片地址，不可作为正式成功教程。正式第三章正文、图片均未被本轮改动。
- 独立核对见 `chapter3-independent-check.json`。

## 独立 Python 项目

工作区：`/Users/itwanger/Documents/GitHub/paiwarp-python-demo`。

- `ACCEPTANCE.md` 是任务说明，`REPORT.md` 是 Harness 保存并经独立核对勘误的报告。
- `.paiwarp/runs/2026-11-11T04-29-08-048Z-cd46c579/` 下有 5 张截图、191.28 秒 MP4、事件、检查和清单。
- 中文、多行粘贴、错误编号、持久化、精确 JSON、两次 Python 退出 0 均通过。
- 多行文本末尾没有换行，Agent 观察后补发 Enter，不要写成内置固定流程。
- 操作人主动接管一次，只输入 `list`；Agent 被暂停后明确询问继续，交回后恢复。
- `sample-tutorial.md` 只有两个图片地址改变；原始写入与反向还原逐字节核对一致。
- `run.json.runtimeExitCode` 为 null，不能写成 0；Python 命令退出码和关闭 bash 的 SIGHUP 分开。工具关闭即时响应与清单字段存在时间差，本版不据这个 null 字段推断运行器成功。
- 两次 quit 对应 lastExitRevision 23、33；65 是后续 JSON 检查命令。完整依据：`python-tool-evidence.json`、`python-independent-check.json`。
- 桌面重启后，旧终端、图片、视频、检查仍可查看。视频实际播放到 9 秒后暂停。

## 推荐配图

- `screenshots/09-creator-persistence-fix.jpg`：创造模式修复和打包。
- `screenshots/04-independent-install.jpg`：独立目录安装、版本启用。
- `screenshots/05-chapter3-live.jpg`：真实 PaiCLI 运行。
- `chapter-three-memory-20261111-1215/screenshots/07-conflict-replaced-failure.png`：保留失败现场。
- `screenshots/10-assets-after-restart.jpg`：第三章素材重启后回看。
- `screenshots/11-python-takeover.jpg`：人接管后 Agent 停止。
- `screenshots/12-python-live.jpg`：独立 Python 真实输入和验证。
- `screenshots/13-python-assets.jpg`：独立项目素材页。
- `screenshots/14-python-video-playback.jpg`：真实播放器播放进度。

都是实际截图，不需要生成替代图。发布文章可使用 `cdn-images.json` 中已核对链接；视频保留本地，不把本地路径当成公开下载地址。

## 写作边界

- 文章讲清 PTY 是真实进程终端，是否沙箱是另一回事；本插件按宿主模式确认后直接启动本机进程，没有操作系统提权。
- 桌面实况采用周期刷新图片，不能宣传成完整 Warp 的选择复制/命令块体验。
- 只测 macOS。Linux 未独立验收，Windows 未实现。
- 空 HOME 检查仍复用本机 Python Playwright/Chromium，不是全新机器零依赖。
- 通用意味着章号、路径、输入流程不写死，不代表任意 Case 都自动通过。
- 第一、二、三章既有正文不可改。本轮新教程独立成篇；不要覆盖 Gemini 正在整理的 `paiwarp-creator-desktop.md`。
- 本地安装包存在，尚无公开 npm 安装入口；源码包 MIT 保留第三方许可。
