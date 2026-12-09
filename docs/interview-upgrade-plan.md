# PaiCLI 面试题对齐升级计划

来源：2026-10-09 面试文章《海康 Agent 面试 7 问》（toBeBetterJavaer `docs/src/sidebar/itwanger/ai/haikang-robot-agent-mianshi.md`）。文章按面试官期望的方案作答，下面是当前代码（HEAD `4ae374d`）和文章答案之间的差距，做完一项勾一项。路径相对 `src/main/java/com/paicli/`。

## P0：安全

- [x] **项目级 MCP 配置首次启动前确认**（文章 03 题）
  - 现状：`mcp/config/McpConfigLoader.java:27-55` 会加载项目目录下的 `.paicli/mcp.json`，启动时直接执行里面的命令。克隆一个自带 MCP 配置的陌生仓库，PaiCLI 一启动就会执行仓库作者写的命令
  - 目标：项目级配置里的 server 第一次启动前让用户确认，确认过的“命令 + 参数 + env + url + headers”记录哈希（cwd 固定为项目目录，配置里改不了，不参与计算），内容变化后重新确认；用户级配置不受影响
  - 做法：确认用 `/mcp trust <name>`（和 `/skill trust` 一致），没确认的 server 状态是“待确认”，启动时提示；交互式 CLI 是唯一会启动 MCP 的入口，没人确认就一直不启动
  - 注意：`load()` 用 `putAll` 合并，项目配置可以用同名 server 覆盖用户配置，所以确认要按“项目级来源 + 配置内容”记，不能只按名字；env 必须算进哈希（`NODE_OPTIONS=--require ./evil.js` 一样能执行任意代码）；记录方式参考 `skill/SkillStateStore.java` 的 `trustedProjectSkills`；微信、Runtime API、评测这类没人确认的场景默认不启动
- [x] **MCP 子进程环境变量白名单**（文章 03 题）
  - 现状：`mcp/transport/StdioTransport.java:32-49` 用 ProcessBuilder 默认继承父进程全部环境变量，再 `putAll` 配置里的 env，用户机器上的各种 API Key 都会传给 MCP 服务
  - 目标：先清空环境变量，只保留运行必需的变量，再加上配置里给这个 server 单独配置的 env
  - 注意：只留 PATH/HOME/LANG/TMPDIR 不够，国内很多人靠代理跑 `npx`。至少保留 `HTTP(S)_PROXY`/`NO_PROXY`（大小写都要）、`USER`、`SHELL`、`LC_*`、`NODE_EXTRA_CA_CERTS`、`npm_config_registry`；Windows 还要 `SystemRoot`、`APPDATA`、`USERPROFILE`、`COMSPEC`、`PATHEXT`。做完用本机的 chrome-devtools MCP 实际跑一次

## P1：工具参数校验

- [x] **执行前按 JSON Schema 统一校验参数**（文章 01 题）
  - 现状：`tool/ToolRegistry.java:1463-1466` 用 `readTree` 解析后把所有值 `asText()` 成字符串，没有通用的必填、类型、枚举校验，各工具自己临时检查；`Param` 记录（`:1933`）只有 name/type/description/required，生成的 Schema 没有 enum、范围；JSON 解析失败只返回 `"工具执行失败: " + 异常信息`；MCP 工具参数不做校验，原样发给 server（`mcp/McpClient.java:101-108`）
  - 目标：引入 networknt json-schema-validator，内置工具和 MCP 工具都在执行前按注册时的 Schema 校验；校验失败返回字段级错误（“参数 path 缺失”“max_results 必须是整数”）；JSON 解析失败单独返回“参数不是合法 JSON”并附上原文片段；`Param` 支持 enum 和数值范围
  - 做法：内置工具只拦结构问题（缺参数、传了对象 / 数组、不在 enum 里），单值类型和 null 仍交给工具自己解析——评测 F1/F2 的独立复算按这套语义还原 read_file 看到的内容（`"  +1 "`、阿拉伯-印度数字、null 都有用例），严格卡类型会让复算和实际对不上；MCP 按原始 Schema 严格校验（`McpSchemaSanitizer` 清洗后的那份会去掉 null 选项、放宽复杂的 anyOf / oneOf，拿来校验会变松或变严）；数值参数不加范围，工具现在会把超范围的值收回到合法范围，改成拒绝反而让弱模型重试；enum 用在 `create_project.type`、`save_memory.scope`；Jackson 从 2.16 升到 2.18.3 与校验库对齐，`-Pquick` 失败名单和升级前完全一致
  - 注意：MCP server 的 Schema 可能写得不规范或用了较新的 draft，加载失败时跳过校验并记日志，不能让工具整个不可用；内置工具现在靠 `parseInt` 能接受 `"top_k": "5"` 这种字符串数字，严格校验会让弱模型反复重试，开启 `typeLoose`

