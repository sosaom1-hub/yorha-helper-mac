# YoRHa Helper for macOS

ทำให้ wallpaper **YoRHa Terminal - NieR:Automata UI** (Steam Workshop
[3830732662](https://steamcommunity.com/sharedfiles/filedetails/?id=3830732662) โดย CalebFrums)
ใช้งานได้ครบบน Mac ผ่านแอป **WallpaperMachine**: ปุ่มเพลง, ข้อมูลเครื่อง, เปิดแอป, ปฏิทิน และการพิมพ์ภาษาไทย

*English version below.*

> โปรเจกต์นี้เป็นของแฟน ๆ ไม่ได้เกี่ยวข้องกับ Square Enix หรือผู้สร้าง wallpaper
> repo นี้ไม่ได้แจกไฟล์ของ wallpaper: ตัวติดตั้งจะแก้ไฟล์ใน wallpaper ที่คุณ subscribe ไว้เองผ่าน `wallpaper.patch`

## ได้อะไรบ้าง

| หน้า | บน Windows (helper เดิม) | บน Mac (ตัวนี้) |
|---|---|---|
| INTEL > NOW PLAYING | ปุ่มก่อนหน้า / เล่น-หยุด / ถัดไป | ใช้ได้กับ Music, Spotify, เบราว์เซอร์ ฯลฯ (ตัวเล่นเดียวกับ Control Center) |
| INTEL > HARDWARE | CPU, RAM, GPU, ดิสก์, เน็ต | CPU (คอร์ P+E), RAM, GPU + หน่วยความจำ GPU, Disk activity, อุณหภูมิชิปและ SSD, เน็ต, uptime, ไดรฟ์ภายนอก (ไม่ต้องใช้ sudo) |
| APPS | เปิดโปรแกรม/สคริปต์ | เปิดแอป ไฟล์ และสคริปต์ `.command`/`.sh` พร้อมไอคอนของแอป |
| QUESTS > CALENDAR | - | **sync จาก Calendar ของ Mac แบบเกือบ real-time** (ทางเดียว, 60 วันข้างหน้า, นัดที่ซ้ำขึ้นทุกครั้ง) |
| ช่องพิมพ์ชื่อ (ปฏิทิน, ตาราง, Daily orders, Apps) | กล่องข้อความแยก | **พิมพ์ในช่องของ wallpaper ได้เลย** ภาษาไทยได้ (Enter = เสร็จ, Esc = ยกเลิก) |
| ฟอนต์ | Bahnschrift (มีแต่บน Windows) | IBM Plex Sans Thai Light (OFL) ทั้งไทยและอังกฤษ |

ความเป็นส่วนตัว: helper รับคำสั่งจาก `127.0.0.1` (เครื่องตัวเอง) เท่านั้น ไม่ต่ออินเทอร์เน็ต ไม่เก็บ log
และต้อง PAIR ด้วยรหัส 6 หลักก่อนถึงจะสั่งได้ (เว็บไซต์อื่นสั่งไม่ได้)

## สิ่งที่ต้องมี

- Mac ที่ใช้ macOS 14 ขึ้นไป (ทดสอบบน macOS 27, Apple M4 Pro) · อุณหภูมิอ่านได้เฉพาะ Apple Silicon
- แอป WallpaperMachine และ subscribe wallpaper **YoRHa Terminal** แล้ว (แท็บ Steam Workshop ในแอป)
- Command Line Tools ของ Apple (มี `python3` และ `swiftc`) ถ้ายังไม่มี เปิด Terminal แล้วพิมพ์:

  ```bash
  xcode-select --install
  ```

## ติดตั้ง (ทีละขั้น)

**1. เปิด Terminal** (Launchpad > Other > Terminal หรือกด ⌘ Space แล้วพิมพ์ Terminal)

**2. ดาวน์โหลด repo นี้** วางคำสั่งนี้แล้วกด Enter:

```bash
git clone https://github.com/sosaom1-hub/yorha-helper-mac.git ~/yorha-helper-mac
```

(ไม่มี git: กดปุ่มเขียว **Code > Download ZIP** บนหน้านี้ แตกไฟล์ไว้ที่โฟลเดอร์ Home แล้วเปลี่ยนชื่อโฟลเดอร์เป็น `yorha-helper-mac`)

**3. รันตัวติดตั้ง**:

```bash
cd ~/yorha-helper-mac && ./install.sh
```

ตัวติดตั้งจะ:
- คัดลอก helper ไปที่ `~/Library/Application Support/YoRHaHelper`
- คอมไพล์โปรแกรมเล็ก ๆ 2 ตัว (ช่องพิมพ์ และตัวอ่านปฏิทิน)
- ตั้งให้ helper เปิดเองทุกครั้งที่ login (`~/Library/LaunchAgents/com.yorha.helper.plist`)
- แก้ไฟล์ของ wallpaper (`main.js`, `planner.js`, `style.css`) และใส่ฟอนต์ โดยเก็บไฟล์เดิมไว้ที่ `.mac-backup/` ในโฟลเดอร์ wallpaper
  ถ้า wallpaper เป็นเวอร์ชันที่ patch ไม่ตรง ตัวติดตั้งจะไม่แตะไฟล์เลย (ปุ่มเพลง, HARDWARE, APPS ยังใช้ได้)

เห็น `Done.` แปลว่าติดตั้งเสร็จ

**4. โหลด wallpaper ใหม่**: เปิด WallpaperMachine > แท็บ Library > เลือก YoRHa Terminal > กด **Reapply wallpaper**
(ถ้ามีหลายจอ เลือกจอที่ใช้ wallpaper นี้จากปุ่มเลือกจอมุมขวาบนก่อน)

**5. เปิด helper ใน wallpaper**: คลิกที่ wallpaper บนหน้าจอ > **SYSTEM** > **YORHA HELPER** > **SWITCH ON** > กด **SWITCH ON** ในหน้าข้อตกลงอีกครั้ง

**6. PAIR**: กด **PAIR** wallpaper จะแสดงรหัส 6 หลัก และ Mac จะเปิดกล่องให้กรอก พิมพ์รหัสนั้นแล้วกด OK
สถานะจะเปลี่ยนเป็น **ONLINE**

**7. อนุญาตสิทธิ์ที่ macOS ถาม** (ถามครั้งเดียว):
- **"YoRHa Helper Calendar" ขอเข้าถึงปฏิทิน**: กด Allow เพื่อให้ปฏิทิน sync
- **python3 ขอควบคุม Finder**: กด OK (ใช้เปิดกล่อง PAIR และหน้าต่างเลือกแอป)

ถ้าเผลอกดปฏิเสธ แก้ได้ที่ System Settings > Privacy & Security > Calendars / Automation

## ใช้งาน

- **เพลง**: INTEL > NOW PLAYING > ปุ่ม ⏮ ⏯ ⏭
- **ข้อมูลเครื่อง**: INTEL > HARDWARE (แถบด้านล่างทุกหน้าแสดง CPU/RAM/GPU/TEMP/NET ด้วย)
- **แอป**: APPS > ADD SHORTCUT แล้วเลือกแอปจากหน้าต่างที่เด้งขึ้น · EDIT = เปลี่ยนชื่อ / ย้าย / ลบ / AUTO ICON
- **ปฏิทิน**: นัดใน Calendar ของ Mac (รวม Google / iCloud / Exchange ที่เพิ่มไว้ใน Calendar) จะขึ้นใน QUESTS > CALENDAR และ AGENDA หน้าหลัก ภายในประมาณ 30 วินาทีหลังแก้
- **พิมพ์**: คลิกช่อง "TYPE A TITLE" จะมีช่องพิมพ์ของ Mac วางทับพอดี พิมพ์แล้ว **Enter** หรือกด **SAVE** ได้เลย · **Esc** = ยกเลิก

## ถอนการติดตั้ง

```bash
~/Library/Application\ Support/YoRHaHelper/uninstall.sh
```

หยุด helper, ลบออกจาก login และคืนไฟล์ wallpaper ต้นฉบับ · เติม `--all` เพื่อลบ shortcut และการ PAIR ด้วย · จากนั้น Reapply wallpaper

## อัปเดต

```bash
cd ~/yorha-helper-mac && git pull && ./install.sh
```

ถ้า Steam Workshop อัปเดต wallpaper แล้วไฟล์ถูกเขียนทับ ให้รัน `./install.sh` อีกครั้ง
ถ้าขึ้นว่า *differs from the one the patch was made for* แปลว่าต้องรอ patch เวอร์ชันใหม่

## แก้ปัญหา

| อาการ | ลองดู |
|---|---|
| SYSTEM > YORHA HELPER ขึ้น NOT RUNNING | `curl -s http://127.0.0.1:47823/yorha/ping` ต้องได้ `"app": "YoRHa Helper"` ถ้าไม่ได้ รัน `./install.sh` ใหม่ |
| กด PAIR แล้วไม่เห็นกล่องกรอกรหัส | กล่องอาจอยู่หลังหน้าต่างอื่นหรืออยู่อีกจอ ดูที่ Dock/Finder · ผิดหรือยกเลิก 5 ครั้งจะล็อก 10 นาที |
| ปฏิทินไม่ขึ้น | System Settings > Privacy & Security > Calendars > เปิด YoRHa Helper Calendar แล้ว `launchctl kickstart -k gui/$(id -u)/com.yorha.helper` |
| ปุ่มเพลงกดแล้วไม่มีอะไรเกิดขึ้น | ต้องมีแอปเล่นเพลงอยู่ (ดูใน Control Center > Now Playing) |
| ภาษาไทยในปฏิทินเป็นตัวแปลก | รัน `./install.sh` ใหม่ (ตั้ง `PYTHONUTF8=1` ให้ helper) |

## โครงสร้างไฟล์

| ไฟล์ | หน้าที่ |
|---|---|
| `yorha_helper.py` | helper (HTTP server บน 127.0.0.1:47823) ใช้แค่ Python standard library |
| `yorha-input.swift` | ช่องพิมพ์ที่วางทับช่องของ wallpaper |
| `yorha-cal.swift` + `yorha-cal-Info.plist` | อ่าน Calendar ผ่าน EventKit และแจ้งเมื่อมีการเปลี่ยนแปลง |
| `wallpaper.patch` | ส่วนที่แก้ใน wallpaper (ค้นหา `[mac patch]` ในไฟล์ wallpaper) |
| `fonts/` | IBM Plex Sans Thai Light / Regular ([SIL OFL 1.1](fonts/OFL.txt)) |
| `install.sh`, `uninstall.sh` | ติดตั้ง / ถอนการติดตั้ง |

---

## English

Makes the **YoRHa Terminal - NieR:Automata UI** web wallpaper (Steam Workshop 3830732662, by CalebFrums) fully work on
macOS in **WallpaperMachine**. It is a Mac version of the wallpaper's Windows-only "YoRHa Helper", speaking the same
local API on `127.0.0.1:47823`, plus a small patch to the wallpaper:

- **NOW PLAYING** previous / play-pause / next for any player (MediaRemote)
- **HARDWARE** CPU (P+E cores), memory, GPU load and memory, disk activity, SoC and SSD temperature without root, network, uptime, external drives
- **APPS** open Mac apps, files and `.command`/`.sh` scripts, with their icons
- **CALENDAR** near real-time one-way sync from the Mac Calendar app (EventKit; repeating events included)
- **Typing** a native text field laid exactly over the wallpaper's field (WallpaperMachine sends wallpapers no key presses), so Thai and other input methods work
- **Font** IBM Plex Sans Thai Light (OFL) instead of the Windows-only Bahnschrift

Local only: it listens on 127.0.0.1, never goes online, keeps no log, and obeys only a paired wallpaper.
This repository does not redistribute the wallpaper; the installer patches your own subscribed copy and backs it up.

### Install

Requirements: macOS 14+, WallpaperMachine with YoRHa Terminal subscribed, Apple Command Line Tools (`xcode-select --install`).

```bash
git clone https://github.com/sosaom1-hub/yorha-helper-mac.git ~/yorha-helper-mac
cd ~/yorha-helper-mac && ./install.sh
```

Then: WallpaperMachine > Library > YoRHa Terminal > **Reapply wallpaper**; in the wallpaper **SYSTEM > YORHA HELPER >
SWITCH ON**, **PAIR** and type the 6-digit code into the Mac's box; allow the Calendar and Finder prompts.

`./install.sh --no-patch` installs the helper without touching the wallpaper files.

### Uninstall

```bash
~/Library/Application\ Support/YoRHaHelper/uninstall.sh        # add --all to also delete shortcuts and pairing
```

Fan-made; not affiliated with Square Enix or the wallpaper's author.
