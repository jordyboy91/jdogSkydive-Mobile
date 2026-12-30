"""Windows host for Skydive Mobile: LAN H.264 viewing and opt-in mouse control."""
from __future__ import annotations
import argparse, asyncio, ipaddress, json, os, shutil, subprocess, sys, time, urllib.parse, struct
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aiohttp import web
from pairing import Auth, Devices
from lan import server_identity
import qrcode

APP = "Skydive Mobile Windows Host"
STATE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SkydiveMobile"
VIDEO_HEADER = struct.Struct(">IIB")
MAX_FRAME = 12_000_000

def private_ipv4(value):
    try:
        ip = ipaddress.ip_address(value)
        return isinstance(ip, ipaddress.IPv4Address) and any(
            ip in network for network in (
                ipaddress.IPv4Network("10.0.0.0/8"),
                ipaddress.IPv4Network("172.16.0.0/12"),
                ipaddress.IPv4Network("192.168.0.0/16"),
            )
        )
    except ValueError:
        return False

def windows_locked():
    if os.name != "nt":
        return True
    import ctypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.OpenInputDesktop.restype = ctypes.c_void_p
    user32.OpenInputDesktop.argtypes = [ctypes.c_uint, ctypes.c_bool, ctypes.c_uint]
    desktop = user32.OpenInputDesktop(0, False, 0x0001)
    if not desktop:
        return True
    user32.CloseDesktop.argtypes = [ctypes.c_void_p]
    user32.CloseDesktop.restype = ctypes.c_bool
    user32.CloseDesktop(desktop)
    return False

class H264Capture:
    """Read Annex-B H.264 access units separated by x264 AUD NAL units."""
    def __init__(self, width, fps):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("FFmpeg not found. Install FFmpeg and add ffmpeg.exe to PATH.")
        self.command = [
            ffmpeg, "-hide_banner", "-loglevel", "error",
            "-f", "gdigrab", "-framerate", str(fps), "-draw_mouse", "1",
            "-i", "desktop", "-an", "-vf", f"scale='min({width},iw)':-2",
            "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
            "-pix_fmt", "yuv420p", "-g", str(fps * 2), "-keyint_min", str(fps * 2),
            "-x264-params", "aud=1:repeat-headers=1", "-f", "h264", "pipe:1",
        ]
        self.process = None
        self.buffer = bytearray()

    @staticmethod
    def starts(data):
        found, i = [], 0
        while i < len(data) - 3:
            if data[i:i+4] == b"\x00\x00\x00\x01":
                found.append((i, 4)); i += 4
            elif data[i:i+3] == b"\x00\x00\x01":
                found.append((i, 3)); i += 3
            else:
                i += 1
        return found

    async def start(self):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.process = await asyncio.create_subprocess_exec(
            *self.command, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, creationflags=flags)

    @classmethod
    def strip_aud(cls, data):
        """The Android MediaCodec path expects SPS/PPS first, not an AUD NAL."""
        starts = cls.starts(data)
        if len(starts) >= 2:
            pos, prefix = starts[0]
            nal = pos + prefix
            if nal < len(data) and (data[nal] & 0x1f) == 9:
                return data[starts[1][0]:]
        return data

    async def next_access_unit(self):
        while True:
            boundaries = []
            for pos, prefix in self.starts(self.buffer):
                nal = pos + prefix
                if nal < len(self.buffer) and (self.buffer[nal] & 0x1f) == 9:
                    boundaries.append(pos)
            if len(boundaries) >= 2:
                end = boundaries[1]
                unit = bytes(self.buffer[boundaries[0]:end])
                del self.buffer[:end]
                key = any((unit[p+n] & 0x1f) == 5 for p, n in self.starts(unit) if p+n < len(unit))
                return unit, key
            chunk = await self.process.stdout.read(65536)
            if not chunk:
                code = await self.process.wait()
                raise RuntimeError(f"FFmpeg capture exited ({code}); check display permissions.")
            self.buffer.extend(chunk)
            if len(self.buffer) > MAX_FRAME * 2:
                self.buffer.clear()
                raise RuntimeError("H.264 capture buffer exceeded its safety limit.")

    async def close(self):
        if self.process and self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), 2)
            except TimeoutError:
                self.process.kill()
                await self.process.wait()