## P1：MCP 生命周期

- [x] **stdout 单行解析容错**（文章 03 题）
  - 现状：`mcp/transport/StdioTransport.java:115-135` 的 try/catch 包在整个读循环外面，MCP 服务往 stdout 打一行日志，读线程就退出，之后所有请求都只能等 60 秒超时，server 状态还显示 READY
  - 目标：每一行单独 try/catch，非 JSON 的行写进 stderr 环形缓冲并跳过，读线程继续
- [x] **回复 server 主动发来的请求**（文章 03 题）
  - 现状：`mcp/jsonrpc/JsonRpcClient.java:99-103` 把同时带 id 和 method 的消息当成响应处理，`pending` 里找不到就丢弃，不回复
  - 目标：识别 server 发来的请求，`ping` 回空结果，不支持的方法回 `-32601`
  - 注意：问题比“丢弃不回复”更严重。`handleMessage` 先按 id 去 `pending` 里找，不看 `method`；server 的请求 id 也从 1 开始，会和我们自己的请求撞号，把 server 的 ping 当成我们某个请求的回复（结果为空）。`asLong()` 还会把字符串 id 变成 0。要先看有没有 `method`，有就按请求处理，没有才去 `pending` 匹配
- [x] **进程退出检测与退避重启**（文章 03 题）
  - 现状：没有检测子进程退出，也没有健康检查，只能 `/mcp restart` 手动重启（`mcp/McpServerManager.java:180-192`）；`docs/phase-11-mcp-advanced.md:29,32` 把 crash 自动重启和 heartbeat 列为不做，`:146` 把指数退避重启列为后续项
  - 目标：用 `Process.onExit()` 注册回调，子进程退出后标记 ERROR、移除工具、让 pending 请求立即失败；按 1s、2s、4s 指数退避自动重启，连续失败 3 次停止并提示用户；定期发 ping 检测卡死。同步更新 phase-11 文档
  - 做法：ping 每 30 秒一次、只发给本地 stdio server，server 有请求在处理时跳过，连续 2 次不回才判定卡死；稳定运行 60 秒以上再崩溃，重启计数从头算；后台提示等下一个输入框前打印
- [x] **结束整棵进程树、清理孤儿进程**（文章 03 题）
  - 现状：`StdioTransport.close()`（`:85-113`）只对直接子进程 destroy/destroyForcibly，npx 拉起的 node 进程会残留；JVM 被 kill -9 时 shutdown hook（`cli/Main.java:315`）不执行，没有其他清理手段。`eval/benchmark/BenchmarkSubprocess.java:54-156` 已有 `ProcessHandle.descendants()` 的写法可以复用
  - 目标：关闭时先取 `descendants()`，从叶子进程开始依次结束；启动时把子进程 PID 写入 `~/.paicli/mcp-pids`，下次启动先清理仍存活的旧进程
  - 注意：PID 会被复用，记录时一起存启动时间（`ProcessHandle.info().startInstant()`）和命令，清理前核对，对不上不杀；可能同时开着多个 PaiCLI，要记下所属 PaiCLI 的 PID，只在它已退出时清理；`BenchmarkSubprocess` 按 PID 倒序结束并不是真正的“从叶子开始”（PID 会回绕），能复用的是“先记下整棵进程树、再结束根进程”
- [x] 顺带：`McpServerManager.java:459` 创建的 `NotificationRouter` 没有保存引用，`close()` 从未被调用；`docs/phase-10-mcp-core.md:154` 写 initialize 超时 30 秒（代码是 60 秒），`:89` 写关闭前先发 shutdown 通知（代码已去掉），文档需要同步

## P2：代码索引性能

- [x] **按文件哈希做增量索引**（文章 04 题）
  - 现状：`rag/CodeIndex.java:104-108` 每次 `/index` 先 `clearProject()` 再全量重建，没有 hash/mtime 判断；所有 entry 先攒在内存里再统一落库（`:71-72`）；读取文件没有大小上限
  - 目标：`code_chunks` 记录文件内容哈希，只重建哈希变化的文件，删除文件对应的 chunk 和 relation；超过 1MB 的文件跳过；按文件分批落库
- [x] **Embedding 批量调用**（文章 04 题）
  - 现状：`rag/EmbeddingClient.java:46-61` 每个 chunk 发一次 HTTP 请求
  - 目标：Ollama 用 `/api/embed` 的数组输入，OpenAI 兼容接口用数组 input，每批 10 条起
