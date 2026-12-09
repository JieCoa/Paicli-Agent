# 给 Gemini CLI 的教程写作素材：开发 PaiWarp，让 Harness 在本机终端里测试 PaiCLI

## 写作任务

请为 PaiCLI 系列写一篇独立的中文开发教程。读者会用 Maven 启动 Java 项目，第一次写 DeepSeek Harness 桌面插件。建议从视频里的一个具体动作讲起：用户只说「帮我重新跑一下第一章里的 Case」，随后桌面 Agent 自己在终端里键入了什么？沿着这一行输入往下追，最后回到教程里被替换的三张图。

建议在 PaiCLI 仓库根目录工作，新稿放到 `docs/articles/build-paiwarp-dsh.md`。文章格式和语气可参考[第一期原文](../../docs/articles/build-agent-from-scratch.md)与[教程目录约定](../../docs/articles/README.md)。这次写作使用已有材料，新稿单独成篇。第一期正文、命令、标题、图注和排版均是作者原稿；之前的自动复跑对那篇文章的写入范围仅限第 07 节三张已有截图的地址。

## 可以直接引用的现场

统一取 **2026-11-10 13:33 开始的最终验收**。当时已装好 `paiwarp-dsh` 0.1.0，桌面 App 为 macOS 版 DeepSeek Harness 0.2.2-rc.1，会话选中 paicli 工作区、完全权限。最终版本把每一行输入都暴露为桌面 Agent 的一次独立工具调用。目录里的早期录制对应开发中的版本。

| 谁做了什么 | 本次可核对的结果 |
| --- | --- |
| 用户发消息 | 原话是「帮我重新跑一下第一章里的 Case。」 |
| 外层 Harness Agent | 一次调用 `paiwarp_run_chapter_one` 打开终端，随后五次调用 `paiwarp_terminal_input` 键入下列五行。桌面事件序号依次为 27、33、39、45、51。 |
| 内层 PaiCLI 处理第一条中文任务 | `read_file → edit_file → read_file`，分别是读文件、改文件、再读一次。磁盘上的打印语句由 `Hello World` 变为 `Hello PaiCLI`。 |
| 内层 PaiCLI 处理第二条中文任务 | 调用 `execute_command`，实际执行 `cd demo && javac -d out src/main/java/com/example/Hello.java && java -cp out com.example.Hello`。程序输出单独一行 `Hello PaiCLI`。 |
| 插件收尾 | Maven 构建退出码为 0，PaiCLI 退出码为 0。录屏为 44.32 秒；这是视频时长。本机运行记录的起止时间是 13:33:14 至 13:34:02，包含录制前后的工作。 |

外层五次键入的原文如下。前两行发给 Bash（本机命令解释器），后三行发给已经运行的 PaiCLI。

```text
mvn clean package
java -Duser.home="$PAIWARP_SESSION_HOME" -jar target/paicli-1.0-SNAPSHOT.jar
读取 demo/src/main/java/com/example/Hello.java，把输出改成 Hello PaiCLI
进入 demo 目录，编译并运行 Hello.java
/exit
```

可分别引用[桌面实际键入记录](runs/2026-11-10T05-33-14-600Z-f196f7a3/harness-inputs.json)、[内层工具调用与验证结果](runs/2026-11-10T05-33-14-600Z-f196f7a3/result.json)和[每次重跑的 Hello.java 起始文件](Hello.java)。其中 `harness-inputs.json` 是此次从桌面会话轨迹摘出的证据；运行器每次写出的报告名为 `result.json`。报告中的 Git 版本标识属于运行时的 PaiCLI 仓库 HEAD；插件和素材应读取这份本地工作区。

## 建议的开发讲解顺序

