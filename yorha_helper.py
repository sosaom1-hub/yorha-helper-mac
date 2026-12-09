#!/usr/bin/env python3
"""YoRHa Helper for macOS: the same 127.0.0.1:47823 API the YoRHa Terminal wallpaper expects from the
Windows helper (ping, pair, media, input, stats, apps). Standard library only; never goes online."""
import base64, ctypes, ctypes.util, hashlib, json, os, plistlib, re, secrets, shutil, subprocess, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PORT = 47823
HOME = os.path.expanduser('~/Library/Application Support/YoRHaHelper')
STATE = os.path.join(HOME, 'state.json')
MAX_APPS = 48
lock = threading.Lock()
pair_busy = threading.Lock()
pair_fail = {'n': 0, 'until': 0.0}


def load():
    try:
        with open(STATE) as f:
            s = json.load(f)
    except Exception:
        s = {}
    s.setdefault('keys', [])
    s.setdefault('apps', [])
    return s


def save(s):
    tmp = STATE + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(s, f, indent=1)
    os.replace(tmp, STATE)


def osa(script, timeout=180):
    """Runs AppleScript; returns stdout or None when cancelled/failed."""
    # Shown by Finder so the box comes to the front (a bare osascript window opens behind everything).
    script = 'tell application "Finder"\nactivate\n' + script + '\nend tell'
    try:
        r = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    return r.stdout.rstrip('\n') if r.returncode == 0 else None


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


# ---------- media keys (MediaRemote, the framework behind the Control Center player) ----------
_mr = None
MR_CMD = {'playpause': 2, 'next': 4, 'prev': 5}


def media(cmd):
    global _mr
    if _mr is None:
        _mr = ctypes.cdll.LoadLibrary('/System/Library/PrivateFrameworks/MediaRemote.framework/MediaRemote')
        _mr.MRMediaRemoteSendCommand.argtypes = [ctypes.c_int, ctypes.c_void_p]
        _mr.MRMediaRemoteSendCommand.restype = ctypes.c_bool
    return bool(_mr.MRMediaRemoteSendCommand(MR_CMD[cmd], None))


# ---------- stats ----------
_sys = ctypes.CDLL(ctypes.util.find_library('System'))
_sys.mach_host_self.restype = ctypes.c_uint
_host = _sys.mach_host_self()
_prev_cpu = None
_prev_net = None


def cpu_ticks():
    arr = (ctypes.c_uint * 4)()  # user, system, idle, nice
    cnt = ctypes.c_uint(4)
    _sys.host_statistics(_host, 3, ctypes.byref(arr), ctypes.byref(cnt))  # HOST_CPU_LOAD_INFO
    return list(arr)


def sysctl(name):
    r = subprocess.run(['sysctl', '-n', name], capture_output=True, text=True)
    return r.stdout.strip()


CPU_NAME = sysctl('machdep.cpu.brand_string')
CORES = int(sysctl('hw.ncpu') or 0)
MEM_TOTAL = int(sysctl('hw.memsize') or 0)
PAGE = int(sysctl('hw.pagesize') or 16384)
_P, _E = sysctl('hw.perflevel0.physicalcpu'), sysctl('hw.perflevel1.physicalcpu')
CORE_MIX = ' (%sP + %sE)' % (_P, _E) if _P.isdigit() and _E.isdigit() else ''
_prev_disk = None


def mem_used():
    out = subprocess.run(['vm_stat'], capture_output=True, text=True).stdout
    v = {k.strip(): int(n) for k, n in re.findall(r'^(.+?):\s+(\d+)\.', out, re.M)}
    # Activity Monitor's "Memory Used" = app (anonymous - purgeable) + wired + compressed
    pages = v.get('Anonymous pages', 0) - v.get('Pages purgeable', 0) + v.get('Pages wired down', 0) + v.get('Pages occupied by compressor', 0)
    return pages * PAGE


