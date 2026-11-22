#!/usr/bin/env python3
"""ทดสอบตัวเติม H.264 (🎞 เพลงเก่า AV1 → ภาพ H.264 ให้เปิดได้ทุกเครื่อง) บนคลังจำลอง TEST*
ไม่ยิง YouTube จริง: แทน YoutubeDL ด้วยตัวปลอมที่คัดลอกคลิป H.264 ที่สร้างไว้ (คลิปจิ๋ว 2 วิ)

    .venv/bin/python scripts/test_h264_fill.py
"""
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="kara-h264test-"))
os.environ.update({"KARA_YT_COOKIES": "none", "KARA_STUDIO_PIN": "0000", "KARA_WARM": "off",
                   "KARA_SONGS_DIR": str(TMP / "songs" / "yt"), "KARA_SEG_DIR": str(TMP / "seg"),
                   "KARA_LYRICS_IN": str(TMP / "lyrics-in"), "KARA_FA_CACHE": str(TMP / "fa")})
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import server as K  # noqa: E402

K.SONGS = TMP / "songs"
K.DL_DIR = K.SONGS / "yt"
K.THUMB_CACHE = K.SONGS / ".thumbs"
K.LYRICS_IN = TMP / "lyrics-in"
K.SEG_CACHE = TMP / "seg"
K.STUDIO_FILE = TMP / "studio.json"
K.ROOMS_FILE = TMP / "rooms.json"
K.HISTORY_FILE = TMP / "history.json"
K.TV_FILE = TMP / "tv.json"
K.TV_DIR = TMP / "tvdir"
K.COMBOS_FILE = TMP / "combos.json"
K.H264_FILE = TMP / "h264.json"
K._extra.clear()
K._rooms_on = False
for p in (K.DL_DIR, K.THUMB_CACHE, K.LYRICS_IN, K.SEG_CACHE):
    p.mkdir(parents=True, exist_ok=True)

FF = K.FFMPEG or "ffmpeg"
CLIPS = TMP / "clips"
CLIPS.mkdir()


