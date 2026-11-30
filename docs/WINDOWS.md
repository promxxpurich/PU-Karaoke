# ลง Purich Karaoke บน Windows

คู่มือลง Purich Karaoke ตรงบน Windows 10/11 ทีละขั้น ไม่ต้องใช้ Linux หรือ WSL
(ถ้าอยากใช้ผ่าน WSL2 ดู [PORTING.md](PORTING.md) หัวข้อ "ขั้นตอน: Windows")

> ⚠️ **อ่านก่อน:** ตัวหลักสร้างและใช้งานจริงบน Mac ณ ตอนนี้ (พ.ย. 2026) ยังไม่มีใครลองบน Windows จริง
> และ**โค้ดยังต้องแก้ 5 จุด**ก่อน (ขั้น 5) ไม่งั้นแยกเสียงร้องไม่ได้และไม่มีเนื้อเพลงอัตโนมัติ
> ทุกอย่างในคู่มือนี้วิเคราะห์จากโค้ด ถ้าลองแล้วติดตรงไหนหรือสำเร็จแล้ว ช่วยแก้ไฟล์นี้ด้วย

---

## สิ่งที่ได้และไม่ได้บน Windows

| ส่วน | Windows | หมายเหตุ |
|---|---|---|
| เซิร์ฟเวอร์, รีโมท `/r`, จอหลัก, Studio | ✅ | หน้าเว็บเหมือน Mac ทุกอย่าง |
| ค้นและโหลดเพลงจาก YouTube | ✅ | ล็อกอิน YouTube ต้องใช้ **Firefox** (อ่านคุกกี้ Chrome บน Windows ไม่ได้) |
| แยกเสียงร้อง (Demucs) | ✅ หลังแก้ขั้น 5 | การ์ดจอ NVIDIA เร็ว / ไม่มีการ์ดจอช้ากว่ามาก |
| ทำเนื้อเพลงอัตโนมัติ (Whisper) | ✅ หลังแก้ขั้น 5 | ใช้ `faster-whisper` แทน `mlx-whisper` ของ Mac |
| ไล่สีคาราโอเกะละเอียด (FA) | ✅ | ต้องโหลดโมเดลในขั้น 6 |
| อ่านเนื้อจากตัวหนังสือในคลิป (OCR) | ❌ | ใช้ Apple Vision ของ Mac ระบบปิดเองบน Windows |
| ตัวแยกเสียงเร็ว `demucs-mlx` | ❌ | ของ Apple Silicon ระบบใช้ demucs ปกติแทนเอง |
| แอป Mac, ไฟล์ `.command`, `run.sh`, `update.sh` | ❌ | ใช้ `run.bat` ในขั้น 7 แทน |

## สเปกเครื่อง

| | ขั้นต่ำ | แนะนำ |
|---|---|---|
| ระบบ | Windows 10 64 บิต | Windows 11 |
| RAM | 16 GB | 16 GB ขึ้นไป |
| การ์ดจอ | ไม่มีก็ได้ (เตรียมเพลงใหม่ ~3–6 นาที/เพลง) | NVIDIA VRAM ≥ 6 GB (~30–60 วิ/เพลง) |
| ดิสก์ว่าง | ~20 GB (โปรแกรม + โมเดล) | บวกเพลงละ ~30–50 MB |

---

## ขั้น 1: ติดตั้งโปรแกรมที่ต้องมี