| 读者要解决的问题 | 这一节可讲的实现 | 适合摘录的源码 |
| --- | --- | --- |
| ① 桌面 App 怎么认识一个本地插件？ | 在包清单中声明宿主入口、客户端入口和配置文件。配置文件把包插入 Harness；包内提供中英文展示名与说明。开发版在仓库的插件目录完成依赖安装，再从桌面插件页选择该本地目录并启用。 | [package.json](../../plugins/paiwarp-dsh/package.json)、[cordis.patch.yml](../../plugins/paiwarp-dsh/cordis.patch.yml)、[安装说明](../../plugins/paiwarp-dsh/README.md) |
| ② 一句话怎么变成可观察的工具调用？ | 宿主给模型注册「打开本章」「键入一行」两个工具，系统提示告诉模型何时调用。Python 运行器输出当前屏幕、步骤号及期待的输入；外层 Agent 带运行编号、步骤号、文本回调。宿主核对三者再把输入交给子进程。第一例可并排展示第 27 号事件和接收它的十几行代码。 | [host.js](../../plugins/paiwarp-dsh/host.js)，搜 `systemPrompt.section`、`waiting_input`、`step.expected!==args.text`；[terminal.py](../../plugins/paiwarp-dsh/terminal.py)，看 `Terminal.enter` |
| ③ 什么让键入真正抵达 Java？ | Python 调用 `pty.fork()` 创建伪终端，即操作系统提供给交互式程序的终端设备；子进程执行交互式 Bash。插件向终端写字节和回车，先启动 Maven，再启动 Java。启动 jar 后，同一个终端接收 PaiCLI 的提问。 | [terminal.py](../../plugins/paiwarp-dsh/terminal.py)，看 `__enter__`、`write`、`enter`；[运行环境准备](../../plugins/paiwarp-dsh/run.py)，看 `TemporaryDirectory` |
| ④ PaiCLI 内部是谁决定调用工具？ | PaiCLI 的命令行入口读取终端输入，默认 Agent 把请求交给模型，再通过本轮工具策略执行模型返回的调用。写入会话记录的调用编号把一次调用与它的工具结果对应起来。PaiWarp 从这些记录验证被测程序的行为。 | [Main.java](../../src/main/java/com/paicli/cli/Main.java)，搜 `static void main`、`ConversationLedger.openDefault`；[Agent.java](../../src/main/java/com/paicli/agent/Agent.java)，搜 `llmClient.chat(`、`turnToolPolicy.execute(`；[记录格式](../../src/main/java/com/paicli/history/ConversationLedger.java) |
| ⑤ 屏幕怎样抵达桌面？怎样成为素材？ | xterm.js 是负责把终端字节和控制序列画成字符屏幕的组件。Playwright 启动 Chromium 打开插件自带页面，渲染同一终端的输出并截图、录制。桌面右侧页签定时读取最新 JPEG 帧和状态；点击素材标签可看 PNG 或播放 MP4。FFmpeg 将原始 WebM 录像转为 H.264 视频。 | [终端页面](../../plugins/paiwarp-dsh/terminal.html)、[terminal.py](../../plugins/paiwarp-dsh/terminal.py) 的 `pump` 与 `capture`、[client.js](../../plugins/paiwarp-dsh/client.js) 的 `ToolCard`、`Pane`、`Media`、[run.py](../../plugins/paiwarp-dsh/run.py) |
| ⑥ 怎样证明任务成功，并守住文章边界？ | 修改阶段核对真实工具和文件内容。编译阶段核对命令结果含退出码 0、独立一行程序输出、生成的类文件和 Java 命令。上传后下载图片并校验内容摘要；修改 Markdown 时只替换已定位的三个地址区间。写入前发现文章有其他改动就放弃该次写入。 | [chapter.py](../../plugins/paiwarp-dsh/chapter.py)，看 `execute`、`tool_results`、`slots`、`apply_urls`；[保留原文的回归测试](../../plugins/paiwarp-dsh/test_chapter.py) |

### 两条线画在一起

下面是可直接用于新稿的时序图。它解释一个容易混淆的细节：外层 Harness 输入的是中文任务；编译示例的 `javac` 命令出自内层 PaiCLI 的工具调用。

```mermaid
sequenceDiagram
    actor U as 教程作者
    participant H as 桌面 Harness Agent
    participant W as PaiWarp 宿主与运行器
    participant P as 本机终端中的 Bash / PaiCLI
    U->>H: 帮我重新跑一下第一章里的 Case
    H->>W: 打开第一章终端
    loop 五次键入，每次等待对应步骤
        W-->>H: 当前屏幕、运行编号、步骤和期待输入
        H->>W: 提交本步文本
        W->>P: 写入终端并按回车
        P-->>W: 真实终端输出
    end
    Note over P: 两条中文提问触发 PaiCLI 自己的模型和工具调用
    Note over W: 全程录屏，在启动、修改、编译三个节点截图
    W->>W: 核对文件与执行记录，保存媒体，只替换三处图片地址
    W-->>H: 返回实测报告及素材目录
    H-->>U: 汇报本次结果
```

## 三张图和一段可剪的实录