- [x] **并行解析**（文章 04 题）
  - 现状：`CodeIndex.java:77-102` 单线程顺序解析
  - 目标：每个线程用 ThreadLocal 持有自己的 JavaParser 实例（官方说明实例不是线程安全的），默认 4 个线程，可配置
  - 做法：指纹单独存 `indexed_files` 表（文件路径 + SHA-256 + Embedding 模型），换模型全量重建，没有指纹的旧索引第一次整体重建；Java 文件只解析一次，分块和关系分析共用语法树；Embedding 跨文件批量调用（默认 32 条一批），一批文件一个事务，某批失败时保留这些文件的旧索引、下次重试（原来 Ollama 没开时跑 /index 会把索引清空）
  - 实测（本地 Ollama nomic-embed-text，pmhub 1892 个文件）：改动前全量 218.9 秒；改动后第一次全量 128.7 秒（4 个超 1MB 文件跳过），没改动再跑 0.8 秒。全量只快 1.7 倍，时间主要花在 Ollama 计算向量上

## P2：内存

- [x] **请求体流式写出**（文章 05 题）
  - 现状：`llm/AbstractOpenAiCompatibleClient.java:112-113` 每轮把完整对话历史 `buildRequestBody(...).toString()` 成一个字符串，再交给 OkHttp 编码成字节数组，长上下文时在 G1 里是巨型对象
  - 目标：自定义 OkHttp `RequestBody`，在 `writeTo(BufferedSink)` 里用 Jackson `JsonGenerator` 直接写出
  - 实测：PaiCLI 自己的源码当工具结果拼出约 1M token 的对话（350 万字符代码）加 3 张 1MB 截图，请求体 7.9MB；原做法每次请求分配 90.5MB（建树 4.7 + toString 54.5 + 转字节 31.3），`JsonRequestBody` 4.7MB，请求体逐字节一致
  - 做法：先写一遍计数流拿长度，照常带 Content-Length，不用分块传输；emoji 用 `COMBINE_UNICODE_SURROGATES_IN_UTF8` 原样写出（默认会转义成代理对，内容等价但字节不同）
  - 注意（动手前的两个顾虑，都已解决）：一是这项原来没有实测数据，现在已补上，见上面的“实测”；二是担心改完只能走分块传输、个别代理网关不接受，现在先写计数流拿到长度，照常带 Content-Length

## 同步修改

- [x] 进程生命周期做完后更新 `AGENTS.md` 的“下一步”和“还没做到的”（都写着 server 断线恢复 / 自动重启没做）
- MCP 改动按 `AGENTS.md` 的同步表一起改 HITL、AuditLog、提示词、文档、测试，以及 `docs/articles/paicli-interview-mcp.md`

## 执行顺序

1. 第一批：项目级 MCP 确认、环境变量白名单、stdout 单行容错、server 请求识别
2. 第二批：进程退出检测与退避重启、结束整棵进程树
3. 第三批：参数 Schema 校验
4. 最后：RAG 三项、请求体流式写出

## 实测记录（2026-10-09，文章 04、05 题的数据来源）

- 环境：Apple M3 Max，JDK 21.0.9，`-Xmx2g`，javaparser-core 3.28.0，配置和 `rag/JavaSourceParser.java:16-17` 相同（Java 17 语言级别）
- 样本：本地 flexmark-java、PaiFlow、pmhub、ruoyi-ai、paicoding 五个项目，按 `CodeIndex` 的目录过滤规则取 `.java` 文件，共 5874 个文件、2061 万字符、58 万行；解析出 6297 个类、30809 个方法、189455 处方法调用，1 个文件解析失败
- 解析 + findAll 类/方法/方法调用：单线程首轮 5.5 秒，预热后约 4.6 秒；ThreadLocal 实例并行 2 线程 2.4–2.6 秒、4 线程 1.9–2.0 秒、8 线程 2.3–2.4 秒、16 线程约 3.0 秒（`-Xmx8g` 结果相同）
- 单线程一轮分配约 4.8GB；整个测试 Young GC 70 次，累计约 0.1 秒，Old GC 0 次
- Embedding：本地 Ollama `nomic-embed-text`，取 PaiCLI 源码里的 200 个真实方法体（平均 454 字符），逐条 `/api/embeddings` 平均 16.4ms/条；`/api/embed` 每批 10 条 8.1ms/条，每批 50 条 7.2ms/条。按 37106 个 chunk 估算，逐条约 10 分钟

## 第二轮：京东 Agent 面试 5 问（2026-10-19）

来源：toBeBetterJavaer `docs/src/sidebar/itwanger/ai/jingdong-codex-agent-mianshi.md`，对照 HEAD `78786aa`。文章 02、03、04、05 题按面试官期望的完整方案作答，下面是当前代码与文章答案之间的差距。