เปิด **PowerShell** (กดปุ่ม Windows พิมพ์ `powershell` แล้ว Enter) แล้ววางทีละบรรทัด:

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Git.Git
winget install -e --id Gyan.FFmpeg
winget install -e --id OpenJS.NodeJS.LTS
winget install -e --id Google.Chrome
winget install -e --id Mozilla.Firefox
```

- **Python 3.12** ตัวหลักของระบบ (ใช้ 3.12 เท่านั้น รุ่นใหม่กว่านี้บางแพ็กเกจยังไม่รองรับ)
- **FFmpeg** ตัดต่อเสียงและวิดีโอ
- **Node.js** ให้ yt-dlp ใช้แก้โจทย์ของ YouTube ตอนโหลดแบบล็อกอิน
- **Chrome** ใช้เปิดจอหลัก
- **Firefox** ใช้ล็อกอิน YouTube (ดูหัวข้อ "ล็อกอิน YouTube")

ถ้ามีการ์ดจอ NVIDIA ให้อัปเดตไดรเวอร์ล่าสุดจาก [nvidia.com/drivers](https://www.nvidia.com/Download/index.aspx) ด้วย

**ปิด PowerShell แล้วเปิดใหม่** (ให้เครื่องรู้จักโปรแกรมที่เพิ่งลง) แล้วเช็ก:

```powershell
py -3.12 --version
git --version
ffmpeg -version
node --version
```

ต้องขึ้นเลขเวอร์ชันครบทั้ง 4 บรรทัด

## ขั้น 2: เปิดชื่อไฟล์ยาว (ครั้งเดียว)

ชื่อเพลงไทยทำให้ path ยาวเกินขีดจำกัด 260 ตัวอักษรของ Windows ได้ เปิด PowerShell แบบ **Run as administrator** แล้ววาง:

```powershell
reg add HKLM\SYSTEM\CurrentControlSet\Control\FileSystem /v LongPathsEnabled /t REG_DWORD /d 1 /f
```

แนะนำเพิ่ม: Windows Security → Virus & threat protection → Manage settings → **Exclusions** → เพิ่มโฟลเดอร์ `Documents\kara` (ขั้น 3) เพราะ Defender จะสแกนวิดีโอทุกไฟล์จนช้า

## ขั้น 3: โหลดโค้ด

```powershell
cd $HOME\Documents
git clone https://github.com/promxxpurich/PU-Karaoke.git kara
cd kara
```

## ขั้น 4: ติดตั้งแพ็กเกจ Python (5–15 นาที)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
```

ลง PyTorch **เลือกบรรทัดเดียวตามเครื่อง**:

```powershell
# มีการ์ดจอ NVIDIA
.venv\Scripts\pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124
```

```powershell
# ไม่มีการ์ดจอ NVIDIA
.venv\Scripts\pip install torch torchaudio
```