def make(out: Path, vcodec: list[str], h: int, sec: float = 2.0, audio: bool = True) -> None:
    args = [FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size={h * 16 // 9 // 2 * 2}x{h}:rate=10:duration={sec}"]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={sec}", "-c:a", "aac", "-b:a", "48k"]
    args += [*vcodec, "-pix_fmt", "yuv420p", "-shortest", str(out)]
    subprocess.run(args, check=True)


AV1 = ["-c:v", "libsvtav1", "-preset", "12"]
H264 = ["-c:v", "libx264", "-preset", "ultrafast"]
make(CLIPS / "h264_720.mp4", H264, 720, audio=False)       # สิ่งที่ "YouTube" ให้มา (ภาพล้วน)
make(CLIPS / "h264_360.mp4", H264, 360, audio=False)
make(CLIPS / "h264_long.mp4", H264, 720, sec=5, audio=False)


def song(vid: str, vcodec: list[str], h: int) -> Path:
    d = K.DL_DIR / vid
    d.mkdir(parents=True, exist_ok=True)
    make(d / "video.mp4", vcodec, h)
    subprocess.run([FF, "-v", "error", "-y", "-i", str(d / "video.mp4"), "-vn", "-c:a", "copy", str(d / "audio.m4a")],
                   check=True)
    return d


# ---- YouTube ปลอม --------------------------------------------------------------
FAKE: dict[str, str] = {}      # videoId -> ชื่อคลิปใน CLIPS / "noavc" / "bot"
CALLS: list[tuple[str, str]] = []


class FakeYDL:
    def __init__(self, opts):
        self.o = opts

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def download(self, urls):
        vid = urls[0].rsplit("=", 1)[1]
        CALLS.append((vid, self.o["format"]))
        what = FAKE.get(vid, "h264_720.mp4")
        if what == "noavc":
            raise RuntimeError("ERROR: [youtube] x: Requested format is not available")
        if what == "bot":
            raise RuntimeError("Sign in to confirm you're not a bot")
        shutil.copy(CLIPS / what, self.o["outtmpl"].replace("%(ext)s", "mp4"))


K.YoutubeDL = FakeYDL

ok = bad = 0


def check(name: str, cond: bool, info: str = "") -> None:
    global ok, bad
    if cond:
        ok += 1
        print(f"  ✓ {name}")
    else:
        bad += 1
        print(f"  ✗ {name}  {info}")


def codec(f: Path) -> str:
    return (K._probe_video(f) or {}).get("codec", "?")


A = song("TESTav1aaaa", AV1, 720)        # AV1 → ต้องเปลี่ยน
B = song("TESTh264bbb", H264, 720)       # H.264 อยู่แล้ว → ไม่แตะ
C = song("TESTav1cccc", AV1, 720)        # อยู่บนจอ → รอเพลงจบ
D = song("TESTav1dddd", AV1, 720)        # YouTube ไม่มี H.264 → ข้ามถาวร
E = song("TESTav1eeee", AV1, 720)        # H.264 ที่มีความละเอียดต่ำกว่า → ข้าม
F = song("TESTav1ffff", AV1, 720)        # ความยาวไม่ตรง → ข้าม
FAKE.update({"TESTav1dddd": "noavc", "TESTav1eeee": "h264_360.mp4", "TESTav1ffff": "h264_long.mp4"})
K._dir_cache.clear()
K._dir_scan_at = 0.0

print("[1] อ่าน codec + สแกนคลัง")
check("probe อ่าน codec ได้", codec(A / "video.mp4") == "av1" and codec(B / "video.mp4") == "h264")
sc = K._h264_scan(["TESTav1cccc"])
check("todo = เพลงที่ไม่ใช่ H.264 เท่านั้น, ตาม order ก่อน",
      sc["todo"][0] == "TESTav1cccc" and set(sc["todo"]) == {"TESTav1aaaa", "TESTav1cccc", "TESTav1dddd",
                                                             "TESTav1eeee", "TESTav1ffff"}, str(sc))
check("นับ total/h264 ถูก", sc["total"] == 6 and sc["h264"] == 1, str(sc))
K._probe_video, real_probe = (lambda f: (_ for _ in ()).throw(AssertionError("probe ซ้ำ"))), K._probe_video
try:
    K._h264_scan([])
    check("แคช codec: สแกนรอบสองไม่ ffprobe ซ้ำ", True)
except AssertionError:
    check("แคช codec: สแกนรอบสองไม่ ffprobe ซ้ำ", False)
K._probe_video = real_probe

print("[2] เปลี่ยน AV1 → H.264 (ไม่อยู่บนจอ)")
sz_audio = (A / "audio.m4a").stat().st_size
code, msg = K._revideo_run("TESTav1aaaa", A, True)
check("รหัส ok", code == "ok", f"{code} {msg}")
check("video.mp4 เป็น H.264 แล้ว", codec(A / "video.mp4") == "h264")
check("ยังมีแทร็กเสียง", K._has_audio_stream(A / "video.mp4"))
check("audio.m4a ไม่ถูกแตะ", (A / "audio.m4a").stat().st_size == sz_audio)
check("ขอ avc1 เพดาน 720p", CALLS[-1][1] == "bv*[vcodec^=avc1][height<=720]", CALLS[-1][1])
check("ไม่มีเศษ _revideo ค้าง", not (A / "_revideo").exists())

print("[3] เพลงอยู่บนจอ → เก็บไว้เปลี่ยนตอนจบ")
K.room.current = {"videoId": "TESTav1cccc", "source": "yt"}
code, msg = K._revideo_run("TESTav1cccc", C, True)
check("รหัส wait + ไฟล์เดิมยังเป็น AV1", code == "wait" and codec(C / "video.mp4") == "av1", f"{code} {msg}")
check("สแกนรอบถัดไปไม่โหลดซ้ำ", "TESTav1cccc" not in K._h264_scan([])["todo"])
K._revideo_apply()
check("ยังอยู่บนจอ = ยังไม่สลับ", codec(C / "video.mp4") == "av1")
K.room.current = None
K._revideo_apply()
check("เพลงจบแล้วสลับเป็น H.264", codec(C / "video.mp4") == "h264")

print("[4] กรณีที่ต้องข้าม")
check("YouTube ไม่มี H.264 → noavc", K._revideo_run("TESTav1dddd", D, True)[0] == "noavc")
check("H.264 ต่ำกว่าเดิม → worse (ไม่ลดความชัด)", K._revideo_run("TESTav1eeee", E, True)[0] == "worse")
check("ยาวไม่เท่าเดิม → dur (กันซับเพี้ยน)", K._revideo_run("TESTav1ffff", F, True)[0] == "dur")
check("ไฟล์เดิมยังเป็น AV1 ครบ", all(codec(x / "video.mp4") == "av1" for x in (D, E, F)))
K._revideo_busy.add("TESTav1dddd")
check("กำลังโหลดเพลงเดียวกันอยู่ → busy", K._revideo_run("TESTav1dddd", D, True)[0] == "busy")
K._revideo_busy.discard("TESTav1dddd")

print("[5] ปุ่ม 🎞 ใน Studio ยังคืนข้อความเหมือนเดิม")
m = K._revideo("TESTh264bbb", B)
check("ข้อความ (ไม่ใช่ tuple) + กติกาเดิม: ไม่ชัดกว่า = ไม่เปลี่ยน", isinstance(m, str) and "ไม่ได้ชัดกว่า" in m, m)

print("[6] ตัวเติมเดินเองทั้งคลัง (งานเบื้องหลัง)")
G = song("TESTav1gggg", AV1, 720)
H = song("TESTav1hhhh", AV1, 720)
FAKE["TESTav1hhhh"] = "bot"
K._dir_scan_at = 0.0
K._h264.update({"codec": {}, "skip": {}, "fail": {}})
slept: list[float] = []
real_sleep = asyncio.sleep


async def fast_sleep(t):
    slept.append(t)
    if t == K.H264_BOT_WAIT:                # โดนบล็อก → "พัก 1 ชม." แล้ว YouTube หายบล็อก
        FAKE["TESTav1hhhh"] = "h264_720.mp4"
    if t == K.H264_IDLE_WAIT:
        raise asyncio.CancelledError
    await real_sleep(0)


async def run_worker():
    K.asyncio.sleep = fast_sleep
    try:
        await K._h264_worker()
    except asyncio.CancelledError:
        pass
    finally:
        K.asyncio.sleep = real_sleep


asyncio.run(asyncio.wait_for(run_worker(), 120))
check("เพลง AV1 ที่เหลือกลายเป็น H.264", codec(G / "video.mp4") == "h264" and codec(H / "video.mp4") == "h264")
check("โดนบล็อกบอท → พัก 1 ชม. แล้วลองใหม่ได้", K.H264_BOT_WAIT in slept)
check("พักระหว่างเพลง", slept.count(K.H264_GAP) >= 2, str(slept))
check("ข้ามถาวร noavc/worse/dur", K._h264["skip"] == {"TESTav1dddd": "noavc", "TESTav1eeee": "worse",
                                                    "TESTav1ffff": "dur"}, str(K._h264["skip"]))
check("เซฟสถานะลงไฟล์", K.H264_FILE.is_file())
K._h264.update({"codec": {}, "skip": {}, "fail": {}})
K._h264_load()
check("โหลดสถานะกลับได้", K._h264["skip"].get("TESTav1dddd") == "noavc")

print("[7] รอเพลงใหม่ของแขกก่อน")
K._dl_state["TESTnewzzzz"] = {"status": "downloading", "error": ""}
check("มีเพลงกำลังโหลด → busy", K._h264_busy())
K._dl_state.pop("TESTnewzzzz")
check("ไม่มีแล้ว → ไม่ busy", not K._h264_busy())

print("[8] localUrl มีเลขรุ่นไฟล์ (กันแคชคลิปเก่า)")
it = {"source": "yt", "videoId": "TESTav1aaaa"}
K._dl_fields(it)
check("localUrl = /song/<id>/video.mp4?v=<mtime>",
      it.get("localUrl") == f"/song/TESTav1aaaa/video.mp4?v={int((A / 'video.mp4').stat().st_mtime)}", it.get("localUrl"))

print("[9] scripts/h264_fill.py — รันแยกจากเซิร์ฟเวอร์")
import http.server  # noqa: E402
import threading  # noqa: E402

ONSCREEN = {"onScreen": ["TESTav1jjjj"], "queue": ["TESTav1kkkk"], "dlBusy": False}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = json.dumps(ONSCREEN).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


import json  # noqa: E402

srv = http.server.HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
sys.argv = ["h264_fill.py", "--gap", "0", "--port", str(srv.server_address[1])]
import h264_fill as HF  # noqa: E402

J = song("TESTav1jjjj", AV1, 720)        # อยู่บนจอของเซิร์ฟเวอร์จริง
L = song("TESTav1kkkk", AV1, 720)        # อยู่ในคิว → ต้องทำก่อน
CALLS.clear()
K._dir_scan_at = 0.0
orig_sleep = HF.time.sleep


def hf_sleep(t):
    ONSCREEN["onScreen"] = []           # เพลงบนจอจบ
    orig_sleep(0)


HF.time.sleep = hf_sleep
rc = HF.main()
HF.time.sleep = orig_sleep
check("จบด้วย exit 0", rc == 0)
check("เพลงในคิวของเซิร์ฟเวอร์ทำก่อน", CALLS and CALLS[0][0] == "TESTav1kkkk", str(CALLS))
check("เพลงบนจอรอจนจบแล้วค่อยเปลี่ยน → H.264 ทั้งคู่",
      codec(J / "video.mp4") == "h264" and codec(L / "video.mp4") == "h264")
check("ไม่มี _revideo.ready ค้าง", not (J / K.REVIDEO_READY).exists())
srv.shutdown()
r = subprocess.run([sys.executable, "-c", f"""
import fcntl,sys
fd=open({str(K.H264_FILE.with_suffix('.lock'))!r},'a+')
try: fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB); print('got')
except OSError: print('busy')"""], capture_output=True, text=True)
check("ล็อกข้ามโปรเซส: อีกโปรเซสเอาล็อกไม่ได้ระหว่างตัวนี้ถืออยู่", r.stdout.strip() == "busy", r.stdout + r.stderr)

shutil.rmtree(TMP, ignore_errors=True)
print(f"\nผล: ผ่าน {ok}/{ok + bad} ข้อ")
sys.exit(1 if bad else 0)