- [ ] **云端沙箱资源池接口与交互式 CLI 默认环境清洗**（文章 02 题、03 题）
  - 现状：`tool/CommandSandboxMode.java:9-17` 默认 `off`，此时 `tool/ToolRegistry.java:1809-1811` 的 `execute_command` 继承父进程全部环境变量（含各家 API Key），只在沙箱开启或评测入口显式设置 `setSanitizeCommandEnvironment(true)` 时才剥离 `*_API_KEY`、`*_SECRET`、`*_PASSWORD`；沙箱仅支持本机 macOS Seatbelt 与 Linux bubblewrap（`tool/CommandSandbox.java:16-28`），没有面向 Runtime API 多租户模式的容器/微虚拟机沙箱池与会话亲和、闲置冻结调度抽象
  - 目标：`execute_command` 在默认模式下也默认剥离敏感环境变量（与 `mcp/transport/McpChildEnvironment.java:16-31` 对齐）；为 `runtime/api/RuntimeApiServer.java` 抽取出远程沙箱执行器接口与会话级沙箱池管理（支持预热实例分配、会话亲和绑定、空闲超时回收与工作区隔离）
- [ ] **Plan-and-Execute 多步任务图 Checkpoint 持久化与中断恢复**（文章 04 题）
  - 现状：`history/ConversationLedger.java:5-16` 的 JSONL 账本和 `/resume` 只还原 ReAct 主循环的 `conversationHistory`；`agent/PlanExecuteAgent.java:460-520` 与 `plan/ExecutionPlan.java` 的 DAG 任务节点状态（待执行、执行中、已完成、跳过）和已完成节点输出只保存在内存里，进程重启后无法从中断的子任务节点续跑
  - 目标：在 `~/.paicli/history/plans/<session>.json`（或账本事件）中每完成一个 Plan 子任务就持久化一次任务图节点状态、已完成节点摘要与对应的 `PRE_TURN` 快照引用；`/resume` 检测到未完成的执行计划时，跳过已成功的只读节点，将中断节点的工作区回滚至执行前快照后从断点继续执行
- [ ] **交替修改与跑测试死循环的滑动窗口检测**（文章 05 题追问）
  - 现状：`agent/RunawayGuard.java:87-96`、`:109-114` 的动作键和错误键只要在某一步没有出现就会清零；`agent/AgentBudget.java:107-121` 比较的是整步的“工具名 + 原始参数”签名。当模型在修 bug 时陷入“一步 `edit_file`（每次修改内容略不同）、一步 `execute_command`（跑同一条失败测试）”的交替循环时，连续步计数每次在 `edit_file` 步被清零，连续 3 步提醒和连续 5 步停滞检测都无法触发
  - 目标：在 `RunawayGuard` 中增加固定长度滑动窗口（如最近 10 个工具步），不要求连续相邻，按规范化后的测试命令累计失败次数、按目标文件路径累计局部编辑次数；当窗口内同一测试命令累计失败达到 3 次或同一文件反复编辑超过 4 次仍未通过验证时，注入禁止重复已失败改法的反思提醒，并在连续恶化时提示或触发回滚至 `PRE_TURN` 快照

## 第三轮：xiaom Agent 面试 5 问（2026-10-20）

来源：toBeBetterJavaer `docs/src/sidebar/itwanger/ai/xiaomi-agent-eval-memory-kvcache-mianshi.md`，对照 HEAD `78786aa`。文章 01、02、04 题按面试官期望的完整方案作答，下面是当前代码与文章答案之间的差距。

- [ ] **LLM-as-Judge 批量评测运行器与人工标注一致率校准**（文章 01 题追问）
  - 现状：`eval/LlmJudge.java:54-121` 和 `eval/PositionBalancedPairwiseJudge.java:34-53` 只实现了单样本与单对答案的评估逻辑，`docs/llm-as-a-judge.md:79-84` 明确标注尚未实现数据集加载器、批量 Runner、跨厂商裁判路由以及与人工标注计算一致率（如 Cohen's Kappa 或一致百分比）的校准脚本
  - 目标：在 `eval/` 下增加批量评测数据集加载器与校准对比工具，支持固定低 temperature、路由独立于被测 Agent 的第三方裁判模型，并对抽样的人工盲评 JSONL 集合计算模型裁判与人工判断的一致率，低于阈值时输出漂移告警
