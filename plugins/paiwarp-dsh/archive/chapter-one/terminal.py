"""One local PTY, a live xterm viewport and a continuous recording of that viewport."""
import codecs
import errno
import fcntl
import json
import os
import pty
import select
import signal
import struct
import sys
import termios
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

COLS, ROWS = 100, 31
PORTABLE = Path(__file__).resolve().parent


def atomic(path, data):
    temp = path.with_name("." + path.name + ".part")
    temp.write_bytes(data)
    os.replace(temp, path)


class Terminal:
    def __init__(self, work, output, live, xterm, env):
        self.work, self.output, self.live = work, output, live
        self.xterm, self.env = xterm, env
        self.decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self.fd = self.pid = self.play = self.browser = self.context = None
        self.next_frame = 0
        self.paused = False
        self.turn = 0
        self.expected = self.agent_input = None
        self.phase = "准备本机终端"

    def __enter__(self):
        try:
            self.play = sync_playwright().start()
            self.browser = self.play.chromium.launch()
            self.context = self.browser.new_context(viewport={"width": 1160, "height": 794},
                    record_video_dir=str(self.output), record_video_size={"width": 1160, "height": 794})
            self.page = self.context.new_page()
            self.video = self.page.video
            self.page.goto((PORTABLE / "terminal.html").as_uri())
            self.page.add_style_tag(path=str(self.xterm / "css/xterm.css"))
            self.page.add_script_tag(path=str(self.xterm / "lib/xterm.js"))
            self.page.evaluate("""([cols,rows]) => {
                window.term = new Terminal({cols,rows,minimumContrastRatio:7,fontSize:18,lineHeight:1.12,
                    fontFamily:'Menlo, PingFang SC, monospace', scrollback:1500,
                    theme:{background:'#14171c',foreground:'#e4e9f1',cursor:'#95beff'}});
                term.open(document.querySelector('#term')); window.replies = [];
                term.onData(data=>replies.push(data));
            }""", [COLS, ROWS])
            self.pid, self.fd = pty.fork()
            if self.pid == 0:
                try:
                    os.chdir(self.work)
                    os.execve("/bin/bash", ["bash", "--noprofile", "--norc", "-i"], self.env)
                finally:
                    os._exit(127)
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
            return self
        except BaseException:
            self.close()
            raise

    def text(self):
        return self.page.evaluate(r"""() => {const b=term.buffer.active; return Array.from(
            {length:term.rows},(_,i)=>b.getLine(b.viewportY+i)?.translateToString(true)||'').join('\n')}""")

    def pump(self):
        if select.select([self.fd], [], [], 0.04)[0]:
            try:
                data = os.read(self.fd, 65536)
            except OSError as e:
                if e.errno != errno.EIO:
                    raise
                data = b""
            if not data:
                raise RuntimeError("本机终端已退出")
            self.page.evaluate("s=>new Promise(done=>term.write(s,done))", self.decoder.decode(data))
            for reply in self.page.evaluate("()=>replies.splice(0)"):
                self.write(reply)
        if time.monotonic() >= self.next_frame:
            self.next_frame = time.monotonic() + 0.8
            atomic(self.live / "frame.jpg", self.page.screenshot(type="jpeg", quality=78))
            atomic(self.live / "state.json", json.dumps({"phase": self.phase, "paused": self.paused,
                  "run": self.output.name}, ensure_ascii=False).encode())
        # Only the desktop human-command handler can write input to this pipe.
        if select.select([0], [], [], 0)[0]:
            line = sys.stdin.readline()
            if not line:
                raise RuntimeError("桌面宿主连接已关闭")
            cmd = json.loads(line)
            if cmd["action"] == "send" and cmd.get("turn") == self.turn and cmd.get("text") == self.expected:
                self.agent_input = cmd["text"]
            if cmd["action"] == "stop":
                raise RuntimeError("用户停止了本次运行")
            if cmd["action"] in ("pause", "resume"):
                self.paused = cmd["action"] == "pause"
            if self.paused and cmd["action"] == "key":
                self.write(cmd["data"])

    def wait(self, predicate, seconds, what):
        deadline = time.monotonic() + seconds
        while True:
            start = time.monotonic()
            self.pump()
            if self.paused:
                deadline += time.monotonic() - start
                continue
            if predicate():
                return
            if time.monotonic() >= deadline:
                raise TimeoutError("等待超时：" + what)

    def settle(self, seconds=0.8):
        until = time.monotonic() + seconds
        self.wait(lambda: time.monotonic() >= until, seconds + 4, "终端重绘")

    def write(self, text):
        data = memoryview(text.encode())
        while data:
            data = data[os.write(self.fd, data):]

    def enter(self, expected):
        # Deliver only the line sent by the outer Agent for this exact screen and step.
        self.turn += 1
        self.expected, self.agent_input = expected, None
        print(json.dumps({"kind":"input","turn":self.turn,"expected":expected,
              "screen":self.text()[-3200:],"phase":self.phase},ensure_ascii=False),flush=True)
        self.wait(lambda: self.agent_input is not None, 180, "Harness Agent 输入下一行")
        text = self.agent_input
        self.expected = self.agent_input = None
        for start in range(0, len(text), 5):
            self.wait(lambda: True, 5, "等待键盘")
            self.write(text[start:start + 5])
        self.write("\r")

    def capture(self, name):
        self.settle()
        self.page.screenshot(path=str(self.output / (name + ".png")))

    def close(self):
        try:
            if self.fd is not None:
                # The shell and its foreground job may have separate process groups.
                foreground = os.tcgetpgrp(self.fd)
                for group in {foreground, self.pid}:
                    if group > 1:
                        try:
                            os.killpg(group, signal.SIGHUP)
                        except ProcessLookupError:
                            pass
                os.close(self.fd)
                os.waitpid(self.pid, 0)
        finally:
            try:
                if self.context:
                    self.context.close()
            finally:
                try:
                    if self.browser:
                        self.browser.close()
                finally:
                    if self.play:
                        self.play.stop()

    def __exit__(self, *exc):
        self.close()