已发布图片可直接沿用 CDN（保存公开文章配图的服务）链接。本地文件适合取原图和剪辑。下表秒数是从同一条录像中匹配截图得到的取帧位置，供剪辑定位。

| 建议放在新稿哪里 | 图里可以指出什么 | 本次素材 |
| --- | --- | --- |
| 解释终端如何启动 PaiCLI | 约 00:18，启动画面能看到 PaiCLI 版本和 DeepSeek 模型 | [启动原图](runs/2026-11-10T05-33-14-600Z-f196f7a3/startup.png) · [文章用图](https://cdn.paicoding.com/stutymore/paiwarp-ch01-startup-20261110133400-49b4a97f.png) |
| 解释谁修改了文件 | 约 00:30，工具动作、原打印语句和修改后的语句同屏 | [修改原图](runs/2026-11-10T05-33-14-600Z-f196f7a3/edit.png) · [文章用图](https://cdn.paicoding.com/stutymore/paiwarp-ch01-edit-20261110133401-4754df5b.png) |
| 解释成功怎么判断 | 约 00:41，编译命令、运行命令、实际输出均可见，旁边引用报告的程序输出字段 | [编译原图](runs/2026-11-10T05-33-14-600Z-f196f7a3/compile.png) · [文章用图](https://cdn.paicoding.com/stutymore/paiwarp-ch01-compile-20261110133402-4f150377.png) |

[完整终端录像](runs/2026-11-10T05-33-14-600Z-f196f7a3/session.mp4)为 1160 × 794、25 帧/秒，画面范围是插件渲染的终端。安装步骤可用菜单路径说明；这段录像从本机终端开始，未拍摄安装对话框或作者发送聊天消息的桌面画面。

## 复现与开发时踩过的坑

- **本地开发入口。** 从仓库根目录进入 `plugins/paiwarp-dsh`，执行 `npm ci`；在桌面「插件 → 添加插件」填该目录的绝对路径，安装后点「立即启用」。打开 **paicli** 工作区，在新会话发送开篇那句话。工程按真实路径核对工作区，插件目录应放在仓库内。Java 17+、Maven、Node、FFmpeg、ffprobe、系统 Python 的 Playwright 和配套 Chromium 是本版依赖。可按[项目安装说明](../../plugins/paiwarp-dsh/README.md)逐项准备。
- **临时目录与本机权限是两回事。** 每次复制当前工作区的 `src`、`pom.xml`，再放入一份干净的 Hello.java；Java 的用户目录也单独创建，方便读取本轮会话记录。运行依然使用 Mac 的 Java、Maven 缓存和模型配置。完全权限会话直接执行，其他模式走桌面的单次审批。教程可用环境变量名说明凭据来源，材料中的公开图和两个 JSON 已足够写稿。
- **宿主跑通了，右栏还可能是空的。** 开发时曾出现工具已经产出录屏，桌面页签却提示没有查看方式；修正页签注册标识后又发现客户端缺少远程命令服务的依赖声明。现有代码里，打开页签使用类型 `paiwarp`，渲染页签正文用注册标识 `paiwarp-dsh`，客户端显式注入 `remote.commands` 和 `remote.workspaceFiles`。验收要亲自在桌面确认右栏有实况且视频可播放。[客户端注册与文件读取](../../plugins/paiwarp-dsh/client.js)
- **首版能力边界。** 第一章的两条提问、检查条件和截图位置在 `chapter.py` 中明确配置。模型按步骤交回真实文本，宿主拒绝错会话、错步骤或不匹配的输入。设计稿里的任意章节自动发现属于后续方向；讲解已实现的终端路径时，以当前源码中的 Python PTY 为准。[章节实现](../../plugins/paiwarp-dsh/chapter.py) · [早期设计与目标](../../docs/paiwarp-dsh-design.md)
- **本地检查命令。** 在插件目录运行 `python3 -m unittest -q test_chapter` 可验证带 Windows 风格换行的文章只变三处图片地址，以及文章被并发修改时拒绝覆盖。这条测试覆盖写回边界。桌面端完整验收另有上面的五次键入、三张截图和运行报告。

官方参考均固定到本机实测的发布标签。插件打包与本地安装可参考[官方组合包教程](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.1/docs/user/develop/basic/publish.zh.md)。解释选型时可参考[官方右侧栏终端](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.1/packages/client/ui-sidebar-terminal/README.zh.md)和[官方 Agent 持久终端工具](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.1/packages/experimental/tool-terminal/README.zh.md)。