def net_bytes():
    out = subprocess.run(['netstat', '-ibn'], capture_output=True, text=True).stdout.splitlines()
    rx = tx = 0
    seen = set()
    for line in out[1:]:
        p = line.split()
        if len(p) < 10 or not p[0].startswith('en') or '<Link#' not in p[2] or p[0] in seen:
            continue
        try:
            r, t = int(p[-5]), int(p[-2])
        except ValueError:
            continue
        seen.add(p[0])
        rx += r; tx += t
    return rx, tx


def gpu():
    out = subprocess.run(['ioreg', '-r', '-d', '1', '-c', 'IOAccelerator', '-w0'], capture_output=True, text=True).stdout
    m = re.search(r'"Device Utilization %"=(\d+)', out)
    name = re.search(r'"model"\s*=\s*"([^"]+)"', out)
    if not m:
        return []
    used = re.search(r'"In use system memory"=(\d+)', out)  # unified memory the GPU holds right now
    alloc = re.search(r'"Alloc system memory"=(\d+)', out)
    return [{'name': name.group(1) if name else 'GPU', 'load': int(m.group(1)),
             'vram': int(used.group(1)) if used else None, 'vramTotal': int(alloc.group(1)) if alloc else None}]


def disk_time_ns():
    """Total read+write service time of the internal SSD (ns, cumulative) -> disk busy %."""
    out = subprocess.run(['ioreg', '-c', 'IOBlockStorageDriver', '-r', '-w0', '-d', '1'], capture_output=True, text=True).stdout
    tot = 0
    for r, w in re.findall(r'"Total Time \(Read\)"=(\d+).*?"Total Time \(Write\)"=(\d+)', out):
        tot += int(r) + int(w)
    return tot


# ---------- temperatures (Apple Silicon HID sensors, no root needed) ----------
_hid = None