> ถ้าบรรทัด NVIDIA ลงไม่ได้ ให้เข้า [pytorch.org](https://pytorch.org/get-started/locally/) เลือก Windows · Pip · Python · CUDA รุ่นล่าสุด แล้วใช้คำสั่งที่เว็บให้ (เปลี่ยน `pip3` เป็น `.venv\Scripts\pip`)

แล้วลงที่เหลือ (ตัด `mlx-whisper` ของ Mac ออก ใส่ `faster-whisper` แทน):

```powershell
(Get-Content requirements.txt) -notmatch 'mlx-whisper' | Set-Content $env:TEMP\req-win.txt
.venv\Scripts\pip install -r $env:TEMP\req-win.txt faster-whisper
```

เช็กว่าเห็นการ์ดจอ (เฉพาะเครื่องที่มี NVIDIA):

```powershell
.venv\Scripts\python -c "import torch; print(torch.cuda.is_available())"
```

ต้องขึ้น `True` ถ้าขึ้น `False` ให้ลง PyTorch ใหม่ตามหมายเหตุด้านบน

## ขั้น 5: แก้โค้ด 5 จุด

ต้องแก้ก่อนใช้ครั้งแรก เปิดไฟล์ด้วยโปรแกรมแก้โค้ด เช่น [VS Code](https://code.visualstudio.com) (`winget install -e --id Microsoft.VisualStudioCode`) หรือให้ AI ช่วยแก้ (ส่งไฟล์นี้กับ [PORTING.md](PORTING.md) ให้มันอ่าน)

| # | ทำไมต้องแก้ | ไฟล์ | วิธีแก้ |
|---|---|---|---|
| A | ไม่มีตัวถอดเสียงทำเนื้อเพลง (`mlx-whisper` ลงบน Windows ไม่ได้) | `scripts/gen_lyrics.py` | [PORTING.md](PORTING.md) หัวข้อ "A. ตัวถอดเสียง" |
| B | แยกเสียงไม่ใช้การ์ดจอ NVIDIA | `server.py` ฟังก์ชัน `_separate_one` | [PORTING.md](PORTING.md) หัวข้อ "B. Demucs ใช้ CUDA" |
| C | จับเวลาละเอียดไม่ใช้การ์ดจอ NVIDIA | `scripts/fa_align.py` | [PORTING.md](PORTING.md) หัวข้อ "C. FA ใช้ CUDA" |
| D | แยกเสียงบน CPU เรียกคำสั่ง `nice` ซึ่ง Windows ไม่มี ทำให้แยกเสียงพังทุกเพลง | `server.py` ฟังก์ชัน `_separate_one` | ด้านล่าง |
| E | ตัวเติม H.264 ใช้ `fcntl` ซึ่ง Windows ไม่มี | `server.py` ฟังก์ชัน `_h264_lock` | ด้านล่าง |

> เครื่องที่ไม่มีการ์ดจอ NVIDIA ยังต้องแก้ A, D, E (B กับ C ข้ามได้)

**D.** ใน `_separate_one` หาบรรทัดนี้ (ค้นคำว่า `"nice", "-n", "10"`):

```python
                cmd = ["nice", "-n", "10"] + cmd
```

เปลี่ยนเป็น (ย่อหน้าให้ตรงกับบรรทัดเดิม):

```python
                if shutil.which("nice"):          # Windows ไม่มี nice
                    cmd = ["nice", "-n", "10"] + cmd
```

**E.** ใน `_h264_lock` หาบรรทัด `    import fcntl` แล้วเปลี่ยนเป็น:

```python
    try:
        import fcntl
    except ImportError:          # Windows ไม่มี fcntl -> ข้ามล็อก (อย่ารัน scripts/h264_fill.py ระหว่างเปิดเซิร์ฟเวอร์)
        _h264_lock_fd = True
        return True
```

แก้เสร็จแล้วเช็กว่าไม่มีอะไรพิมพ์ผิด:

```powershell
.venv\Scripts\python -m py_compile server.py scripts\gen_lyrics.py scripts\fa_align.py
```

ไม่ขึ้นอะไรเลย = ผ่าน

## ขั้น 6: โหลดโมเดล AI (ครั้งเดียว ~3 GB)

Demucs และ Whisper โหลดเองตอนใช้ครั้งแรก แต่โมเดลจับเวลาละเอียด (FA) ต้องสั่งโหลดเอง:

```powershell
$env:HF_HOME = "$PWD\.cache\hf"; $env:HF_HUB_CACHE = "$PWD\.cache\hf\hub"
.venv\Scripts\python -c "from huggingface_hub import snapshot_download as d; [d(m) for m in ['airesearch/wav2vec2-large-xlsr-53-th', 'facebook/wav2vec2-large-960h-lv60-self']]"
```

ไม่โหลดก็ใช้ได้ แต่จะไม่มีโหมดไล่สีคาราโอเกะ

## ขั้น 7: สร้างไฟล์เปิดเซิร์ฟเวอร์ `run.bat`

สร้างไฟล์ `run.bat` ในโฟลเดอร์ `Documents\kara` (เปิด Notepad วางข้อความนี้ แล้ว Save as → ชื่อ `run.bat`, Save as type: **All files**, Encoding: **UTF-8**):

```bat
@echo off
cd /d "%~dp0"
chcp 65001 >nul
rem ให้ Python ทุกตัวพูดภาษาไทย/อีโมจิได้ (ไม่งั้นงานเบื้องหลังพังตอนพิมพ์ข้อความไทย)
set PYTHONUTF8=1
rem ล็อกอิน YouTube จาก Firefox (ไม่ใช้: เปลี่ยนเป็น none)
set KARA_YT_COOKIES=firefox
.venv\Scripts\python -u server.py
pause
```

ดับเบิลคลิก `run.bat` จะเปิดหน้าต่างดำขึ้นมา **ห้ามปิดหน้าต่างนี้ระหว่างร้อง** (ปิด = ปิดเซิร์ฟเวอร์)
รอจนขึ้นบรรทัด `Player screen : http://localhost:8080/` ก็พร้อมใช้

ครั้งแรก Windows จะถามเรื่อง Firewall ให้ติ๊ก **Private networks** แล้วกด **Allow access** (ไม่งั้นมือถือเข้ารีโมทไม่ได้)
ถ้าเผลอกด Cancel ไปแล้ว เปิด PowerShell แบบ Run as administrator แล้ววาง:

```powershell
New-NetFirewallRule -DisplayName "Purich Karaoke" -Direction Inbound -LocalPort 8080 -Protocol TCP -Action Allow -Profile Private
```

และตั้ง WiFi ที่บ้านเป็น **Private network** (Settings → Network & internet → Wi-Fi → ชื่อ WiFi → Network profile type → Private)

## ขั้น 8: เปิดใช้

| หน้า | ลิงก์ | ใครใช้ |
|---|---|---|
| จอหลัก | `http://localhost:8080/` เปิดใน Chrome บนเครื่องนี้ กด **F11** เต็มจอ | ต่อทีวี (HDMI) |
| จอหลักบนเครื่องอื่น | `http://<IP เครื่อง>:8080/tv/<รหัส>` (รหัสอยู่ใน `.studio.json` ช่อง `tv`) | iPad / Smart TV |
| รีโมท | สแกน QR บนจอ หรือ `http://<IP เครื่อง>:8080/r` | แขกทุกคน |
| Studio | `http://<IP เครื่อง>:8080/studio` (PIN อยู่ใน `.studio.json`) | เจ้าของงาน |

ดู IP เครื่อง: พิมพ์ `ipconfig` ใน PowerShell ดูบรรทัด `IPv4 Address` ของ Wi-Fi

**ทางลัดจอหลักเต็มจอ:** คลิกขวาที่หน้าจอ Desktop → New → Shortcut → วาง

```
"C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="%USERPROFILE%\Documents\kara\.chrome-player" --app=http://localhost:8080/ --start-fullscreen --autoplay-policy=no-user-gesture-required --no-first-run --no-default-browser-check
```

ตั้งชื่อ `จอคาราโอเกะ` (ปิดจอ: `Alt+F4`)
- `--user-data-dir` แยกโปรไฟล์ Chrome ของจอหลักไว้ต่างหาก ถ้าไม่ใส่ แล้ว Chrome เปิดอยู่ก่อน มันจะเมินค่าอื่นทั้งหมด รวมถึงการให้เพลงเล่นเองได้
- อยากให้ออกยากขึ้น (ตั้งทิ้งไว้เป็นจอทีวี) เปลี่ยน `--start-fullscreen` เป็น `--kiosk`

---

## ล็อกอิน YouTube

YouTube บล็อกการโหลดจากเน็ตบ้านเป็นช่วง ๆ ("Sign in to confirm you're not a bot") ระบบแก้โดยใช้ล็อกอิน YouTube ในเบราว์เซอร์ของเครื่อง
บน Windows อ่านคุกกี้ Chrome ไม่ได้ (Chrome เข้ารหัสแบบ app-bound) จึงใช้ **Firefox**:

1. เปิด Firefox ล็อกอิน [youtube.com](https://www.youtube.com) ด้วยบัญชีไหนก็ได้
2. `run.bat` ตั้ง `KARA_YT_COOKIES=firefox` ไว้แล้ว ปิดหน้าต่างเซิร์ฟเวอร์แล้วดับเบิลคลิก `run.bat` ใหม่
3. ดูในหน้าต่างดำ ต้องขึ้น `[dl] ใช้ล็อกอิน YouTube จาก firefox`

## เปิดจากนอกบ้าน (ไม่บังคับ)

```powershell
winget install -e --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8080
```

เอาลิงก์ `https://….trycloudflare.com` ที่ขึ้นมาไปใส่ `.studio.json` ช่อง `"publicUrl"` QR บนจอจะชี้ลิงก์นี้แทน

## อัปเดตเป็นรุ่นล่าสุด

ปิดหน้าต่างเซิร์ฟเวอร์ก่อน แล้วใน PowerShell:

```powershell
cd $HOME\Documents\kara
git stash
git pull
git stash pop
(Get-Content requirements.txt) -notmatch 'mlx-whisper' | Set-Content $env:TEMP\req-win.txt
.venv\Scripts\pip install -r $env:TEMP\req-win.txt faster-whisper
.venv\Scripts\pip install -U yt-dlp
```

`git stash` เก็บโค้ดที่แก้ในขั้น 5 ไว้ก่อน แล้ว `git stash pop` ใส่กลับ ถ้าขึ้น `CONFLICT` แปลว่าไฟล์ที่แก้ไว้ถูกเปลี่ยนในรุ่นใหม่ ให้แก้ขั้น 5 ใหม่ในไฟล์นั้น
เพลง PIN ประวัติ และคอมโบไม่หาย เพราะอยู่นอก git

---

## ปัญหาที่พบบ่อย

<details>
<summary><b>ดับเบิลคลิก run.bat แล้วหน้าต่างปิดทันที / ขึ้น <code>No module named …</code></b></summary>

ขั้น 4 ยังไม่ครบ ลองรันคำสั่งในขั้น 4 ใหม่ทีละบรรทัดแล้วดูว่าบรรทัดไหน error
</details>

<details>
<summary><b>ขึ้น <code>UnicodeEncodeError</code> หรือข้อความไทยเป็นตัวเพี้ยน</b></summary>

`run.bat` ต้องมีบรรทัด `set PYTHONUTF8=1` และต้องเปิดเซิร์ฟเวอร์ผ่าน `run.bat` เท่านั้น
</details>

<details>
<summary><b>เพลงขึ้นแต่ไม่มีเนื้อ / แยกเสียงไม่ได้</b></summary>

ยังไม่ได้แก้ขั้น 5 หรือแก้ไม่ครบ ดูข้อความในหน้าต่างดำ บรรทัดที่ขึ้นต้นด้วย `[sep]` (แยกเสียง) และ `[asr]` (ถอดเสียง)
</details>

<details>
<summary><b>เตรียมเพลงช้ามาก / เครื่องร้อน</b></summary>

ดูบรรทัด `[sep] … device=` ถ้าเป็น `cpu` ทั้งที่มีการ์ด NVIDIA แปลว่า PyTorch ไม่เห็นการ์ด (เช็กตามท้ายขั้น 4) หรือยังไม่ได้แก้ข้อ B
เครื่องไม่มีการ์ดจอ: ตั้ง `set KARA_FW_MODEL=small` ใน `run.bat` (ถอดเสียงเร็วขึ้น ความแม่นลดลงบ้าง) และเพิ่มคิวล่วงหน้า 2–3 เพลง
</details>

<details>
<summary><b>มือถือเปิดรีโมทไม่ได้</b></summary>

ต้องอยู่ WiFi เดียวกับเครื่องที่รัน, WiFi ต้องเป็น Private network, Firewall ต้องอนุญาตพอร์ต 8080 (ขั้น 7), และปิด "AP isolation / Guest network" ของเราเตอร์
</details>

<details>
<summary><b>ค้นเพลงไม่เจอ / โหลดไม่ได้</b></summary>

1. `.venv\Scripts\pip install -U yt-dlp` (yt-dlp ต้องใหม่เสมอ YouTube เปลี่ยนบ่อย)
2. ล็อกอิน YouTube ใน Firefox ตามหัวข้อ "ล็อกอิน YouTube"
3. ยังไม่ได้: ลองเปลี่ยน WiFi/ปิด VPN (YouTube บล็อกตาม IP เป็นช่วง ๆ)
</details>

---

## เช็กลิสต์หลังลงเสร็จ

1. เปิด `http://localhost:8080/`, `/r`, `/studio` ขึ้นครบ
2. ค้นเพลง 1 เพลงจากรีโมทแล้วเพิ่มคิว ดูในหน้าต่างดำ:
   - `[sep] … device=cuda` (หรือ `cpu` ถ้าไม่มีการ์ดจอ) และไม่มี error
   - `[asr] …` มีเวลาออกมา
   - มีไฟล์ `lyrics.json` ในโฟลเดอร์เพลง `songs\yt\…`
3. จอหลักเนื้อขึ้นและไล่สีตามเสียง

ลองสำเร็จแล้วช่วยอัปเดตหัวไฟล์นี้ และตาราง "สรุปสั้น" ใน [PORTING.md](PORTING.md) ด้วย
