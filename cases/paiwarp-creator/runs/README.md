# PaiWarp 创造版运行目录

每次在桌面端执行“用 PaiWarp 创造版复跑第二章”时，插件会在本目录新建一个带时间戳和短编号的子目录，写入：

- 第 09 节四个原图位置的真实终端截图：`p2-01-serial-plan.png`、`p2-02-parallel-plan.png`、`p2-03-revised-plan.png`、`p2-04-plan-mode-task.png`
- 可播放的 `session.mp4`
- `result.json` 和 `execution-log.json`
- `build-agent-p2-plan-execute.md` 演示副本；副本只把第 09 节四处图片地址改为同目录相对路径，正文和原教程其余内容保持不变

插件不会预置假截图或假录屏。第一次安装后请按插件 README 的“一句话验收”实际运行；没有通过时 `result.json` 会记录失败原因和实际计划依赖，不会写成成功。
