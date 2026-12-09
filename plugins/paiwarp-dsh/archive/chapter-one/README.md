# 归档：第一章专用实现

这里的 `run.py`、`chapter.py`、`terminal.py`、`test_chapter.py` 是 PaiWarp 早期“只跑第一章”的专用实现，保留下来便于对照，不再被安装或调用。

通用版 `paiwarp-dsh` 0.2.0 的入口只有根目录的 `host.js` 和 `client.js`，运行依赖是 `lib/` 下的通用终端宿主。这些归档文件不包含在发布包里，也没有任何工具会引用它们。

如果只想看当年的第一章流程，请改读 `examples/paicli/chapter-01.md`：它描述同样的事情，但由外层 Agent 通过通用工具逐步执行。