- [ ] **代码变更静态安全污点前置扫描与 Reviewer 异常默认拒绝**（文章 02 题）
  - 现状：`harness/BetterHarnessRunner.java:115-162` 审查的是编码 Agent 外层工作流而非针对 Git Diff 的代码安全漏洞审查，没有前置提取 SQL 拼接、`ProcessBuilder` 命令调用、反序列化、硬编码密钥等 AST 污点与上下游调用链快照；同时 `agent/AgentOrchestrator.java:541-549`、`:600-607` 在 Reviewer 的 LLM 调用发生异常时直接保留结果算通过，未做到异常路径 fail-closed
  - 目标：新增针对代码变更的只读安全审查入口，先结合 `rag/CodeAnalyzer.java` 的 AST 调用关系与静态高危规则生成变更文件及上下游调用链的证据包，再交由三路安全专项只读通道并行审查；将 `AgentOrchestrator` 中 Reviewer 调用异常的兜底逻辑改为默认拒绝（未通过），与 `agent/TeamReviewVerdict.java:18-30` 的 fail-closed 语义对齐
- [ ] **长期记忆向量混合检索与关联源码修改时间（mtime）失效校验**（文章 04 题追问）
  - 现状：`memory/MemoryRetriever.java:65-74` 仅采用 jieba 分词与关键词匹配打分，没有结合向量语义检索；`:103-108` 只按 `lastVerifiedAt` 超过 30 天标注“可能已过时”，没有记录或比对记忆条目所关联源码文件的最后修改时间（mtime）
  - 目标：在 `MemoryEntry` 元数据中支持绑定关联源码文件相对路径，检索注入前对比工作区文件当前 mtime 与记忆 `lastVerifiedAt`，若文件在记忆核实后发生过修改则自动降权并标注“关联文件已变更，可能已过时”；为 `MemoryRetriever` 增加可选的本地向量余弦相似度 + 关键词混合打分

## 第四轮：PDD Agent 面试 5 问（2026-10-21）

来源：toBeBetterJavaer `docs/src/sidebar/itwanger/ai/pdd-agent-skill-transaction-mianshi.md`，对照 HEAD `78786aa`。文章 03、05 题按面试官期望的完整方案作答，下面是当前代码与文章答案之间的差距。

- [ ] **多步调用全局剩余时间（Deadline）裁剪、重试预算熔断与跨供应商故障切换**（文章 03 题）
  - 现状：`llm/AbstractOpenAiCompatibleClient.java:24-32` 与 `tool/ToolRegistry.java:1666-1720` 的超时均为单步独立计时，ReAct 循环与 Plan 执行过程没有携带顶层请求全局截止时间（Deadline）动态裁剪下游单步超时；`llm/LlmRetryPolicy.java:33-40` 只按单请求最多 3 次指数退避重试，没有滑动窗口 10% 重试预算限制，也没有跨供应商熔断与备用模型自动故障切换
  - 目标：在 `Agent` 与 `PlanExecuteAgent` 执行上下文中支持可选的全局 Deadline，每次调用 LLM 或工具前取组件超时与全局剩余时间的较小值，剩余时间不足时主动注入收尾指令；在 LLM 客户端层增加滑动窗口重试预算统计（重试占比超 10% 停止重试）与跨供应商 fallback 路由
- [ ] **写操作工具幂等键注入与超时“状态未知”先查后补协议**（文章 03 题追问）
  - 现状：`tool/ToolRegistry.java:1635-1637` 仅通过 `PARALLEL_SAFE_TOOLS` 区分能否并行，外部 MCP 工具调用（`mcp/McpClient.java`）没有按“会话 ID + 轮次 + 工具名 + 参数哈希”注入幂等键；工具发生超时时仅返回通用超时错误文本，没有显式标注远端执行状态未知（Uncertain State）及要求模型先调用查询工具核实状态再决定是否补发
  - 目标：为工具描述符增加读写与幂等属性元数据，调用支持幂等的外部写工具时自动生成并透传确定性幂等键；当有副作用的写工具发生读取超时时，统一返回带“远端实际执行状态未知，请先调用只读查询工具核实状态，勿直接使用原参数重复调用”的结构化错误提示，并在 `base.md` 工具策略中同步约束
- [ ] **Plan-and-Execute 多步任务图外部写工具逆向 Saga 补偿注册与自动回滚**（文章 05 题）
  - 现状：`snapshot/SideGitManager.java:103-124` 的 `PRE_TURN` 快照仅能回滚本地工作区文件；`agent/PlanExecuteAgent.java:481-499` 在子任务失败且重规划耗尽后仅将下游任务标记为 `SKIPPED`，对于前面步骤已成功执行的外部 MCP 写操作没有记录补偿账本或触发逆向补偿调用
  - 目标：支持在工具注册表与 MCP 工具配置中为有外部副作用的写工具声明配对的逆向补偿工具及参数映射规则；`PlanExecuteAgent` 执行期间将已成功的外部写操作记录到任务账本，当计划终止且需要回滚时，由编排器按账本逆序自动调用配对补偿工具并记录补偿结果

