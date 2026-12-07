"""A tiny Chrome DevTools Protocol client over --remote-debugging-pipe.

Enough to open a page, press keys, type, screenshot and evaluate JS. No
websockets: Chromium gets two extra fds (3 = commands in, 4 = events out) and
each message is one JSON object followed by a NUL byte.

The pipes are wired by `sh -c 'exec … 3<&N 4>&M'` with pass_fds: doing it with
preexec_fn races with subprocess closing the fds.
"""
import base64
import json
import os
import subprocess

CHROME = os.environ.get("BLOCKS_CHROME", "chromium")


class Browser:
    def __init__(self, width=1120, height=900):
        cmd_r, cmd_w = os.pipe()
        out_r, out_w = os.pipe()
        argv = " ".join([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu",
                         "--hide-scrollbars", "--force-device-scale-factor=1",
                         f"--window-size={width},{height}", "--remote-debugging-pipe",
                         "--mute-audio", "about:blank"])
        self.proc = subprocess.Popen(
            ["sh", "-c", f"exec {argv} 3<&{cmd_r} 4>&{out_w}"], pass_fds=(cmd_r, out_w),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(cmd_r)
        os.close(out_w)
        self.out_fd = out_r
        self.cmd = os.fdopen(cmd_w, "wb", 0)
        self.buffer = b""
        self.rid = 0
        target = self.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.session = self.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        self.call("Page.enable", session=True)
        self.resize(width, height)

    # -- transport -------------------------------------------------------
    def call(self, method, params=None, session=False):
        self.rid += 1
        message = {"id": self.rid, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = self.session
        self.cmd.write(json.dumps(message).encode() + b"\x00")
        while True:
            while b"\x00" not in self.buffer:
                chunk = os.read(self.out_fd, 65536)
                if not chunk:
                    raise RuntimeError("devtools pipe closed")
                self.buffer += chunk
            raw, self.buffer = self.buffer.split(b"\x00", 1)
            reply = json.loads(raw)
            if reply.get("id") == self.rid:
                if "error" in reply:
                    raise RuntimeError(reply["error"].get("message", "devtools error"))
                return reply.get("result", {})

    # -- page ------------------------------------------------------------
    def resize(self, width, height):
        self.call("Emulation.setDeviceMetricsOverride",
                  {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False}, session=True)

    def navigate(self, url):
        self.call("Page.navigate", {"url": url}, session=True)

    def screenshot(self):
        return base64.b64decode(self.call("Page.captureScreenshot", {"format": "png"}, session=True)["data"])

    def key(self, key, code, vk, text=None):
        base = {"key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk}
        self.call("Input.dispatchKeyEvent", {**base, "type": "keyDown"}, session=True)
        if text:
            self.call("Input.dispatchKeyEvent", {**base, "type": "char", "text": text}, session=True)
        self.call("Input.dispatchKeyEvent", {**base, "type": "keyUp"}, session=True)

    def type_text(self, text):
        self.call("Input.insertText", {"text": text}, session=True)

    def js(self, expression):
        result = self.call("Runtime.evaluate", {"expression": expression, "returnByValue": True,
                                                "awaitPromise": True}, session=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"].get("text", "js error"))
        return (result.get("result") or {}).get("value")

    def wait(self, expression, timeout=12, label=None):
        import time
        end = time.time() + timeout
        while time.time() < end:
            try:
                if self.js(f"!!({expression})"):
                    return True
            except RuntimeError:
                pass
            time.sleep(0.15)
        raise RuntimeError(f"timed out waiting for {label or expression}")

    def close(self):
        try:
            self.proc.kill()
        except Exception:                                          # noqa: BLE001
            pass
