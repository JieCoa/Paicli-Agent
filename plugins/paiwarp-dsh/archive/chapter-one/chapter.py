"""The supported chapter's editable image slots and verified, real PaiCLI turns."""
import hashlib
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path

ARTICLE = Path("docs/articles/build-agent-from-scratch.md")
PROMPTS = ["读取 demo/src/main/java/com/example/Hello.java，把输出改成 Hello PaiCLI", "进入 demo 目录，编译并运行 Hello.java"]
NAMES = ["startup", "edit", "compile"]


def slots(data):
    start = data.index("## 07、跑起来看看".encode())
    end = data.index(b"\n## ", start + 3)
    section = data[start:end]
    prompts = [s.encode() for s in PROMPTS]
    boundaries = [0, section.index(prompts[0]), section.index(prompts[1]), len(section)]
    found = []
    for a, b in zip(boundaries, boundaries[1:]):
        matches = list(re.finditer(rb"(?m)^!\[[^\]\r\n]*\]\((https://cdn\.paicoding\.com/[^\s()]+\.png)\)\s*$", section[a:b]))
        if len(matches) != 1:
            raise ValueError("第 07 节截图位置不唯一，保留原教程")
        m = matches[0]
        found.append((start + a + m.start(1), start + a + m.end(1)))
    return found


def replace_images(root, original, output, report):
    script = Path.home() / ".codex/skills/article-image-cdn/scripts/upload-image-to-paicoding-oss.js"
    config = Path(os.getenv("PAIWARP_CDN_ENV", str(root.parent / "toBeBetterJavaer/.env")))
    if not script.is_file() or not config.is_file():
        raise ValueError("截图已保存，缺少 CDN 上传脚本或 PAIWARP_CDN_ENV 配置")
    ranges = slots(original)
    urls = []
    for name in NAMES:
        image = output / (name + ".png")
        run = subprocess.run(["node", str(script), "--image", str(image), "--name", "paiwarp-ch01-" + name,
                     "--env", str(config), "--json"], capture_output=True, timeout=90)
        if run.returncode:
            raise RuntimeError("CDN 上传失败：" + name)
        url = json.loads(run.stdout)["cdnUrl"]
        if not re.fullmatch(r"https://cdn\.paicoding\.com/[\w./-]+\.png", url):
            raise ValueError("CDN 图片地址不符合教程约定")
        with urllib.request.urlopen(url, timeout=30) as response:
            if hashlib.sha256(response.read()).digest() != hashlib.sha256(image.read_bytes()).digest():
                raise RuntimeError("CDN 图片和本次截图内容不同")
        urls.append(url)
    apply_urls(root / ARTICLE, original, urls)
    report["screenshots"] = dict(zip(NAMES, urls))
    # The site's copy may contain independent prose edits. Patch only its three URLs.
    mirror_dir = Path(os.getenv("JAVABETTER_PAICLI_DIR", str(root.parent / "toBeBetterJavaer/docs/src/sidebar/itwanger/paicli")))
    mirror = mirror_dir / ARTICLE.name
    if mirror.is_file():
        try:
            copy = mirror.read_bytes()
            if any(copy[a:b] != original[c:d] for (a,b),(c,d) in zip(slots(copy),ranges)):
                report["siteCopy"] = "原图与源文不一致，保留站点副本"
            else:
                apply_urls(mirror, copy, urls)
                report["siteCopy"] = str(mirror)
        except (OSError, ValueError, RuntimeError) as e:
            report["siteCopy"] = str(e)


def apply_urls(target, original, urls):
    updated = original
    for (a, b), url in reversed(list(zip(slots(original), urls))):
        updated = updated[:a] + url.encode() + updated[b:]
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(dir=target.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(updated)
            f.flush()
            os.fchmod(f.fileno(), target.stat().st_mode & 0o777)
            if target.read_bytes() != original:
                raise RuntimeError("运行期间教程已变化，保留作者改动")
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)