## 第五轮：携程 Agent 面试 5 问（2026-10-23）

来源：toBeBetterJavaer `docs/src/sidebar/itwanger/ai/xiecheng-agent-tool-context-permission-mianshi.md`，对照 HEAD `8c19e2d`。文章 05 题按面试官期望的完整方案作答，下面是当前代码与文章答案之间的差距。

- [ ] **工作区内部敏感子路径（`.git/hooks`、`.env` 等）写保护拦截**（文章 05 题）
  - 现状：`policy/PathGuard.java:53-89` 只校验目标路径规范化与 `toRealPath` 后是否落在当前项目根目录内，而在默认 `auto` 模式下 `write_file` 和 `edit_file` 不经过审查分类器直接执行（`hitl/HitlToolRegistry.java:51-75`），模型可直接覆写工作区内的 `.git/hooks/*`、`.git/config`、`.env`、`.paicli/mcp.json` 等可执行或凭证配置文件实现持久化命令执行
  - 目标：在 `PathGuard`（或写文件前置策略）中增加工作区内部高危子路径写保护清单（`.git/hooks/**`、`.git/config`、`.env*`、`.paicli/mcp.json`、`.paicli/skills/**`），auto 模式下对此类路径的 `write_file` / `edit_file` 拒绝静默写入并强制转人工确认或直接拦截

## 第六轮：字节 Agent 面试 5 问（2026-10-26）

来源：toBeBetterJavaer `docs/src/sidebar/itwanger/ai/zijie-agent-graph-state-routing-mianshi.md`，对照 HEAD `8c19e2d`。文章 01 题结合 `JobClaw` 的三层意图分类路由与 `PaiCLI` 的执行路径分流作答，下面是 `PaiCLI` 当前代码与文章完整方案之间的差距。

- [ ] **入口分级意图路由（会话亲和绑定 + 关键词置信度 + 轻量模型结构化分类）**（文章 01 题）
  - 现状：`cli/Main.java:995-1019` 仅根据用户显式输入的 `/plan`、`/team` 前缀或当前 `SessionMode` 分流 ReAct、Plan-and-Execute 与 Multi-Agent 模式，未像 `JobClaw`（`CompositeIntentClassifier` / `IntentBasedAgentRouter`）那样支持基于会话亲和、规则置信度与轻量大模型 JSON 置信度分数的自动流程路由
  - 目标：在 `cli/` 与 `agent/` 入口增加可选的分级意图路由器，在未显式指定 `/plan` 或 `/team` 时，支持结合当前会话绑定状态、关键词特征与轻量分类器输出的结构化 JSON（含 `intentType`、`confidence`、`reasoning`）自动将跨模块复杂任务路由至 Plan 或 Team 流程，低置信度时走默认 ReAct 或提示澄清

## 第七轮：第 3 期 Memory 教程重构（2026-11-05）

来源：`docs/articles/build-agent-p3-memory.md`，对照 HEAD `8c19e2d`。除第二轮（Plan 任务图 Checkpoint 持久化）和第三轮（长期记忆向量混合检索与关联源码 mtime 校验）已登记项外，补充以下待对齐项。

- [ ] **压缩触发 Token 估算计入 `tools` Schema 与 `reasoningContent` 及超窗 400 自动压缩重试**（第 02 节）
  - 现状：`memory/AutoCompactionManager.java:68`、`memory/ToolResultClearer.java:81`、`memory/ConversationHistoryCompactor.java:135` 仅调用 `memory/TokenBudget.java:98-126` 的 `estimateMessagesTokens(history)`，未计入 `msg.reasoningContent()` 和当前挂载工具的 `estimateToolsSchemaTokens()`；且当估算偏小导致 LLM 返回上下文超窗 400 错误时，调用层没有捕获超窗错误先执行一次强制压缩再自动重试的兜底
  - 目标：在 `TokenBudget.estimateMessagesTokens` 中累加 `msg.reasoningContent()` 的 Token 估算，并在 `AutoCompactionManager` 阈值比较时计入工具 Schema 开销；在 Agent 调用 LLM 捕获上下文长度超限错误时，触发一次强制压缩后重试请求
- [ ] **Plan 与 Team 模式的长期记忆检索注入对齐至 `PromptAssembler` 的 `Project Context` 段**（第 09 节）
  - 现状：`agent/PlanExecuteAgent.java:676-682` 将 `memoryManager.buildContextForQuery(...)` 检索出的相关长期记忆拼接在子任务 `user` 消息末尾，而未通过 `PromptContext.builder().memoryContext(...)` 放入 system prompt 的 `## Project Context` 段；`agent/AgentOrchestrator.java` 与 `agent/SubAgent.java` 仅注入了 `PAI.md`，未调用 `buildContextForQuery` 检索长期记忆
  - 目标：将 `PlanExecuteAgent` 与 `SubAgent` 的相关长期记忆统一通过 `PromptAssembler` 组装进 system prompt 末尾的 `## Project Context` 段（排在静态 `PAI.md` 之后），与 ReAct 模式保持一致
