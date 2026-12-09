# PaiWarp 0.2.0 通用版交付记录（2026-11-11）

## 做了什么

把 `plugins/paiwarp-dsh` 从“只复跑第一章”的专用插件改造成通用版，版本 0.2.0，许可证 MIT（版权人 itwanger / 沉默王二，2026）。

- 核心工具不再认识 PaiCLI、章节、安装目录或 Codex：`paiwarp_open/read/input/wait/capture/record/verify/replace_images/close`。
- 去掉按 `expected` 固定输入的状态机；输入用独立 `seq` 防重复，写入串行化，屏幕 `revision` 只读。
- 真实 PTY 由 `lib/terminal_host.py` 管理；截图和录屏来自同一块 xterm 画面，视口按实际尺寸放大（100×31 到 240×90 都不裁切）。
- 桌面面板分「终端」「素材」两页；接管期间拒绝 Agent 写入；每个手工动作显式带当前终端编号；关闭的终端保留素材。
- 只换图：只认独占一行的 `![alt](地址)`，跳过围栏代码块和 HTML 注释；拒绝正文、普通链接、标题写法；写入必须带预览返回的 `sha256`；拒绝越界符号链接和预览后被改的文件。
- 依赖检查 `lib/doctor.py`；运行环境不依赖 Codex、PaiCLI 或模型 Key。
- 第一章、第二章、第三章和普通 Python 小项目都在 `examples/`，不是工具内置逻辑；普通项目案例见 `examples/python-cli/case.md`。
- 旧的 `run.py`、`chapter.py`、`terminal.py`、`test_chapter.py` 移到 `archive/chapter-one/`，不打包、不引用。

## 素材页修复（桌面反馈）

第三章实测后，面板素材页显示“没有截图或录像”。原因是终端状态里的 `run` 只写了运行编号，而界面把它当作工作区相对目录去列 `.paiwarp/runs` 下的文件。

- 协议统一：宿主把真实工作区相对路径通过 `--run` 传给终端宿主；`index.json`、`run.json`、`<终端>.json` 和界面现在都用同一个相对路径，不再拼死 `.paiwarp/runs`。
- 旧状态兼容：界面优先用索引里的相对路径；早期只有裸编号的状态会补一次目录前缀，仍然只读实际文件。已用现有第三章 t2 的运行目录只读核对，能列出 8 张 PNG 和 1 个 MP4，没有重跑或改动素材。
- 素材页每 2 秒刷新，新增截图/录像会出现；切换终端会清掉旧预览；目录读取失败显示真实错误；WebM 也会列出并按 `video/webm` 播放。
- 界面文案改为“交回后 Agent 可以继续操作”，不再暴露内部变量名。
- 默认测试不依赖章节素材：可选复核用 `node tests/chapter-artifacts.mjs <运行目录>` 显式触发，不参与 `npm test`。

## 索引持久化修复（桌面重启反馈）

重启后素材页又显示“还没有终端”。直接原因是 `index.json` 在一次并发写入里被截断：合法 JSON 后面还残留旧条目，解析失败。两个终端结束或应用退出时，owner 清理会一边删除内存记录一边异步重写索引，既丢关闭记录，又可能同时截断文件。

- `index.json` 和 `run.json` 都改为同一路径串行写入：先写临时文件，再原子改名；不再有并发写同一文件。
- 会话结束、agent ctx 清理、插件卸载只关闭进程，不再删除终端记录；关闭过程先写完最终索引，再完成资源清理。
- 重启后先读旧索引，把旧记录作为“只能查看”的持久项保留；新终端从已用的最大编号继续（t1、t2 之后是 t3，不复用）。
- 索引损坏时，从每个运行目录的 `run.json` 和对应 `<终端>.json` 重建，校验终端编号与 run 编号一致，并在文件里标 `recovered: true`。
- 面板读取索引失败时显示“索引读取失败”，不再当成“没有终端”；新工作区根本没有索引时仍按正常空状态显示（识别 `no entry at`），不会被误报成损坏。
- 现有第三章索引已只修复索引本身；8 张 PNG、1 个 MP4、事件日志和检查结论都没有改动，也没有重跑。

