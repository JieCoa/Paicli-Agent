import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from datetime import datetime

from chapter import ARTICLE, NAMES, execute, replace_images, slots
from terminal import Terminal, atomic


def run(root, output, live, xterm):
    original = (root / ARTICLE).read_bytes()
    slots(original)
    report = {"chapter": 1, "status": "running", "workspace": str(root), "run": output.name,
              "started": datetime.now().astimezone().isoformat(), "article": str(ARTICLE)}
    try:
        with tempfile.TemporaryDirectory(prefix="paiwarp-ch01-") as folder:
            work = Path(folder)
            shutil.copytree(root / "src", work / "src")
            shutil.copy2(root / "pom.xml", work / "pom.xml")
            source = work / "demo/src/main/java/com/example/Hello.java"
            source.parent.mkdir(parents=True)
            shutil.copyfile(root / "cases/chapter-01/Hello.java", source)
            with tempfile.TemporaryDirectory(prefix="paiwarp-java-") as private_home:
                home = Path(private_home)
                env = {k: os.environ[k] for k in ("PATH","HOME","JAVA_HOME","TMPDIR","LANG","USER","DEEPSEEK_API_KEY") if k in os.environ}
                # Pass only this provider's settings to the actual case process.
                for line in (root / ".env").read_text().splitlines() if (root / ".env").exists() else []:
                    key, _, value = line.partition("=")
                    if key in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL"):
                        env.setdefault(key, value.strip().strip("\"'"))
                env.update(BASH_SILENCE_DEPRECATION_WARNING="1", TERM="xterm-256color", LANG="en_US.UTF-8", PS1="paiwarp $ ", HISTFILE="/dev/null",
                           PAIWARP_SESSION_HOME=str(home), PROMPT_COMMAND='echo $? > .paiwarp-last-status')
                report["tools"] = {n: shutil.which(n) for n in ["mvn","java","ffmpeg"]}
                report["revision"] = subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"], text=True).strip()
                with Terminal(work, output, live, xterm, env) as terminal:
                    try:
                        execute(terminal, home, source, report)
                    except Exception:
                        terminal.page.screenshot(path=str(output / "failure.png"))
                        raise
            # Only retain the known fixture change and tool outcomes, never the model's private history.
            report["modifiedSource"] = source.read_text()
        recording = next(output.glob("*.webm"))
        subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-i",str(recording),"-c:v","libx264",
                        "-pix_fmt","yuv420p","-movflags","+faststart",str(output/"session.mp4")], check=True, timeout=150)
        duration = subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                           "-of","default=nk=1:nw=1",str(output/"session.mp4")], text=True)
        if float(duration) <= 1 or not all((output/(n+".png")).stat().st_size > 1000 for n in NAMES):
            raise RuntimeError("截图或视频验证失败")
        recording.unlink()
        report["videoSeconds"] = float(duration)
        replace_images(root, original, output, report)
        report["status"] = "passed"
    except Exception as e:
        report.update(status="failed", error=f"{type(e).__name__}: {e}")
    finally:
        report["ended"] = datetime.now().astimezone().isoformat()
        atomic(output / "result.json", json.dumps(report, ensure_ascii=False, indent=2).encode())
        atomic(live / "state.json", json.dumps({"phase":report.get("error","已替换截图并保存录屏"),"status":report["status"],
              "run":output.name}, ensure_ascii=False).encode())
        print(json.dumps({"status":report["status"], "result":str(output/"result.json"),"error":report.get("error")},ensure_ascii=False),flush=True)
    return report["status"] == "passed"


if __name__ == "__main__":
    root, output, live, xterm = map(Path, sys.argv[1:])
    def cancel(*args):
        raise RuntimeError("本次运行已取消")
    signal.signal(signal.SIGTERM, cancel)
    with (root / ".paicli/paiwarp.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        sys.exit(0 if run(root, output, live, xterm) else 1)