- [ ] **自动事实提取后台异步执行与轻量模型路由**（第 08 节）
  - 现状：`agent/Agent.java:312`、`agent/PlanExecuteAgent.java:347`、`agent/AgentOrchestrator.java:192` 在顶层任务完成返回前，于主线程同步调用 `memory/AutoFactExtractor.java:70-85` 的 `extractFacts`，且直接使用主会话 `llmClient`
  - 目标：将任务完成后的 `extractFactsFromUserTurn` 改为后台单线程异步执行（退出前优雅等待或落盘），并支持通过配置指定关闭思考的轻量小尺寸模型客户端执行抽取

## 第八轮：第 4 期 RAG 与代码检索教程重构（2026-11-06）

来源：`docs/articles/build-agent-p4-rag.md`，对照 HEAD `8c19e2d`。下面是当前代码与文章完整方案之间的差距。

- [ ] **AST 分块覆盖 Java 17 `record`、`enum` 与构造方法**（第 02 节）
  - 现状：`rag/CodeChunker.java:95-120` 仅遍历 `ClassOrInterfaceDeclaration` 与 `clazz.getMethods()`，顶层 `RecordDeclaration`、`EnumDeclaration` 会因 `chunks.isEmpty()` 退化为按 2000 字符切分的 `file` 块，且构造方法 `ConstructorDeclaration` 未单独生成 `method` 块
  - 目标：在 `CodeChunker.chunkJavaFile` 中一并遍历 `RecordDeclaration`、`EnumDeclaration` 以及类/record 内的 `ConstructorDeclaration`，统一生成 `class` 块与 `method` 块
- [ ] **`code_chunks` 表持久化起止行号并在 `SearchResultFormatter` 中输出行号区间**（第 04 节、第 07 节）
  - 现状：`rag/CodeChunk.java:13` 已计算并保存 `startLine` 和 `endLine`，但 `rag/VectorStore.java:40-51` 的 `code_chunks` 建表语句与 `SearchResult` 记录未包含 `start_line`、`end_line` 列，`rag/SearchResultFormatter.java:41-59` 的 `formatForTool` 输出中缺少行号区间
  - 目标：在 `VectorStore.code_chunks` 表与 `SearchResult` 中增加 `start_line`、`end_line` 字段（`chunkLargeText` 按行分段时同步记录起止行号），并在 `SearchResultFormatter.formatForTool` 中输出文件路径与起止行号，方便模型拿到 `search_code` 结果后直接调用 `read_file(offset, limit)` 精读
- [ ] **混合检索双重命中奖励严格限定为“语义召回 + 关键词召回”跨路命中**（第 05 节）
  - 现状：`rag/CodeRetriever.java:56-66`、`:84-101` 对语义结果和每个分词关键词结果统一调用 `mergeResult`，当某个代码块未进入语义 TopK、但被两个不同关键词命中时，第二次进入 `mergeResult` 也会触发 `+0.1` 的 `dualMatchBonused` 奖励
  - 目标：区分语义召回集合与关键词召回集合，仅当同一代码块同时出现在语义候选与关键词候选中时才加一次 `+0.1` 双重命中奖励
- [ ] **AST 调用关系 `scope` 类型消歧与 `/search`、`/graph` 项目路径同步**（第 06 节、第 07 节）
  - 现状：`rag/CodeAnalyzer.java:91-100` 提取 `calls` 关系时 `toName` 仅记录 `call.getNameAsString()` 裸方法名，未结合当前类的字段声明、方法参数类型与 `imports` 解析目标类名；`cli/Main.java:925`、`:949` 的 `/search` 和 `/graph` 硬编码了 `new CodeRetriever(".")`，当用户通过 `/index /other/path` 索引其他目录后，手动执行 `/search` 与 `/graph` 仍查询当前工作目录
  - 目标：在 `CodeAnalyzer` 中结合字段、参数与 `imports` 表将 `MethodCallExpr` 的 `scope` 映射为 `目标类名.方法名`；将 `Main.java` 中 `/search` 和 `/graph` 的 `CodeRetriever` 路径改为读取 `reactAgent.getToolRegistry().getProjectPath()`

## 第九轮：第 9 期联网搜索与抓取教程重构（2026-11-12）

来源：`docs/articles/paicli-websearch-webfetch.md`，对照 HEAD `bd9a283`。下面是当前代码与文章完整方案之间的差距。