## 已验证

全部在本机 macOS 上实际运行，日志见 `verify-log.txt`：

- `node --test tests/*.test.mjs`：18 项通过（真实 PTY/生命周期集成 4 项 + 图片边界 13 项 + 原子写 1 项）。
- `python3 tests/pty_smoke.py`：真实输入、粘贴、文件字节、PNG、MP4 解码、连续两次 0 退出码、SIGTERM 清理，以及 200×60 大终端最后一行可见、截图尺寸与视口一致。
- `python3 tests/demo_clean_env.py --plugin .`：与插件目录无关的新工作区、空 `HOME`、最小 `PATH` 跑 `examples/python-cli`，没有创建或读取 `.codex`。
- `node tests/pack-install.mjs`：早先 25 文件版本的解包后 doctor、真实 PTY、干净环境示例全部通过；后续持久化修复增加 index-store.js，并重新通过真实宿主集成检查；包内没有 `tests/`、`archive/`、`node_modules/`、`.env`、运行素材或个人路径。
- 本目录 `artifacts/pty-smoke.png`、`artifacts/pty-smoke.mp4` 是这次真实 PTY 测试的截图和录像。

## 桌面最终验收（操作与独立复核补充）

- 已在桌面从独立目录安装并启用 0.2.0。第三章和 Python 标准模式会话都调用实际通用工具。
- 第三章流程跑完：8 张交互截图、263.24 秒录像；记忆冲突保护失败，原始结果保留。详见该实验 REPORT.md 与 chapter3-independent-check.json。
- 独立 Python 项目通过：5 张截图、191.28 秒录像、精确 JSON 和两次退出码、错误输入不改文件、两处图片地址替换且其余字节一致。见 python-independent-check.json。
- 接管期间 Agent 写入确实被拒，手工 list 生效，交回后继续。
- 退出并重新启动桌面后，两个项目旧记录及素材保留；图片预览正常，两段视频均在实际桌面播放器开始播放。结束时已暂停并切回静态截图。
- 新会话显示“还没有终端”，不再误报损坏索引。
- 本次 PTY、录像浏览器、FFmpeg、中继均已停止；未关闭其他任务浏览器。

## 仍需明确的限制

- Linux 未独立验收；Windows 没有实现。
- 界面是周期刷新实况图，不具备完整终端文本选择、滚动和命令块体验；并非每一个面板按键都逐个手测。
- Python 本轮 close 即时响应的 runtimeExitCode 为 0，运行清单保存值为 null；清单不能据此声称运行器退出 0。Python 两次命令退出码另有实际 Bash 状态佐证。
- 第三章内层 Agent 的记忆冲突行为未修复，自动压缩未覆盖。

## 刷新/重装

当前桌面已将 `paiwarp-dsh` 切换为独立目录本地链接，安装目录在 `/Users/itwanger/Documents/GitHub/paiwarp-dsh-release/package`，包在 `cases/paiwarp-general/dist/paiwarp-dsh-0.2.0.tgz`。三处源码与产物已核对一致。

1. 完全退出并重新打开 DeepSeek Harness 桌面端（或先在插件页停用再启用 PaiWarp），让 Host 重新加载 `host.js`。
2. 打开会话后刷新页面（Cmd+R），右侧栏 `PaiWarp` 面板就是新版本。
3. 确认插件版本显示 0.2.0；如果仍显示旧工具 `paiwarp_run_chapter_one`，说明 Host 没有重载，需要重启应用。

旧的 `paiwarp-dsh-creator` 没有改动，仍可单独使用。

## 最终包核对

`package-manifest.json` 逐个核对了 26 个文件：源码、独立安装目录、tgz 内字节一致。压缩包 169706 字节，解包文件共 641954 字节。此前记录中的 641954 是解包总量，不是压缩包大小。包内不含私人路径、运行材料、tests、archive 或密钥配置。

新教程为 `docs/articles/paiwarp-general-desktop.md`；写作材料入口为本目录 `HANDOFF.md`。无提交、推送、发布。