class ViewerSession:
    def __init__(self, host, ws):
        self.host, self.ws = host, ws
        self.finished = asyncio.Event()
        self.pong = time.monotonic()
        self.beacon, self.sequence, self.acked = 0, 0, 0
        self.beacons = {}
        self.last_click_beacon, self.last_motion = 0, 0.0
        self.dragging = False
        self.drag_until = 0.0
        self.capture = None

    def fresh(self, beacon):
        return type(beacon) is int and beacon in self.beacons and time.monotonic()-self.beacons[beacon] < .35

    async def send(self, **payload):
        if not self.ws.closed:
            await self.ws.send_str(json.dumps(payload, separators=(",", ":")))

    def release_mouse(self):
        if self.dragging:
            try:
                import pyautogui
                pyautogui.mouseUp()
            except Exception:
                pass
            self.dragging = False

    async def receive(self, raw):
        if len(raw) > 256 or self.finished.is_set():
            return
        try:
            msg = json.loads(raw)
        except (ValueError, RecursionError):
            return
        if not isinstance(msg, dict):
            return
        kind, beacon = msg.get("type"), msg.get("beacon")
        if kind == "close":
            self.finished.set()
        elif kind == "pong" and self.fresh(beacon):
            self.pong = time.monotonic()
        elif kind in ("pointer", "click"):
            await self.pointer(msg, beacon)

    async def pointer(self, msg, beacon):
        if (not self.host.enable_control or windows_locked() or not self.fresh(beacon)
                or self.sequence == 0 or self.acked == 0):
            if msg.get("action") == "up":
                self.release_mouse()
            return
        action = "click" if msg.get("type") == "click" else msg.get("action")
        if action == "cancel":
            self.release_mouse()
            return
        if action not in ("move", "click", "down", "drag", "up"):
            return
        x, y = msg.get("x"), msg.get("y")
        if not all(type(v) in (int, float) and 0 <= v <= 1 for v in (x, y)):
            if action == "up": self.release_mouse()
            return
        if action in ("click", "down") and beacon <= self.last_click_beacon:
            return
        if action in ("move", "drag") and time.monotonic()-self.last_motion < .01:
            return
        if action in ("click", "down"): self.last_click_beacon = beacon
        if action in ("move", "drag"): self.last_motion = time.monotonic()
        import pyautogui
        width, height = pyautogui.size()
        px, py = round(x*(width-1)), round(y*(height-1))
        if action == "move":
            pyautogui.moveTo(px, py, _pause=False)
        elif action == "click":
            pyautogui.click(px, py)
        elif action == "down":
            if self.dragging:
                return
            pyautogui.moveTo(px, py, _pause=False)
            pyautogui.mouseDown()
            self.dragging = True
            self.drag_until = time.monotonic() + 0.55
        elif action == "drag" and self.dragging:
            if time.monotonic() >= self.drag_until:
                self.release_mouse()
                return
            pyautogui.moveTo(px, py, _pause=False)
            self.drag_until = time.monotonic() + 0.55
        elif action == "up":
            self.release_mouse()

    async def video_loop(self):
        self.capture = H264Capture(self.host.width, self.host.fps)
        await self.capture.start()
        recovering, last_key = False, 0.0
        while not self.finished.is_set():
            frame, keyframe = await self.capture.next_access_unit()
            frame = H264Capture.strip_aud(frame)
            if not frame:
                continue
            if self.sequence-self.acked >= 4:
                recovering = True
                continue
            if recovering and not keyframe:
                if time.monotonic()-last_key > .2:
                    last_key = time.monotonic()
                continue
            recovering = False
            self.sequence += 1
            pts = int((time.monotonic()-self.host.started)*90000) & 0xffffffff
            await self.ws.send_bytes(VIDEO_HEADER.pack(self.sequence, pts, int(keyframe))+frame)

    async def monitor(self):
        try:
            while not self.finished.is_set():
                if windows_locked() or time.monotonic()-self.pong >= 5:
                    break
                now = time.monotonic()
                if self.dragging and now >= self.drag_until:
                    self.release_mouse()
                self.beacon += 1
                self.beacons[self.beacon] = now
                self.beacons = {k:v for k,v in self.beacons.items() if now-v < 5}
                # The first Windows build intentionally advertises no audio bridge.
                await self.send(type="tick", beacon=self.beacon, mode="off", press=0,
                                peak=0, count=0, skydive=False, mic="off",
                                clicks=self.host.enable_control, pointer=self.host.enable_control)
                await asyncio.sleep(.12)
        finally:
            self.finished.set()

    async def listen(self):
        async for msg in self.ws:
            if msg.type == web.WSMsgType.TEXT:
                if msg.data.startswith("ack:") and msg.data[4:].isdigit():
                    seq = int(msg.data[4:])
                    if self.acked < seq <= self.sequence: self.acked = seq
                else:
                    await self.receive(msg.data)
            elif msg.type != web.WSMsgType.BINARY:
                break
        self.finished.set()

    async def run(self):
        tasks = [asyncio.create_task(coro) for coro in
                 (self.video_loop(), self.monitor(), self.listen(), self.finished.wait())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done: task.result()
        finally:
            self.finished.set()
            self.release_mouse()
            for task in tasks: task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if self.capture: await self.capture.close()
            if not self.ws.closed: await self.ws.close()

class WindowsHost:
    def __init__(self, origin, args):
        self.origin, self.args = origin, args
        self.width, self.fps = args.width, args.fps
        self.enable_control = args.enable_control
        self.started = time.monotonic()
        self.auth = Auth(Devices(args.state_dir))
        self.session = None

    async def socket(self, request):
        if request.headers.get("Origin") != self.origin or request.host != urllib.parse.urlsplit(self.origin).netloc:
            raise web.HTTPForbidden()
        if windows_locked() or self.session is not None:
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(max_msg_size=2048, compress=False, timeout=1)
        await ws.prepare(request)
        proof = await self.auth.verify(ws)
        if proof is None or windows_locked() or self.session is not None:
            await ws.close(code=1008)
            return ws
        pub, method = proof
        self.auth.commit(pub, method)
        session = ViewerSession(self, ws)
        self.session = session
        await ws.send_json({"type":"ready"})
        try:
            await session.run()
        except Exception as exc:
            print(f"Viewer session ended: {type(exc).__name__}", file=sys.stderr)
        finally:
            if self.session is session: self.session = None
        return ws

def parse_args():
    p = argparse.ArgumentParser(description=APP)
    p.add_argument("--ip", required=True, help="Private LAN IPv4 address of this PC")
    p.add_argument("--port", type=int, default=8443)
    p.add_argument("--width", type=int, choices=(1280,1600,1920,2560), default=1920)
    p.add_argument("--fps", type=int, choices=(10,15,20,24,30), default=20)
    p.add_argument("--enable-control", action="store_true", help="Opt in to mouse control")
    p.add_argument("--state-dir", type=Path, default=STATE)
    args = p.parse_args()
    if not private_ipv4(args.ip): p.error("--ip must be a private LAN IPv4 address")
    if not 1024 <= args.port <= 65535: p.error("--port must be between 1024 and 65535")
    return args

async def main():
    args = parse_args()
    if os.name != "nt": raise RuntimeError("Run this host on Windows 10/11.")
    if windows_locked(): raise RuntimeError("Unlock Windows before starting the host.")
    if not shutil.which("ffmpeg"): raise RuntimeError("FFmpeg not found on PATH.")
    args.state_dir.mkdir(parents=True, exist_ok=True)
    try: os.chmod(args.state_dir, 0o700)
    except OSError: pass
    ctx, fingerprint = server_identity(args.ip, args.state_dir)
    origin = f"https://{args.ip}:{args.port}"
    host = WindowsHost(origin, args)
    @web.middleware
    async def headers(request, handler):
        response = await handler(request)
        response.headers.update({"Cache-Control":"no-store","Referrer-Policy":"no-referrer",
                                 "X-Content-Type-Options":"nosniff"})
        return response
    app = web.Application(middlewares=[headers], client_max_size=64*1024)
    async def health(request):
        return web.json_response({"app":APP,"version":1,"platform":"windows"})
    app.router.add_get("/", health)
    app.router.add_get("/stream", host.socket)
    runner = web.AppRunner(app, access_log=None, shutdown_timeout=2)
    await runner.setup()
    await web.TCPSite(runner, args.ip, args.port, ssl_context=ctx).start()
    url = f"{origin}/#{host.auth.token}.{fingerprint}"
    print(f"{APP} listening on {origin}")
    print(f"Pair within five minutes. Certificate SHA-256: {fingerprint}")
    print("Audio forwarding, Skydive shortcuts and remote lock-screen access are not implemented.")
    print("Mouse control: " + ("ENABLED" if args.enable_control else "view-only"))
    qr = qrcode.QRCode(border=2); qr.add_data(url); qr.make(); qr.print_ascii(invert=True)
    print(url)
    try:
        while True: await asyncio.sleep(.5)
    finally:
        if host.session: host.session.finished.set()
        await runner.cleanup()

if __name__ == "__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