def _hid_setup():
    V = ctypes.c_void_p
    cf = ctypes.CDLL(ctypes.util.find_library('CoreFoundation'))
    iok = ctypes.CDLL(ctypes.util.find_library('IOKit'))
    cf.CFStringCreateWithCString.restype = V
    cf.CFStringCreateWithCString.argtypes = [V, ctypes.c_char_p, ctypes.c_uint32]
    cf.CFNumberCreate.restype = V
    cf.CFNumberCreate.argtypes = [V, ctypes.c_int, V]
    cf.CFDictionaryCreate.restype = V
    cf.CFDictionaryCreate.argtypes = [V, ctypes.POINTER(V), ctypes.POINTER(V), ctypes.c_long, V, V]
    cf.CFArrayGetCount.restype = ctypes.c_long
    cf.CFArrayGetCount.argtypes = [V]
    cf.CFArrayGetValueAtIndex.restype = V
    cf.CFArrayGetValueAtIndex.argtypes = [V, ctypes.c_long]
    cf.CFStringGetCString.argtypes = [V, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
    cf.CFRelease.argtypes = [V]
    iok.IOHIDEventSystemClientCreate.restype = V
    iok.IOHIDEventSystemClientCreate.argtypes = [V]
    iok.IOHIDEventSystemClientSetMatching.argtypes = [V, V]
    iok.IOHIDEventSystemClientCopyServices.restype = V
    iok.IOHIDEventSystemClientCopyServices.argtypes = [V]
    iok.IOHIDServiceClientCopyProperty.restype = V
    iok.IOHIDServiceClientCopyProperty.argtypes = [V, V]
    iok.IOHIDServiceClientCopyEvent.restype = V
    iok.IOHIDServiceClientCopyEvent.argtypes = [V, ctypes.c_int64, ctypes.c_int32, ctypes.c_int64]
    iok.IOHIDEventGetFloatValue.restype = ctypes.c_double
    iok.IOHIDEventGetFloatValue.argtypes = [V, ctypes.c_int32]
    cfs = lambda s: cf.CFStringCreateWithCString(None, s.encode(), 0x08000100)

    def num(n):
        v = ctypes.c_int32(n)
        return cf.CFNumberCreate(None, 3, ctypes.byref(v))
    keys = (V * 2)(cfs('PrimaryUsagePage'), cfs('PrimaryUsage'))
    vals = (V * 2)(num(0xff00), num(5))  # Apple vendor page, temperature sensors
    kcb = V.in_dll(cf, 'kCFTypeDictionaryKeyCallBacks')
    vcb = V.in_dll(cf, 'kCFTypeDictionaryValueCallBacks')
    match = cf.CFDictionaryCreate(None, keys, vals, 2, ctypes.addressof(kcb), ctypes.addressof(vcb))
    client = iok.IOHIDEventSystemClientCreate(None)
    iok.IOHIDEventSystemClientSetMatching(client, match)
    svcs = iok.IOHIDEventSystemClientCopyServices(client)
    prod = cfs('Product')
    sensors = []
    for i in range(cf.CFArrayGetCount(svcs) if svcs else 0):
        s = cf.CFArrayGetValueAtIndex(svcs, i)
        nm = iok.IOHIDServiceClientCopyProperty(s, prod)
        buf = ctypes.create_string_buffer(128)
        name = buf.value.decode() if nm and cf.CFStringGetCString(nm, buf, 128, 0x08000100) else ''
        sensors.append((name, s))
    return {'cf': cf, 'iok': iok, 'client': client, 'svcs': svcs, 'sensors': sensors}


def temps():
    """{'soc': average of the SoC die sensors, 'ssd': NAND, 'battery': ...} in deg C; missing keys when unreadable."""
    global _hid
    try:
        if _hid is None:
            _hid = _hid_setup()
        cf, iok = _hid['cf'], _hid['iok']
        groups = {}
        for name, s in _hid['sensors']:
            ev = iok.IOHIDServiceClientCopyEvent(s, 15, 0, 0)  # kIOHIDEventTypeTemperature
            if not ev:
                continue
            t = iok.IOHIDEventGetFloatValue(ev, 15 << 16)
            cf.CFRelease(ev)
            if not -20 < t < 130:  # 'PMU tdev' sensors report -9200 on this Mac
                continue
            key = 'soc' if name.startswith('PMU tdie') else 'ssd' if name.startswith('NAND') else 'battery' if 'battery' in name else None
            if key:
                groups.setdefault(key, []).append(t)
        return {k: sum(v) / len(v) for k, v in groups.items()}
    except Exception:
        return {}


def drives(ssd_temp):
    du = shutil.disk_usage('/')
    label = 'Macintosh HD' + (' // SSD %d°C' % round(ssd_temp) if ssd_temp is not None else '')
    out = [{'name': 'SSD', 'label': label, 'used': du.used, 'total': du.total}]
    # External / extra volumes; "/Volumes/Macintosh HD" is a link back to / and Recovery is hidden.
    for v in sorted(os.listdir('/Volumes')):
        p = os.path.join('/Volumes', v)
        try:
            if v.startswith('.') or v == 'Recovery' or os.path.realpath(p) == '/' or not os.path.ismount(p):
                continue
            u = shutil.disk_usage(p)
        except OSError:
            continue
        if u.total > 0:
            out.append({'name': v[:8], 'label': v[:32], 'used': u.used, 'total': u.total})
    return out[:12]


def stats():
    global _prev_cpu, _prev_net, _prev_disk
    now = time.time()
    t = cpu_ticks()
    load = None
    if _prev_cpu:
        d = [a - b for a, b in zip(t, _prev_cpu[0])]
        tot = sum(d)
        load = 100.0 * (tot - d[2]) / tot if tot else None
    _prev_cpu = (t, now)
    rx, tx = net_bytes()
    down = up = None
    if _prev_net and now > _prev_net[2]:
        dt = now - _prev_net[2]
        down, up = max(0, rx - _prev_net[0]) / dt, max(0, tx - _prev_net[1]) / dt
    _prev_net = (rx, tx, now)
    dk = disk_time_ns()
    busy = None
    if _prev_disk and now > _prev_disk[1]:
        busy = min(100.0, max(0.0, (dk - _prev_disk[0]) / 1e9 / (now - _prev_disk[1]) * 100))
    _prev_disk = (dk, now)
    boot = int(re.search(r'sec = (\d+)', sysctl('kern.boottime')).group(1))
    if load is None:
        return {'ok': False, 'warming': True}
    tp = temps()
    return {'ok': True, 'time': int(now * 1000),
            'cpu': {'name': CPU_NAME + CORE_MIX, 'load': load, 'cores': CORES},
            'mem': {'used': mem_used(), 'total': MEM_TOTAL},
            'disk': {'busy': busy, 'drives': drives(tp.get('ssd'))},
            'net': {'down': down, 'up': up},
            'gpus': gpu(), 'temp': tp.get('soc'), 'uptime': int(now - boot)}


# ---------- Mac Calendar -> wallpaper "Calendar entries as text" ----------
# shortcut: AppleScript sees a repeating event only on its first date, not each repeat; EventKit (pyobjc) would.
CAL_SKIP = {'Siri Suggestions', 'Scheduled Reminders'}
CAL_SCRIPT = '''set out to ""
set d0 to (current date) - 1 * days
set d1 to (current date) + 60 * days
tell application "Calendar"
repeat with c in calendars
if {%s} does not contain (name of c) then
set evs to (a reference to (every event of c whose start date >= d0 and start date <= d1))
set ss to start date of evs
set ts to summary of evs
set ad to allday event of evs
repeat with i from 1 to count of ss
set s to item i of ss
set out to out & (year of s) & tab & ((month of s) as integer) & tab & (day of s) & tab & (hours of s) & tab & (minutes of s) & tab & (item i of ad) & tab & (item i of ts) & linefeed
end repeat
end if
end repeat
end tell
return out''' % ', '.join(q(n) for n in CAL_SKIP)
cal = {'text': '', 'at': 0, 'live': False}


def cal_read():
    r = subprocess.run(['osascript', '-e', CAL_SCRIPT], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return None
    rows = []
    for line in r.stdout.splitlines():
        p = line.split('\t', 6)
        if len(p) < 7:
            continue
        y, mo, d, h, mi = (int(x) for x in p[:5])
        title = re.sub(r'[|\s]+', ' ', p[6]).strip()[:60] or '(no title)'
        when = '%04d-%02d-%02d' % (y, mo, d) + ('' if p[5] == 'true' else ' %02d:%02d' % (h, mi))
        rows.append(when + ' ' + title)
    return ' | '.join(sorted(set(rows))[:80])  # the wallpaper keeps at most 80


def cal_watch():
    """EventKit watcher (yorha-cal): a new line on every calendar change. Returns when it stops."""
    exe = os.path.join(HOME, 'yorha-cal')
    if not os.path.exists(exe):
        return False
    p = subprocess.Popen([exe], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    got = False
    for line in p.stdout:
        line = line.rstrip('\n')
        cal.update(text='' if line == '-' else line, at=int(time.time()), live=True)
        got = True
    p.wait()
    return got


def cal_loop():
    while True:
        try:
            if cal_watch():
                time.sleep(5)  # the watcher stopped after working: start it again
                continue
        except Exception:
            pass
        # No EventKit access: AppleScript every 10 minutes (repeating events only on their first date).
        try:
            t = cal_read()
            if t is not None:
                cal.update(text=t, at=int(time.time()), live=False)
        except Exception:
            pass
        time.sleep(600)


# ---------- apps ----------
def app_icon(path):
    """Small base64 PNG of an app's or file's icon, or ''."""
    src = None
    if path.endswith('.app'):
        try:
            with open(os.path.join(path, 'Contents/Info.plist'), 'rb') as f:
                info = plistlib.load(f)
            name = info.get('CFBundleIconFile') or info.get('CFBundleIconName') or ''
            if name:
                cand = os.path.join(path, 'Contents/Resources', name if name.endswith('.icns') else name + '.icns')
                src = cand if os.path.exists(cand) else None
        except Exception:
            pass
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'i.png')
        if src:
            subprocess.run(['sips', '-s', 'format', 'png', '-Z', '64', src, '--out', out], capture_output=True)
        else:  # icon only in Assets.car, or a plain file: Quick Look renders the Finder icon
            subprocess.run(['qlmanage', '-t', '-s', '64', '-o', d, path], capture_output=True, timeout=20)
            pngs = [f for f in os.listdir(d) if f.endswith('.png')]
            if not pngs:
                return ''
            out = os.path.join(d, pngs[0])
        try:
            with open(out, 'rb') as f:
                b = base64.b64encode(f.read()).decode()
            return b if len(b) <= 40000 else ''
        except OSError:
            return ''


def app_out(a):
    return {'id': a['id'], 'name': a['name'], 'kind': a.get('kind', ''), 'icon': a.get('icon', ''),
            'missing': not os.path.exists(a['path']), 'script': a.get('kind') in ('sh', 'command')}


def kind_of(path):
    base = path.rstrip('/')
    ext = os.path.splitext(base)[1][1:].lower()
    return ext[:8] if re.fullmatch(r'[a-z0-9]{1,8}', ext or '') else ''


class H(BaseHTTPRequestHandler):
    server_version = 'YoRHaHelper/8-mac'

    def log_message(self, *a):
        pass  # keeps no log

    def send(self, obj, status=200):
        b = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST')
        self.end_headers()

    def do_GET(self):
        self.safe_route()

    def do_POST(self):
        self.safe_route()

    def safe_route(self):
        try:
            self.route()
        except Exception:
            try:
                self.send({'ok': False, 'error': 'bad'}, 400)
            except Exception:
                pass

    def route(self):
        u = urlparse(self.path)
        if not u.path.startswith('/yorha/'):
            return self.send({'ok': False}, 404)
        path = u.path[len('/yorha/'):]
        p = {k: v[0] for k, v in parse_qs(u.query).items()}
        s = load()
        key = p.get('k', '')
        paired = bool(re.fullmatch(r'[0-9a-f]{32}', key)) and hashlib.sha256(key.encode()).hexdigest() in s['keys']
        if path == 'ping':
            return self.send({'ok': True, 'app': 'YoRHa Helper', 'version': 8, 'pair': True, 'paired': paired,
                              'apps': True, 'threads': True, 'stats': True, 'tools': True})
        if path == 'pair':
            return self.pair(p.get('c', ''))
        if not paired:
            return self.send({'ok': False, 'error': 'key'}, 401)
        if path.startswith('media/'):
            cmd = path[6:]
            if cmd not in MR_CMD:
                return self.send({'ok': False}, 404)
            return self.send({'ok': media(cmd)})
        if path == 'stats':
            return self.send(stats())
        if path == 'calendar':
            return self.send({'ok': cal['at'] > 0, 'text': cal['text'], 'at': cal['at']})
        if path == 'input':
            n = int(p.get('n', '200') or 200)
            ov = os.path.join(HOME, 'yorha-input')
            keys = ('x', 'y', 'w', 'h', 'vw', 'vh', 'fs', 'ink', 'paper')
            if os.path.exists(ov) and all(p.get(k) for k in keys):
                # Field laid over the wallpaper's own: Enter/click elsewhere = done, Esc = cancel.
                try:
                    r = subprocess.run([ov] + [p[k] for k in keys] + [str(n), p.get('t', '')],
                                       capture_output=True, text=True, timeout=200)
                except subprocess.TimeoutExpired:
                    return self.send({'ok': False, 'cancel': True})
                if r.returncode == 0:
                    return self.send({'ok': True, 'text': r.stdout.rstrip('\n')[:n]})
                if r.returncode == 1:
                    return self.send({'ok': False, 'cancel': True})
                # any other failure: fall back to the dialog below
            txt = osa('text returned of (display dialog %s default answer %s with title "YoRHa Helper")'
                      % (q('Type here (max %s)' % p.get('n', '')), q(p.get('t', ''))))
            if txt is None:
                return self.send({'ok': False, 'cancel': True})
            n = int(p.get('n', '200') or 200)
            return self.send({'ok': True, 'text': txt[:n]})
        if path == 'apps' or path.startswith('apps/'):
            return self.apps(path[5:], p)
        return self.send({'ok': False}, 404)

    def pair(self, code):
        if not re.fullmatch(r'\d{6}', code):
            return self.send({'ok': False}, 400)
        if time.time() < pair_fail['until']:
            return self.send({'ok': False, 'error': 'wait'}, 429)
        if not pair_busy.acquire(blocking=False):
            return self.send({'ok': False, 'error': 'busy'}, 429)
        try:
            typed = osa('text returned of (display dialog "Type the 6-digit code shown on the YoRHa Terminal wallpaper." '
                        'default answer "" with title "YoRHa Helper - Pair" giving up after 90)', 100)
            if typed is None or typed == '' or typed.replace(' ', '') != code:
                pair_fail['n'] += 1
                if pair_fail['n'] >= 5:
                    pair_fail.update(n=0, until=time.time() + 600)
                return self.send({'ok': False, 'cancel': True} if not typed else {'ok': False})
            pair_fail['n'] = 0
            k = secrets.token_hex(16)
            with lock:
                s = load()
                s['keys'] = (s['keys'] + [hashlib.sha256(k.encode()).hexdigest()])[-8:]
                save(s)
            return self.send({'ok': True, 'key': k})
        finally:
            pair_busy.release()

    def apps(self, sub, p):
        with lock:
            s = load()
        lst = s['apps']
        find = lambda: next((a for a in lst if a['id'] == p.get('id')), None)
        if sub == '':
            return self.send({'ok': True, 'max': MAX_APPS, 'apps': [app_out(a) for a in lst]})
        if sub == 'add':
            if len(lst) >= MAX_APPS:
                return self.send({'ok': False, 'error': 'full'})
            path = osa('POSIX path of (choose file with prompt "YoRHa Helper: choose a program, file or script" '
                       'default location (path to applications folder))')
            if not path:
                return self.send({'ok': False, 'cancel': True})
            path = path.rstrip('/') if path.endswith('.app/') else path
            with lock:
                s = load()
                if any(a['path'] == path for a in s['apps']):
                    return self.send({'ok': True, 'same': True})
                name = os.path.splitext(os.path.basename(path.rstrip('/')))[0]
                s['apps'].append({'id': secrets.token_hex(4), 'name': name[:40], 'path': path,
                                  'kind': kind_of(path), 'icon': app_icon(path)})
                save(s)
            return self.send({'ok': True})
        a = find()
        if not a:
            return self.send({'ok': False, 'error': 'id'})
        if sub == 'open':
            if not os.path.exists(a['path']):
                return self.send({'ok': False, 'error': 'missing'})
            r = subprocess.run(['open', a['path']], capture_output=True)
            return self.send({'ok': r.returncode == 0} if r.returncode == 0 else {'ok': False, 'error': 'start'})
        with lock:
            s = load()
            lst = s['apps']
            a = next((x for x in lst if x['id'] == p.get('id')), None)
            if not a:
                return self.send({'ok': False, 'error': 'id'})
            if sub == 'rename':
                a['name'] = re.sub(r'\s+', ' ', p.get('name', '')).strip()[:40] or a['name']
            elif sub == 'move':
                lst.remove(a)
                lst.insert(max(0, min(len(lst), int(p.get('to', '0') or 0))), a)
            elif sub == 'remove':
                lst.remove(a)
            elif sub == 'autoicon':
                a['icon'] = app_icon(a['path'])
            else:
                return self.send({'ok': False, 'error': 'mac'})  # icon pickers / no-window are Windows-only
            save(s)
        return self.send({'ok': True})


if __name__ == '__main__':
    os.makedirs(HOME, exist_ok=True)
    threading.Thread(target=cal_loop, daemon=True).start()
    ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
