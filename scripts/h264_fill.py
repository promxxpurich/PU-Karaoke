#!/usr/bin/env python3
"""🎞 เติม H.264 ทั้งคลังให้เสร็จรวดเดียว (ไม่ต้องรอเซิร์ฟเวอร์) — เพลงเก่าที่เป็น AV1 โหลดภาพ H.264 จาก YouTube มาแทน
ใช้โค้ดเดียวกับงานเบื้องหลังในเซิร์ฟเวอร์ (_revideo_run / _h264_scan / .cache/h264.json) รันพร้อมเซิร์ฟเวอร์ได้:
  - ถามเซิร์ฟเวอร์ที่ /api/onscreen ว่าเพลงไหนอยู่บนจอ (ไม่เปลี่ยนไฟล์ระหว่างเล่น เก็บไว้เปลี่ยนตอนจบ)
    และหลบตอนแขกเพิ่งสั่งเพลงใหม่ · เซิร์ฟเวอร์ปิดอยู่ = ทำได้เลย
  - ถือล็อก .cache/h264.lock งานในเซิร์ฟเวอร์จะรอจนสคริปต์นี้จบ
  - หยุดกลางทางได้ (Ctrl+C / kill) รันใหม่ทำต่อจากเดิม

    .venv/bin/python scripts/h264_fill.py [--gap 30] [--port 8080]
ชื่อไฟล์ห้ามมีคำว่า server.py (stop.command ฆ่าโปรเซสที่มีคำนี้)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def arg(name: str, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


GAP = float(arg("--gap", 30))
PORT = int(arg("--port", 8080))
# ไม่อ่านคุกกี้ Chrome (ไม่เด้ง Keychain) — โหลดแบบไม่ล็อกอิน โดนบล็อกบอทก็พัก 1 ชม. แล้วลองต่อ
os.environ.setdefault("KARA_YT_COOKIES", "none")
os.environ.setdefault("KARA_WARM", "off")
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
import server as K  # noqa: E402

_live = {"up": False}


def live() -> dict | None:
    """สถานะเซิร์ฟเวอร์ที่รันอยู่ — None = ไม่รู้ (เซิร์ฟเวอร์รุ่นเก่า/ตอบแปลก) ต้องรอ"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/onscreen", timeout=5) as r:
            j = json.loads(r.read().decode())
        if not _live["up"]:
            log("เจอเซิร์ฟเวอร์ที่รันอยู่ — จะไม่เปลี่ยนไฟล์เพลงที่อยู่บนจอ")
        _live["up"] = True
        return j
    except urllib.error.HTTPError:
        return None
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
        _live["up"] = False
        return {"onScreen": [], "queue": [], "dlBusy": False}     # เซิร์ฟเวอร์ปิดอยู่
    except Exception:
        return None


def log(msg: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def on_screen(vid: str) -> bool:
    st = live()
    return True if st is None else vid in (st.get("onScreen") or [])


K._song_on_screen = on_screen        # _revideo_do / _revideo_apply ถามเซิร์ฟเวอร์จริงแทนห้องในโปรเซสนี้


def main() -> int:
    if not K._HAS_YTDLP:
        log("ไม่มี yt-dlp")
        return 2
    if not K._h264_lock():
        log("งานเติม H.264 ในเซิร์ฟเวอร์ (หรือสคริปต์อีกตัว) ทำอยู่แล้ว — ไม่ต้องรันซ้ำ")
        return 0
    K._h264_load()
    started, done, told = time.monotonic(), 0, False
    while True:
        st = live()
        if st is None:
            log("ถามเซิร์ฟเวอร์ไม่ได้ (รุ่นเก่า?) รอ 60 วิ")
            time.sleep(60)
            continue
        K._revideo_apply()                       # คลิปที่รอเพลงจบ
        if st.get("dlBusy"):
            time.sleep(20)                       # แขกเพิ่งสั่งเพลงใหม่ ให้โหลดก่อน
            continue
        K._dir_scan_at = 0.0
        sc = K._h264_scan([*(st.get("queue") or []), *K._h264_order()])
        K._h264_save()
        if not told:
            log(f"เริ่ม: ต้องทำ {len(sc['todo'])} เพลง (H.264 อยู่แล้ว {sc['h264']}/{sc['total']}, ข้าม {sc['skip']})")
            told = True
        if not sc["todo"]:
            if K._revideo_wait:
                log(f"รอเพลงบนจอจบอีก {len(K._revideo_wait)} เพลง แล้วจะเปลี่ยนให้")
                time.sleep(20)
                continue
            mins = (time.monotonic() - started) / 60
            log(f"เสร็จแล้ว: H.264 {sc['h264']}/{sc['total']} เพลง · ข้าม {sc['skip']} (YouTube ไม่มีแบบที่ใช้ได้) "
                f"· รอบนี้เปลี่ยน {done} เพลง ใช้ {mins:.0f} นาที")
            return 0
        vid = sc["todo"][0]
        t0 = time.monotonic()
        code, msg = K._revideo_run(vid, K._song_dir(vid), True)
        left = len(sc["todo"]) - (code not in ("bot", "fail", "busy"))
        log(f"{vid} {code}: {msg} ({time.monotonic() - t0:.0f} วิ) · เหลือ {left}")
        if code == "bot":
            log(f"YouTube บล็อกอยู่ พัก {K.H264_BOT_WAIT // 60} นาที")
            K._h264_save()
            time.sleep(K.H264_BOT_WAIT)
            continue
        if code in ("ok", "wait"):
            done += 1
            K._h264["fail"].pop(vid, None)
        elif code in ("noavc", "worse", "dur"):
            K._h264["skip"][vid] = code
        elif code == "fail":
            n = K._h264["fail"][vid] = int(K._h264["fail"].get(vid, 0)) + 1
            if n >= K.H264_FAIL_MAX:
                K._h264["skip"][vid] = "fail"
        K._h264_save()
        time.sleep(GAP)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        K._h264_save()
        log("หยุดแล้ว — รันใหม่ทำต่อจากเดิม")