def events(home, question):
    logs = list((home / ".paicli/history/raw").glob("*.jsonl"))
    if len(logs) != 1:
        return []
    rows = []
    for line in logs[0].read_bytes().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        msg = row.get("message") or {}
        if row["event"] == "user" and question in (msg.get("content") or ""):
            rows = [row]
        elif rows:
            rows.append(row)
    return rows


def turn(terminal, home, prompt):
    terminal.enter(prompt)
    terminal.wait(lambda: any(x["event"] == "assistant" for x in events(home, prompt)), 210, prompt)
    terminal.settle(1)
    return events(home, prompt)


def tool_results(rows):
    names = {}
    results = []
    for row in rows:
        msg = row.get("message") or {}
        for call in msg.get("toolCalls") or []:
            names[call["id"]] = call.get("function", {}).get("name") or call.get("name")
        if row["event"] == "tool_result":
            results.append((names.get(msg.get("toolCallId")), msg.get("content") or ""))
    return results


def execute(terminal, home, source, report):
    terminal.wait(lambda: "paiwarp $" in terminal.text(), 20, "shell 提示符")
    report["shellPid"] = terminal.pid
    terminal.phase = "在本机编译 PaiCLI"
    stamp = terminal.work / ".paiwarp-last-status"
    stamp.unlink(missing_ok=True)
    terminal.enter("mvn clean package")
    terminal.wait(lambda: stamp.exists() and stamp.read_text().strip() != "", 240, "Maven 返回")
    report["buildExit"] = int(stamp.read_text())
    if report["buildExit"] != 0:
        raise RuntimeError("Maven 构建失败")
    terminal.phase = "启动真实的 PaiCLI"
    stamp.unlink()
    terminal.write("\x0c")
    terminal.enter('java -Duser.home="$PAIWARP_SESSION_HOME" -jar target/paicli-1.0-SNAPSHOT.jar')
    terminal.wait(lambda: bool(list((home / ".paicli/history/raw").glob("*.jsonl"))) and
                  "PaiCLI" in terminal.text(), 65, "PaiCLI 启动画面")
    terminal.settle(1.3)
    terminal.capture("startup")
    terminal.phase = "让 PaiCLI 读取并修改 Hello.java"
    first = tool_results(turn(terminal, home, PROMPTS[0]))
    if 'System.out.println("Hello PaiCLI");' not in source.read_text() or not any(name in ("edit_file", "write_file") for name, _ in first):
        raise RuntimeError("没有验证到本次真实工具调用和文件修改")
    report["editTools"] = [k for k, _ in first]
    terminal.capture("edit")
    terminal.phase = "让 PaiCLI 编译并运行 Hello.java"
    rows = turn(terminal, home, PROMPTS[1])
    second = tool_results(rows)
    commands = [json.loads(call["function"]["arguments"]).get("command", "")
                for row in rows for call in (row.get("message") or {}).get("toolCalls") or []
                if call["function"]["name"] == "execute_command"]
    report["commands"] = commands
    report["compileTools"] = [k for k, _ in second]
    proof = any(name == "execute_command" and "exit code: 0" in body and
                re.search(r"(?m)^Hello PaiCLI\s*$", body) for name, body in second)
    compiled = list((terminal.work / "demo").rglob("Hello.class"))
    if not proof or not compiled or not any(re.search(r"\bjava\s", cmd) for cmd in commands):
        raise RuntimeError("PaiCLI 的命令工具结果缺少退出码 0 或程序输出 Hello PaiCLI")
    report["programOutput"] = "Hello PaiCLI"
    if "ctrl+o to expand" in terminal.text().lower():
        terminal.write("\x0f")
    terminal.capture("compile")
    terminal.enter("/exit")
    exit_file = stamp
    terminal.wait(lambda: exit_file.is_file() and exit_file.read_text().strip() != "", 20, "PaiCLI 返回 shell")
    report["javaExit"] = int(exit_file.read_text())
    if report["javaExit"] != 0:
        raise RuntimeError("PaiCLI 异常退出")