- [ ] **`WebFetcher` 禁用自动重定向（或逐跳重验 `NetworkPolicy`）与连接层 IP 绑定防 DNS Rebinding**（第 04 节、第 05 节）
  - 现状：`web/WebFetcher.java:44-48` 使用默认 `OkHttpClient`（默认跟随 301/302/307/308 重定向），公网合法 URL 通过 `ToolRegistry.webFetch` 中的 `networkPolicy().checkUrl(url)` 预检后可返回 `302 Location: http://127.0.0.1:8080/...` 绕过 SSRF 检查；`web/NetworkPolicy.java:98-128` 仅在预检时解析一次 DNS，未将解析出的安全 IP 绑定到 OkHttp `Dns`，且未拦截 `addr.isMulticastAddress()` 和 IPv6 唯一本地地址（ULA `fc00::/7`，JDK `isSiteLocalAddress()` 仅检查已废弃的 `fec0::/10`）
  - 目标：在 `NetworkPolicy.checkHost` 中补齐多播地址与 IPv6 `fc00::/7` 拦截；在 `WebFetcher` 中关闭 OkHttp 自动重定向，手动处理最多 3 跳重定向并对每一跳 `Location` 目标重新执行 `NetworkPolicy.checkUrl`，同时通过自定义 `Dns` 将每跳预检通过的 `InetAddress` 列表直接传给连接层，消除二次 DNS 解析窗口
- [ ] **`WebFetcher` 非文本 `Content-Type` 拦截与 5MB 字节截断标记透传**（第 04 节）
  - 现状：`web/WebFetcher.java:57-61`、`:83-89` 未检查响应 `Content-Type`，遇到图片、音视频、PDF 或压缩包仍读取 5MB 二进制字节并按 UTF-8 解码送入 `Jsoup.parse`；且 `fetchPage()` 调用 `FetchResult.fromMarkdown` 时丢弃了 `raw.truncated()`，当 5MB 字节截断后提取出的 Markdown 短于 `maxChars` 时，`FetchResult.truncated` 会显示为 `false`
  - 目标：在读取响应体前校验 `Content-Type`，仅放行 `text/*`、`application/xhtml+xml`、`application/xml`、`application/json` 等文本类型（`text/plain` 与 `application/json` 直接按字符集返回无需 Jsoup 剥离标签）；将 `raw.truncated()` 一并合入 `FetchResult.truncated`
- [ ] **`NetworkPolicy.acquire()` 并发安全限流**（第 05 节）
  - 现状：`web/NetworkPolicy.java:81-96` 使用两个独立的 `AtomicLong`（`windowStart` 与 `counter`）实现固定窗口计数，未加锁或 CAS 同步；而 `web_fetch` 在 `ToolRegistry.PARALLEL_SAFE_TOOLS` 中支持最多 4 线程并行，窗口到期瞬间并发线程会同时重置 `counter` 造成计数丢失
  - 目标：将 `NetworkPolicy.acquire()` 改为 `synchronized` 或单状态 CAS 同步更新，确保多线程并发调用 `web_fetch` 时窗口切换与计数严格原子化
- [ ] **`HtmlExtractor.cleanNoise` 顶层容器豁免与词边界匹配**（第 04 节）
  - 现状：`web/HtmlExtractor.java:38-42`、`:68-83` 遍历 `doc.select("[class],[id]")` 做 `marker.contains(kw)` 子串匹配且未排除顶层容器，导致 `<body class="page-with-sidebar">` 或 `<article class="post-comment-enabled">` 被整棵删空，且关键词 `"ads"` 会误删 `loads`、`threads`、`downloads`、`headers` 等正常正文块
  - 目标：在 `cleanNoise` 中豁免 `html`、`body`、`main`、`article` 标签，并将 `class`/`id` 按非字母数字分隔符拆分为词元（token）集合后再与 `NOISE_CLASS_KEYWORDS` 匹配
- [ ] **`StepSearch` MCP 分支提取结构化 `discoveredUrls`**（第 03 节、第 06 节）
  - 现状：`tool/ToolRegistry.java:1110-1122` 在 `step-3.7-flash*` 模型命中 `mcp__step_search__web_search` 时直接返回 `ToolOutput.text(stepResult)`，未解析其中的链接填入 `discoveredUrls`，导致 `TurnToolPolicy` 的 `groundedUrls` 为空，后续轮次无法对搜出的链接调用 `web_fetch`
  - 目标：从 `step_search` MCP 返回结果中提取合法的 `http/https` 链接并封装为 `ToolOutput.discovered(text, urls)`，使 `step-3.7-flash` 下的“先搜后抓”授权与内置 `SearchProvider` 保持一致

