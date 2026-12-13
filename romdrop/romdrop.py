#!/usr/bin/env python3
"""RomDrop - paste a link on your phone and your Batocera box downloads it
and puts the game in the right folder.

Page:        http://<your box's ip>:8088
Drop folder: /userdata/romdrop/drop (romdrop/drop on the share)
Log:         /userdata/system/logs/romdrop.log

Optional settings (env vars, or put them in /userdata/system/romdrop/romdrop.conf):
  ROMDROP_PORT  ROMDROP_ROMS  ROMDROP_BASE  ROMDROP_LOG  ROMDROP_PIN  ROMDROP_TERMINAL

Only grab stuff you're allowed to.  github.com/waifoof/RomDrop - MIT
"""
import os, re, sys, json, time, shutil, zipfile, threading, subprocess, queue, html, traceback
import urllib.request, urllib.parse, urllib.error
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROMS = os.environ.get("ROMDROP_ROMS", "/userdata/roms")
BASE = os.environ.get("ROMDROP_BASE", "/userdata/romdrop")
WORK = os.path.join(BASE, ".work")
DROP = os.path.join(BASE, "drop")
UNSORTED = os.path.join(BASE, "unsorted")
LOG = os.environ.get("ROMDROP_LOG", "/userdata/system/logs/romdrop.log")
PORT = int(os.environ.get("ROMDROP_PORT", "8088"))
PIN = os.environ.get("ROMDROP_PIN", "").strip()
TERMINAL = os.environ.get("ROMDROP_TERMINAL", "1").strip().lower() not in ("0", "no", "off", "false")

# which systems are which
ARCADE = {"mame", "fbneo", "neogeo", "naomi", "naomi2", "atomiswave", "cave3rd", "model2", "model3",
          "daphne", "gaelco", "namco22", "namco2x6", "hikaru", "systemsp", "triforce"}
CD_CHD = {"psx", "saturn", "segacd", "megacd", "pcenginecd", "dreamcast", "3do", "neogeocd", "jaguarcd",
          "pcfx", "amigacd32", "cdi"}
RAW_DISC = {"gamecube", "wii", "psp", "ps2", "xbox", "xbox360", "ps3"}
# file types that only belong to one system
EXT = {".nes": "nes", ".fds": "fds", ".sfc": "snes", ".smc": "snes", ".gba": "gba", ".gb": "gb",
       ".gbc": "gbc", ".nds": "nds", ".n64": "n64", ".z64": "n64", ".v64": "n64", ".sms": "mastersystem",
       ".gg": "gamegear", ".md": "megadrive", ".gen": "megadrive", ".smd": "megadrive", ".32x": "sega32x",
       ".pce": "pcengine", ".sgx": "supergrafx", ".a26": "atari2600", ".a52": "atari5200", ".a78": "atari7800",
       ".lnx": "lynx", ".jag": "jaguar", ".ngp": "ngp", ".ngc": "ngpc", ".ws": "wswan", ".wsc": "wswanc",
       ".vb": "virtualboy", ".min": "pokemini", ".col": "colecovision", ".int": "intellivision",
       ".vec": "vectrex", ".sg": "sg1000", ".rvz": "gamecube", ".gcm": "gamecube", ".wbfs": "wii",
       ".cso": "psp", ".pbp": "psp", ".3ds": "3ds", ".cci": "3ds", ".nsp": "switch", ".xci": "switch",
       ".d64": "c64", ".t64": "c64", ".prg": "c64", ".adf": "amiga500", ".gdi": "dreamcast", ".cdi": "dreamcast"}
# names to look for in links/filenames (longest match wins)
NAMES = {
    "playstation portable": "psp", "psp": "psp", "playstation 2": "ps2", "ps2": "ps2",
    "playstation": "psx", "psx": "psx", "ps1": "psx", "psone": "psx",
    "super nintendo": "snes", "super famicom": "snes", "snes": "snes", "sfc": "snes",
    "famicom disk": "fds", "nintendo entertainment system": "nes", "famicom": "nes", "nes": "nes",
    "nintendo 64": "n64", "n64": "n64", "game boy advance": "gba", "gameboy advance": "gba", "gba": "gba",
    "game boy color": "gbc", "gameboy color": "gbc", "gbc": "gbc", "game boy": "gb", "gameboy": "gb",
    "nintendo ds": "nds", "nds": "nds", "gamecube": "gamecube", "game cube": "gamecube", "wii": "wii",
    "nintendo 3ds": "3ds", "3ds": "3ds",
    "mega drive": "megadrive", "megadrive": "megadrive", "genesis": "megadrive",
    "mega cd": "megacd", "mega-cd": "megacd", "sega cd": "megacd", "segacd": "megacd",
    "master system": "mastersystem", "game gear": "gamegear", "gamegear": "gamegear", "32x": "sega32x",
    "saturn": "saturn", "dreamcast": "dreamcast", "naomi": "naomi", "atomiswave": "atomiswave",
    "turbografx cd": "pcenginecd", "turbografx-cd": "pcenginecd", "pc engine cd": "pcenginecd",
    "pce-cd": "pcenginecd", "turbografx": "pcengine", "pc engine": "pcengine", "pcengine": "pcengine",
    "neo geo cd": "neogeocd", "neo geo pocket color": "ngpc", "neo geo pocket": "ngp",
    "neo geo": "neogeo", "neogeo": "neogeo", "mame": "mame", "fbneo": "fbneo", "arcade": "mame",
    "atari 2600": "atari2600", "atari 7800": "atari7800", "atari lynx": "lynx", "jaguar": "jaguar",
    "wonderswan color": "wswanc", "wonderswan": "wswan", "virtual boy": "virtualboy",
    "3do": "3do", "triforce": "triforce", "xbox 360": "xbox360", "xbox": "xbox", "commodore 64": "c64",
    "pc fx": "pcfx", "pcfx": "pcfx", "supergrafx": "supergrafx", "tg16": "pcengine", "tg 16": "pcengine",
    "tgcd": "pcenginecd", "pce cd": "pcenginecd", "pcecd": "pcenginecd", "turbo cd": "pcenginecd",
    "pc engine duo": "pcenginecd", "turbografx 16": "pcengine",
    "ps1 iso": "psx", "psx iso": "psx", "ps2 iso": "ps2", "psp iso": "psp", "ps3": "ps3", "vita": "psvita",
    "sega master system": "mastersystem", "sega game gear": "gamegear",
    "sega genesis": "megadrive", "sega mega drive": "megadrive", "sega 32x": "sega32x",
    "sega saturn": "saturn", "sega dreamcast": "dreamcast", "sg 1000": "sg1000",
    "sega pico": "pico", "neogeo cd": "neogeocd", "neocd": "neogeocd", "ngcd": "neogeocd",
    "neo geo pocket colour": "ngpc", "ngpc": "ngpc", "ngp": "ngp",
    "nintendo 64dd": "n64dd", "64dd": "n64dd", "famicom disk system": "fds", "fds": "fds",
    "super game boy": "sgb", "satellaview": "satellaview", "virtualboy": "virtualboy", "pokemon mini": "pokemini",
    "nintendo wii": "wii", "wii u": "wiiu", "nintendo switch": "switch",
    "atari 5200": "atari5200", "atari 800": "atari800", "atari st": "atarist", "atari jaguar": "jaguar",
    "jaguar cd": "jaguarcd", "lynx": "lynx", "colecovision": "colecovision", "intellivision": "intellivision",
    "vectrex": "vectrex", "odyssey 2": "odyssey2", "videopac": "odyssey2",
    "amiga cd32": "amigacd32", "cd32": "amigacd32", "amiga": "amiga500", "cdtv": "amigacdtv",
    "philips cd i": "cdi", "cdi": "cdi", "msx2": "msx2", "msx": "msx1",
    "x68000": "x68000", "sharp x68000": "x68000", "fm towns": "fmtowns", "pc 98": "pc98", "pc98": "pc98",
    "pc 88": "pc88", "zx spectrum": "zxspectrum", "amstrad cpc": "amstradcpc",
    "wonderswan colour": "wswanc", "wsc": "wswanc", "game com": "gamecom", "ms dos": "dos",
    "scummvm": "scummvm", "naomi 2": "naomi2", "sega model 2": "model2", "sega model 3": "model3",
    "cps1": "fbneo", "cps2": "fbneo", "cps3": "fbneo", "fbneo": "fbneo", "final burn": "fbneo",
}
ARCHIVES = (".zip", ".7z", ".rar")
DISC_RE = re.compile(r"\s*[(\[{](?:disc|disk|cd)\s*([0-9]+|[a-d])\b[^)\]}]*[)\]}]", re.I)
DISC_EXTS = (".chd", ".rvz", ".iso", ".cso", ".gcm", ".pbp", ".gdi", ".cdi")

# jobs + logging
jobs = []            # list of dicts shown on the page
jobs_lock = threading.Lock()
last_remote = [""]
work_q = queue.Queue()

def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    try:
        with open(LOG, "a") as f: f.write(line + "\n")
    except OSError:
        pass

def new_job(src, system):
    j = {"id": len(jobs) + 1, "src": src, "system": system, "status": "queued", "detail": "", "t": time.time()}
    with jobs_lock: jobs.append(j)
    work_q.put(j)
    return j

def setj(j, status, detail=""):
    j["status"] = status; j["detail"] = detail
    log(f"[{j['id']}] {status}: {detail or j['src']}")

# helpers
def guess_from_names(*texts):
    # a link that says platform=... / system=... outright wins
    for txt in texts:
        m = re.search(r"[?&](?:platform|system|console|plat)=([^&#]+)", txt or "", re.I)
        if m:
            got = guess_from_names(m.group(1).replace("-iso", "").replace("_iso", ""))
            if got: return got
    t = urllib.parse.unquote(" ".join(texts)).lower()
    t = re.sub(r"[_\-+.=&/?]+", " ", t)
    for key in sorted(NAMES, key=len, reverse=True):
        if re.search(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])", t):
            return NAMES[key]
    return None

def guess_from_files(paths):
    votes = {}
    for p in paths:
        s = EXT.get(os.path.splitext(p)[1].lower())
        if s: votes[s] = votes.get(s, 0) + 1
    return max(votes, key=votes.get) if votes else None

def safe_name(n):
    n = urllib.parse.unquote(n).replace("/", "_").replace("\\", "_").strip()
    return n or "download.bin"

def extract(archive, dest):
    os.makedirs(dest, exist_ok=True)
    if archive.lower().endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for m in z.infolist():
                target = os.path.realpath(os.path.join(dest, m.filename))
                if not target.startswith(os.path.realpath(dest) + os.sep) and target != os.path.realpath(dest):
                    continue                                   # skip anything trying to escape the folder
                if m.is_dir(): os.makedirs(target, exist_ok=True); continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(m) as s, open(target, "wb") as d: shutil.copyfileobj(s, d, 8 << 20)
        return True
    exe = shutil.which("7z") or shutil.which("7za") or shutil.which("7zr")
    if exe:
        r = subprocess.run([exe, "x", "-y", "-o" + dest, archive], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return r.returncode == 0
    return False

def cue_parts(path):
    base, out = os.path.dirname(path), []
    try:
        for line in open(path, errors="replace"):
            m = re.search(r'FILE\s+"([^"]+)"', line) or re.search(r"FILE\s+(\S+)", line)
            if path.lower().endswith(".gdi"):
                parts = line.split()
                if len(parts) >= 5 and "." in parts[4]: out.append(os.path.join(base, parts[4].strip('"'))); continue
            if m: out.append(os.path.join(base, m.group(1)))
    except OSError:
        pass
    return out

def place(src, system, name=None):
    d = os.path.join(ROMS, system); os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, name or os.path.basename(src))
    if os.path.exists(dst) or os.path.exists(os.path.join(d, ".discs", os.path.basename(dst))): return dst, False
    shutil.move(src, dst); return dst, True

def disc_no(name):
    v = DISC_RE.search(name).group(1)
    return int(v) if v.isdigit() else ord(v.lower()) - 96

def takes_m3u(system):
    try:
        cfg = open("/usr/share/emulationstation/es_systems.cfg", encoding="utf-8", errors="replace").read()
        m = re.search(r"<name>%s</name>.*?<extension>(.*?)</extension>" % re.escape(system), cfg, re.S)
        if m: return ".m3u" in m.group(1).lower()
    except OSError:
        pass
    return system in CD_CHD

def make_m3us(system, _ignored=None):
    # turn "(Disc N)" files into one .m3u per game, including discs that came in separately
    if not takes_m3u(system): return
    root = os.path.join(ROMS, system); hid = os.path.join(root, ".discs")
    def title(n): return DISC_RE.sub("", os.path.splitext(n)[0]).strip()
    loose = {}
    for f in os.listdir(root):
        if os.path.isfile(os.path.join(root, f)) and f.lower().endswith(DISC_EXTS) and DISC_RE.search(f):
            loose.setdefault(title(f), []).append(f)
    hidden = {}
    if os.path.isdir(hid):
        for f in os.listdir(hid):
            if f.lower().endswith(DISC_EXTS) and DISC_RE.search(f): hidden.setdefault(title(f), []).append(f)
    for t, fs in loose.items():
        if len(fs) + len(hidden.get(t, [])) < 2: continue          # only one disc so far
        os.makedirs(hid, exist_ok=True)
        for f in fs:
            dst = os.path.join(hid, f)
            if not os.path.exists(dst): shutil.move(os.path.join(root, f), dst)
        discs = sorted(set(hidden.get(t, []) + fs), key=disc_no)
        with open(os.path.join(root, t + ".m3u"), "w", newline="\n") as m:
            m.write("".join(".discs/" + d + "\n" for d in discs))
        log(f"playlist: {system}/{t}.m3u ({len(discs)} discs)")

TAG_RE = re.compile(r"\(([^()]*)\)|\[([^\[\]]*)\]")
KEEP_TAG = re.compile(r"transl|t[-+]\s?[a-z]{2}|english|hack|patch|unlock|redux|proto|beta|demo|sample|"
                      r"undub|uncensor|retrans|by\b|conversion|fix", re.I)

def game_key(filename):
    """Same game = same title + same 'special' tags (translation/hack/proto...) + same disc.
    Region, revision, [!] etc. are ignored, so (USA) and (U) [!] count as one game."""
    stem = os.path.splitext(os.path.basename(filename))[0]
    if stem.lower().endswith((".tar",)): stem = stem[:-4]
    title = TAG_RE.sub(" ", stem)
    m = re.match(r"^(.*?),\s*(the|a|an)\b(.*)$", title.strip(), re.I)
    if m: title = f"{m.group(2)} {m.group(1)}{m.group(3)}"
    t = re.sub(r"^the\s+", "", title.lower().replace("&", " and ").strip())
    t = re.sub(r"[^a-z0-9]", "", t)
    special, disc = [], None
    for a, b in TAG_RE.findall(stem):
        tag = (a or b).strip()
        d = re.search(r"\b(?:disc|disk|cd)\s*([0-9]+|[a-d])\b", tag, re.I)
        if d: disc = d.group(1).lower(); continue
        if KEEP_TAG.search(tag): special.append(re.sub(r"[^a-z]", "", tag.lower().split(" by ")[0])[:24])
    return (t, tuple(sorted(special)), disc) if t else None

def peek(archive):
    """File names inside an archive, without unpacking it."""
    try:
        if archive.lower().endswith(".zip"):
            with zipfile.ZipFile(archive) as z: return z.namelist()
        exe = shutil.which("7z") or shutil.which("7za") or shutil.which("7zr")
        if exe and archive.lower().endswith((".7z", ".rar")):
            r = subprocess.run([exe, "l", "-slt", archive], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            return [l[7:] for l in r.stdout.splitlines() if l.startswith("Path = ")][1:]
    except Exception:
        pass
    return []

def find_copies(system, filename):
    """Existing games in this system that look like the same game."""
    key = game_key(filename)
    if not key or not system: return []
    root = os.path.join(ROMS, system); out = []
    for folder in (root, os.path.join(root, ".discs")):
        try: names = os.listdir(folder)
        except OSError: continue
        for f in names:
            if f.startswith(".") or f == "gamelist.xml" or f.lower().endswith((".txt", ".xml", ".cfg", ".png", ".jpg")):
                continue
            k = game_key(f)
            if not k: continue
            if key[2] is None and k[2] is not None:          # incoming single disc vs a multi-disc game
                k = (k[0], k[1], None)
            if k == key: out.append(f)
    return sorted(set(out))

GUI_ENV = dict(os.environ, DISPLAY=":0", WAYLAND_DISPLAY="wayland-0", XDG_RUNTIME_DIR="/var/run")
_vdev = [None]
def vdev():
    # a virtual keyboard + mouse on the box, works in every app (wine games too)
    if _vdev[0] is None:
        from evdev import UInput, ecodes as e
        keys = [c for n, c in e.ecodes.items() if n.startswith("KEY_") and isinstance(c, int) and c < 249]
        _vdev[0] = UInput({e.EV_KEY: sorted(set(keys)) + [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE],
                           e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL, e.REL_HWHEEL]}, name="romdrop-remote")
        time.sleep(0.3)                                   # give the desktop a moment to notice it
    return _vdev[0]

KEYS = {"esc": ["KEY_ESC"], "enter": ["KEY_ENTER"], "up": ["KEY_UP"], "down": ["KEY_DOWN"],
        "left": ["KEY_LEFT"], "right": ["KEY_RIGHT"], "tab": ["KEY_TAB"], "space": ["KEY_SPACE"],
        "backspace": ["KEY_BACKSPACE"], "alttab": ["KEY_LEFTALT", "KEY_TAB"], "altf4": ["KEY_LEFTALT", "KEY_F4"]}
CHARS = {" ": "SPACE", "-": "MINUS", "=": "EQUAL", "[": "LEFTBRACE", "]": "RIGHTBRACE", ";": "SEMICOLON",
         "'": "APOSTROPHE", "`": "GRAVE", "\\": "BACKSLASH", ",": "COMMA", ".": "DOT", "/": "SLASH"}
SHIFTED = {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8", "(": "9", ")": "0",
           "_": "-", "+": "=", "{": "[", "}": "]", ":": ";", '"': "'", "~": "`", "|": "\\", "<": ",", ">": ".", "?": "/"}

def _combo(names):
    from evdev import ecodes as e
    ui = vdev(); codes = [e.ecodes[n] for n in names]
    for c in codes: ui.write(e.EV_KEY, c, 1)
    ui.syn()
    for c in reversed(codes): ui.write(e.EV_KEY, c, 0)
    ui.syn(); time.sleep(0.02)

def press(key=None, text=None):
    try:
        if text is not None:
            for ch in text:
                shift = ch.isupper() or ch in SHIFTED
                base = SHIFTED.get(ch, ch.lower())
                name = "KEY_" + (CHARS.get(base) or base.upper())
                _combo((["KEY_LEFTSHIFT"] if shift else []) + [name])
        else:
            _combo(KEYS[key])
        return True, "virtual keyboard"
    except Exception as x:                               # fall back to desktop tools
        xd, wt = shutil.which("xdotool"), shutil.which("wtype")
        names = {"esc": "Escape", "enter": "Return", "up": "Up", "down": "Down", "left": "Left", "right": "Right",
                 "tab": "Tab", "space": "space", "backspace": "BackSpace", "alttab": "alt+Tab", "altf4": "alt+F4"}
        tries = []
        if text is not None:
            if xd: tries.append([xd, "type", "--delay", "40", text])
            if wt: tries.append([wt, text])
        else:
            if xd: tries.append([xd, "key", names[key]])
            if wt and "+" not in names[key]: tries.append([wt, "-k", names[key]])
        for cmd in tries:
            if subprocess.run(cmd, env=GUI_ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                return True, os.path.basename(cmd[0])
        return False, f"couldn't press keys ({x})"

def mouse(dx=0, dy=0, click=None, wheel=0):
    from evdev import ecodes as e
    ui = vdev()
    if dx or dy:
        ui.write(e.EV_REL, e.REL_X, int(dx)); ui.write(e.EV_REL, e.REL_Y, int(dy))
    if wheel: ui.write(e.EV_REL, e.REL_WHEEL, int(wheel))
    ui.syn()
    if click in ("left", "right", "middle"):
        b = {"left": e.BTN_LEFT, "right": e.BTN_RIGHT, "middle": e.BTN_MIDDLE}[click]
        ui.write(e.EV_KEY, b, 1); ui.syn(); time.sleep(0.03); ui.write(e.EV_KEY, b, 0); ui.syn()

def reload_es():
    try: urllib.request.urlopen("http://127.0.0.1:1234/reloadgames", timeout=10).read()
    except Exception: pass

# sorting
def sort_path(path, system_hint, j, hint_text=""):
    """path: a downloaded/dropped file. Returns list of placed files."""
    name = os.path.basename(path); ext = os.path.splitext(name)[1].lower()
    system = system_hint if system_hint and system_hint != "auto" else None
    placed = []
    if not system: system = guess_from_names(hint_text, name)

    # arcade: never unzip
    if ext == ".zip" and system in ARCADE:
        dst, new = place(path, system); return [dst] if new else []

    if ext not in ARCHIVES:
        system = system or guess_from_files([name])
        if not system:
            return None
        if ext in (".cue", ".gdi", ".iso", ".bin") and system in CD_CHD:
            return convert_discs([path], os.path.dirname(path), system)
        dst, new = place(path, system); return [dst] if new else []

    # an archive: look inside
    work = os.path.join(WORK, f"j{j['id']}-{int(time.time()*1000)}")
    if not extract(path, work):
        raise RuntimeError("couldn't open the archive (damaged, or 7z/rar without a 7z tool)")
    files = [os.path.join(r, f) for r, _, fs in os.walk(work) for f in fs]
    if not system:
        top = {os.path.relpath(f, work).split(os.sep)[0] for f in files}
        system = guess_from_names(" ".join(top)) or guess_from_files(files)
    inner_zips = [f for f in files if f.lower().endswith(ARCHIVES)]
    loose = [f for f in files if not f.lower().endswith(ARCHIVES)]

    if not system:
        # one level of nesting with nothing recognisable: try the inner archives one by one
        if inner_zips and not loose:
            out = []
            for z in inner_zips:
                r = sort_path(z, None, j, hint_text + " " + name)
                if r is None: return None
                out += r
            shutil.rmtree(work, ignore_errors=True); os.remove(path); return out
        shutil.rmtree(work, ignore_errors=True); return None

    if system in ARCADE:
        # a pack of arcade sets: keep each set zipped
        if inner_zips:
            for z in inner_zips:
                dst, new = place(z, system)
                if new: placed.append(dst)
            shutil.rmtree(work, ignore_errors=True); os.remove(path); return placed
        dst, new = place(path, system); shutil.rmtree(work, ignore_errors=True)
        return [dst] if new else []

    # nested packs (collection of per-game zips)
    for z in inner_zips:
        if system in CD_CHD or system in RAW_DISC:
            r = sort_path(z, system, j, hint_text); placed += r or []
        else:
            dst, new = place(z, system)               # cartridge games stay zipped
            if new: placed.append(dst)
    if system in CD_CHD:
        placed += convert_discs(loose, work, system)
    else:
        for f in loose:
            e = os.path.splitext(f)[1].lower()
            if e in (".txt", ".nfo", ".url", ".jpg", ".png", ".diz", ".html", ".md", ".pdf"): continue
            dst, new = place(f, system)
            if new: placed.append(dst)
    shutil.rmtree(work, ignore_errors=True)
    if os.path.exists(path): os.remove(path)
    return placed

def convert_discs(files, folder, system):
    chdman = shutil.which("chdman"); out = []
    descs = [f for f in files if f.lower().endswith((".cue", ".gdi"))] or \
            [f for f in files if f.lower().endswith(".iso")]
    used = set()
    for dsc in sorted(descs):
        base = os.path.splitext(os.path.basename(dsc))[0]
        dst = os.path.join(ROMS, system, base + ".chd")
        if os.path.exists(dst) or os.path.exists(os.path.join(ROMS, system, ".discs", base + ".chd")): continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        ok = False
        if chdman:
            r = subprocess.run([chdman, "createcd", "-i", dsc, "-o", dst + ".part", "-f"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            if r.returncode == 0: os.replace(dst + ".part", dst); ok = True; out.append(dst)
            elif os.path.exists(dst + ".part"): os.remove(dst + ".part")
        if not ok:                                   # keep the raw files in their own folder
            d = os.path.join(ROMS, system, base); os.makedirs(d, exist_ok=True)
            for f in [dsc] + cue_parts(dsc):
                if os.path.exists(f): shutil.move(f, os.path.join(d, os.path.basename(f)))
            out.append(d)
        used.add(dsc); used.update(cue_parts(dsc))
    for f in files:                                  # ready-made .chd / .m3u etc.
        if f in used or not os.path.exists(f): continue
        if f.lower().endswith((".chd", ".pbp")):
            dst, new = place(f, system)
            if new: out.append(dst)
    make_m3us(system, [p for p in out if p.endswith(".chd")])
    return out

# downloading
def download(url, j):
    """Download with a long timeout; retries up to 3 times, resuming where it stopped."""
    os.makedirs(WORK, exist_ok=True)
    jd = os.path.join(WORK, f"dl{j['id']}-{int(time.time())}"); os.makedirs(jd, exist_ok=True)
    j["dir"] = jd
    name, dst, got, total, err = None, None, 0, 0, None
    for attempt in range(4):
        try:
            headers = {"User-Agent": "Mozilla/5.0 RomDrop"}
            if got and dst: headers["Range"] = f"bytes={got}-"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=300) as r:
                if name is None:
                    cd = r.headers.get("Content-Disposition", "")
                    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)"?', cd)
                    name = safe_name(m.group(1) if m else os.path.basename(urllib.parse.urlparse(r.geturl()).path))
                    dst = os.path.join(jd, name)
                resumed = got and r.status == 206
                if not resumed: got = 0
                total = (got + int(r.headers.get("Content-Length") or 0)) if r.headers.get("Content-Length") else total
                last = 0
                with open(dst + ".part", "ab" if resumed else "wb") as f:
                    while True:
                        b = r.read(8 << 20)
                        if not b: break
                        f.write(b); got += len(b)
                        if time.time() - last > 1:
                            last = time.time()
                            pct = f"{got*100//total}% of {total/1e6:.0f} MB" if total else f"{got/1e6:.0f} MB"
                            j["status"], j["detail"] = "downloading", pct + (f" (retry {attempt})" if attempt else "")
            if total and got < total: raise IOError(f"connection closed at {got}/{total} bytes")
            os.replace(dst + ".part", dst)
            return dst, name
        except urllib.error.HTTPError as x:
            if 400 <= x.code < 500 and x.code not in (408, 429):
                raise RuntimeError(f"the site said {x.code} {x.reason} - is the link still valid? "
                                   "(links with an expiry time stop working after a while)")
            err = x
            j["status"], j["detail"] = "downloading", f"server problem ({x}); retrying..."
            time.sleep(5 * (attempt + 1))
        except Exception as x:
            err = x
            j["status"], j["detail"] = "downloading", f"connection problem ({x}); retrying..."
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"download failed after retries: {err}")

def worker():
    while True:
        j = work_q.get()
        try:
            if j.get("pending"):                              # "Add anyway" - already downloaded
                path, name, hint = j.pop("pending")
            elif j["src"].startswith(("http://", "https://")):
                setj(j, "downloading")
                path, name = download(j["src"], j)
                hint = urllib.parse.unquote(j["src"])
            else:
                path, name, hint = j["src"], os.path.basename(j["src"]), ""
                j["dir"] = os.path.dirname(path)
            if not j.get("force"):
                sysg = j["system"] if j["system"] not in ("", "auto") else \
                       (guess_from_names(hint, name) or guess_from_files([name]) or
                        guess_from_names(" ".join(peek(path))) or guess_from_files(peek(path)))
                copies = find_copies(sysg, name)
                if copies:
                    j["pending"] = (path, name, hint)
                    setj(j, "already have it?", f"{sysg} already has: " + ", ".join(copies[:3]) +
                         (f" (+{len(copies)-3} more)" if len(copies) > 3 else ""))
                    continue                                  # wait for Add anyway / Skip
            setj(j, "sorting", name)
            placed = sort_path(path, j["system"], j, hint)
            if placed is None:
                os.makedirs(UNSORTED, exist_ok=True)
                if os.path.exists(path): shutil.move(path, os.path.join(UNSORTED, os.path.basename(path)))
                setj(j, "needs a system", f"couldn't tell which console '{name}' is for - it's in "
                     "romdrop/unsorted. Drag it into romdrop/drop/<system> to file it.")
            elif not placed:
                setj(j, "done", f"{name}: already had it, nothing new")
            else:
                systems = sorted({os.path.relpath(p, ROMS).split(os.sep)[0] for p in placed})
                for sy in systems: make_m3us(sy)
                setj(j, "done", f"{len(placed)} game(s) added to {', '.join(systems)}")
                reload_es()
        except Exception as x:
            setj(j, "failed", str(x)[:300]); log(traceback.format_exc())
        finally:
            # clear out this job's download/unpack folder whatever happened
            # (anything worth keeping has already been filed, or moved to unsorted)
            d = j.get("dir")
            if j.get("pending"): d = None                     # keep the file while we wait for an answer
            if d and os.path.realpath(d).startswith(os.path.realpath(WORK) + os.sep):
                shutil.rmtree(d, ignore_errors=True)
            try:
                for d in os.listdir(WORK):
                    p = os.path.join(WORK, d)
                    if os.path.isdir(p) and not os.listdir(p): os.rmdir(p)
            except OSError:
                pass
            work_q.task_done()

def watch_drop():
    """drop/<file> is auto-detected; drop/<system>/<file> goes to that system
    (handy for things in unsorted - just drag them into drop/pcfx etc.)"""
    os.makedirs(DROP, exist_ok=True); sizes = {}
    while True:
        try:
            systems = set(systems_list())
            for sub in systems:                         # make a folder per system so it's easy to find
                if not os.path.isdir(os.path.join(DROP, sub)):
                    try: os.makedirs(os.path.join(DROP, sub))
                    except OSError: pass
            found = []
            for f in os.listdir(DROP):
                p = os.path.join(DROP, f)
                if f.startswith("."): continue
                if os.path.isfile(p): found.append((p, f, None))
                elif os.path.isdir(p) and f in systems:
                    for g in os.listdir(p):
                        q = os.path.join(p, g)
                        if not g.startswith(".") and os.path.isfile(q): found.append((q, g, f))
            for p, f, sysname in found:
                s = os.path.getsize(p)
                if sizes.get(p) == s:                  # size hasn't changed, so the copy's done
                    sizes.pop(p)
                    os.makedirs(WORK, exist_ok=True)
                    jd = os.path.join(WORK, f"drop-{int(time.time()*1000)}"); os.makedirs(jd, exist_ok=True)
                    moved = os.path.join(jd, f)
                    shutil.move(p, moved)
                    j = new_job(moved, sysname or guess_from_names(f) or "auto"); j["src_label"] = f
                else:
                    sizes[p] = s
        except Exception as x:
            log("drop watcher: " + str(x))
        time.sleep(10)

# terminal: runs a shell command on the box (as root, like ssh) and keeps the folder you cd into
term_cwd = ["/userdata"]
term_lock = threading.Lock()
TERM_MARK = "\x00romdrop-end\x00"

def run_term(cmd, timeout=120):
    with term_lock:
        cwd = term_cwd[0] if os.path.isdir(term_cwd[0]) else "/userdata"
        script = f'cd {shlex_quote(cwd)} 2>/dev/null\n{cmd}\n__rc=$?\nprintf "{TERM_MARK.encode("unicode_escape").decode()}%s\\n%s" "$__rc" "$(pwd)"\n'
        try:
            r = subprocess.run(["bash", "-c", script], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=timeout, env=dict(os.environ, TERM="dumb"))
            out = r.stdout.decode(errors="replace")
        except subprocess.TimeoutExpired as x:
            out = (x.stdout or b"").decode(errors="replace") + f"\n[stopped after {timeout} s - for long jobs end the command with >/dev/null 2>&1 &]"
            return out[-65536:], "?", cwd
        rc = "?"
        if TERM_MARK in out:
            out, tail = out.rsplit(TERM_MARK, 1)
            rc, _, newcwd = tail.partition("\n")
            if newcwd and os.path.isdir(newcwd): term_cwd[0] = newcwd
        if len(out) > 65536: out = "[... cut, showing the end]\n" + out[-65536:]
        return out, rc, term_cwd[0]

def shlex_quote(s):
    return "'" + s.replace("'", "'\\''") + "'"

# the web page
PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RomDrop</title>
<link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#1c0b10">
<link rel="apple-touch-icon" href="/icon-180.png"><link rel="icon" href="/icon-192.png">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="RomDrop"><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<style>
:root{--bg:#1c0b10;--card:#2a1218;--ink:#f6e8d0;--mut:#b8949b;--acc:#ff4f7b;--ok:#7bd88f;--bad:#ff6b6b}
body{background:var(--bg);color:var(--ink);font:16px/1.45 system-ui,sans-serif;margin:0;padding:16px;padding-top:max(16px,env(safe-area-inset-top));max-width:760px;margin:auto}
h1{color:var(--acc);margin:.2em 0}.card{background:var(--card);border-radius:12px;padding:14px;margin:14px 0}
textarea,select,button{width:100%;box-sizing:border-box;font:inherit;border-radius:8px;border:1px solid #5a2a35;background:#14070a;color:var(--ink);padding:10px}
textarea{min-height:110px}button{background:var(--acc);color:#1c0b10;font-weight:700;border:0;margin-top:10px;cursor:pointer}
.row{display:flex;gap:10px;align-items:baseline;border-top:1px solid #3a1a22;padding:8px 0}.row:first-child{border:0}
.st{min-width:110px;font-weight:700}
.pad{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:8px}
.touch{margin-top:10px;height:230px;border-radius:12px;border:1px dashed #ff4f7b;background:#14070a;color:#b8949b;
display:flex;align-items:center;justify-content:center;text-align:center;font-size:.85em;padding:10px;touch-action:none;user-select:none}
#files{width:100%;box-sizing:border-box}
input{font:inherit;border-radius:8px;border:1px solid #5a2a35;background:#14070a;color:#f6e8d0;padding:10px}.pad button{margin:0;padding:12px 4px}
.sec{background:#3a1a22!important;color:var(--ink)!important}.already{color:#ffc857}
.tout{background:#14070a;border:1px solid #5a2a35;border-radius:8px;padding:10px;margin:10px 0 0;max-height:340px;overflow:auto;
white-space:pre-wrap;word-break:break-all;font:13px/1.4 ui-monospace,Menlo,Consolas,monospace;color:#f6e8d0}
.ask{display:flex;gap:8px;margin-top:8px}.ask button{margin:0;padding:8px}.ask .skip{background:#3a1a22;color:var(--ink)}.done{color:var(--ok)}.failed,.needs{color:var(--bad)}.mut{color:var(--mut);font-size:.9em;word-break:break-all}
</style></head><body><h1>RomDrop</h1><div class="mut">Paste direct download links, one per line</div>
<form class="card" method="post" action="/add"><textarea name="urls" placeholder="https://..."></textarea>
%PIN%<select name="system">%OPTIONS%</select><button>Download &amp; sort</button></form>
<div class="card"><b>Or upload files from this device</b>
<input type="file" id="files" multiple style="margin:10px 0">
<button type="button" onclick="up()">Upload &amp; sort</button><div id="upmsg" class="mut" style="margin-top:8px"></div></div>
<div class="card"><b>Activity</b>%JOBS%</div>
<div class="card" id="remote"><b>Remote</b> <span class="mut">control the console's screen</span>
<div id="pad" class="touch">touchpad &middot; drag to move &middot; tap to click &middot; two fingers to scroll</div>
<div class="pad"><button data-m="left">Left click</button><button data-m="middle" class="sec">Middle</button><button data-m="right">Right click</button></div>
<div class="pad"><button data-k="esc">Esc</button><button data-k="up">&uarr;</button><button data-k="enter">Enter</button>
<button data-k="left">&larr;</button><button data-k="down">&darr;</button><button data-k="right">&rarr;</button>
<button data-k="tab" class="sec">Tab</button><button data-k="space" class="sec">Space</button><button data-k="backspace" class="sec">&#9003;</button></div>
<div style="display:flex;gap:8px;margin-top:8px"><input id="txt" placeholder="type text on the console" style="flex:1">
<button id="typebtn" style="width:auto;margin:0">Type</button></div>
<div class="pad"><button data-k="reload" class="sec">Refresh games</button><button data-k="restart_es" class="sec">Restart menu</button>
<button data-k="reboot" class="sec">Reboot</button></div>
<div id="rmsg" class="mut" style="margin-top:6px">%REMOTE%</div></div>
%TERMINAL%
<div class="mut">Or copy files into <b>romdrop/drop</b> on the share (or <b>romdrop/drop/&lt;system&gt;</b> to choose the system).</div>
<script>
var busy=false;
function picking(){var f=document.getElementById('files');return f&&f.files&&f.files.length>0}
var lastUse=0;
document.addEventListener('submit',function(){var p=document.querySelector('input[name=pin]');
  document.querySelectorAll('.pinmirror').forEach(function(m){m.value=p?p.value:''})},true);
setInterval(function(){var a=document.activeElement;
  if(!busy&&!picking()&&Date.now()-lastUse>20000&&!(a&&(a.tagName=='TEXTAREA'||a.tagName=='INPUT')))location.reload()},4000);
function pinq(){var p=document.querySelector('input[name=pin]');return p&&p.value?'&pin='+encodeURIComponent(p.value):''}
function post(u,b){b+=pinq();lastUse=Date.now();return fetch(u,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:b})
  .then(function(r){return r.text()}).then(function(t){if(t)document.getElementById('rmsg').textContent=t}).catch(function(){})}
document.querySelectorAll('[data-k]').forEach(function(b){b.onclick=function(){
  if(b.dataset.k=='reboot'&&!confirm('Reboot the console?'))return; post('/remote','k='+b.dataset.k)}});
document.querySelectorAll('[data-m]').forEach(function(b){b.onclick=function(){post('/mouse','click='+b.dataset.m)}});
document.getElementById('typebtn').onclick=function(){var t=document.getElementById('txt');post('/remote','k=type&text='+encodeURIComponent(t.value));t.value=''};
(function(){var pad=document.getElementById('pad'),lx=0,ly=0,ax=0,ay=0,aw=0,moved=0,t0=0,two=false,timer=null;
 function flush(){if(ax||ay||aw){var b='dx='+Math.round(ax)+'&dy='+Math.round(ay)+'&wheel='+aw+pinq();ax=ay=aw=0;
   lastUse=Date.now();fetch('/mouse',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:b}).catch(function(){})}}
 pad.addEventListener('touchstart',function(ev){ev.preventDefault();var t=ev.touches[0];lx=t.clientX;ly=t.clientY;moved=0;t0=Date.now();
   two=ev.touches.length>1;if(!timer)timer=setInterval(flush,33)},{passive:false});
 pad.addEventListener('touchmove',function(ev){ev.preventDefault();var t=ev.touches[0],dx=t.clientX-lx,dy=t.clientY-ly;lx=t.clientX;ly=t.clientY;
   moved+=Math.abs(dx)+Math.abs(dy);
   if(ev.touches.length>1||two){two=true;aw+=dy>3?-1:(dy<-3?1:0)}else{var acc=1+Math.min(Math.abs(dx)+Math.abs(dy),30)/10;ax+=dx*2*acc;ay+=dy*2*acc}},{passive:false});
 pad.addEventListener('touchend',function(ev){ev.preventDefault();if(ev.touches.length)return;flush();clearInterval(timer);timer=null;
   if(!two&&moved<8&&Date.now()-t0<300)post('/mouse','click=left');two=false},{passive:false});
 var down=false;pad.onmousedown=function(e){down=true;lx=e.clientX;ly=e.clientY;if(!timer)timer=setInterval(flush,33)};
 window.onmouseup=function(){down=false};pad.onmousemove=function(e){if(down){ax+=(e.clientX-lx)*2;ay+=(e.clientY-ly)*2;lx=e.clientX;ly=e.clientY}};
})();
(function(){var i=document.getElementById('tcmd');if(!i)return;var o=document.getElementById('tout'),b=document.getElementById('trun'),
 hist=[],hi=0;
 try{var sv=sessionStorage.getItem('rdterm');if(sv)o.textContent=sv;hist=JSON.parse(sessionStorage.getItem('rdhist')||'[]');hi=hist.length;o.scrollTop=o.scrollHeight}catch(e){}
 function keep(){try{sessionStorage.setItem('rdterm',o.textContent.slice(-20000));sessionStorage.setItem('rdhist',JSON.stringify(hist.slice(-50)))}catch(e){}}
 function run(){var c=i.value;if(!c.trim())return;hist.push(c);hi=hist.length;i.value='';busy=true;b.disabled=true;
  o.textContent+=c+'\\n';o.scrollTop=o.scrollHeight;
  fetch('/term',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'cmd='+encodeURIComponent(c)+pinq()})
  .then(function(r){return r.json().catch(function(){return r.text().then(function(t){return {out:t+'\\n',cwd:'?',rc:'?'}})})})
  .then(function(j){o.textContent+=j.out+(j.out&&j.out.slice(-1)!='\\n'?'\\n':'')+(j.rc&&j.rc!='0'?'[exit '+j.rc+']\\n':'')+j.cwd+' $ ';})
  .catch(function(){o.textContent+='[connection dropped]\\n$ '})
  .then(function(){o.scrollTop=o.scrollHeight;keep();busy=false;b.disabled=false;lastUse=Date.now();i.focus()})}
 b.onclick=run;
 i.addEventListener('keydown',function(e){if(e.key=='Enter'){e.preventDefault();run()}
  else if(e.key=='ArrowUp'&&hi>0){e.preventDefault();i.value=hist[--hi]}
  else if(e.key=='ArrowDown'){e.preventDefault();hi=Math.min(hist.length,hi+1);i.value=hist[hi]||''}});
})();
function up(){
  var fs=document.getElementById('files').files, msg=document.getElementById('upmsg');
  if(!fs.length){msg.textContent='Pick a file first.';return}
  var sys=document.querySelector('select[name=system]').value;
  var pin=document.querySelector('input[name=pin]'); pin=pin?pin.value:'';
  busy=true; var i=0;
  (function next(){
    if(i>=fs.length){msg.textContent='Uploaded - sorting now.';busy=false;document.getElementById('files').value='';setTimeout(function(){location.reload()},800);return}
    var f=fs[i], x=new XMLHttpRequest();
    x.open('PUT','/upload?name='+encodeURIComponent(f.name)+'&system='+encodeURIComponent(sys)+'&pin='+encodeURIComponent(pin));
    x.upload.onprogress=function(e){if(e.lengthComputable)msg.textContent='Uploading '+f.name+' ('+(i+1)+'/'+fs.length+'): '+Math.floor(e.loaded*100/e.total)+'%'};
    x.onload=function(){if(x.status==200){i++;next()}else{msg.textContent='Upload failed: '+x.responseText;busy=false}};
    x.onerror=function(){msg.textContent='Upload failed - connection dropped.';busy=false};
    x.send(f);
  })();
}
</script>
</body></html>"""

TERM_CARD = """<div class="card" id="term"><b>Terminal</b> <span class="mut" style="word-break:normal">runs commands on the console, like ssh</span>
<pre id="tout" class="tout">%CWD% $ </pre>
<div style="display:flex;gap:8px;margin-top:8px"><input id="tcmd" placeholder="command" autocapitalize="off" autocorrect="off" spellcheck="false" style="flex:1;font-family:ui-monospace,monospace">
<button id="trun" style="width:auto;margin:0">Run</button></div>
<div class="mut" style="margin-top:6px;word-break:normal">One command at a time, up to 2 minutes each. To leave something running, end it with <code>&gt;/dev/null 2&gt;&amp;1 &amp;</code>. &uarr; / &darr; for history.</div></div>"""

def systems_list():
    try: return sorted(d for d in os.listdir(ROMS) if os.path.isdir(os.path.join(ROMS, d)))
    except OSError: return []

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, body, code=200, ctype="text/html; charset=utf-8"):
        b = body.encode(); self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/manifest.json":
            return self._send(json.dumps({
                "name": "RomDrop", "short_name": "RomDrop", "start_url": "/", "scope": "/",
                "display": "standalone", "background_color": "#1c0b10", "theme_color": "#1c0b10",
                "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                          {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}]}),
                ctype="application/manifest+json")
        m = re.fullmatch(r"/icon-(180|192|512)\.png", self.path)
        if m:
            try:
                b = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"icon-{m.group(1)}.png"), "rb").read()
            except OSError:
                self.send_response(404); self.end_headers(); return
            self.send_response(200); self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "max-age=86400")
            self.end_headers(); self.wfile.write(b); return
        if self.path.startswith("/status"):
            with jobs_lock: return self._send(json.dumps(jobs[-50:]), ctype="application/json")
        opts = '<option value="auto">Auto-detect system</option>' + "".join(
            f'<option value="{html.escape(s)}">{html.escape(s)}</option>' for s in systems_list())
        with jobs_lock: js = list(reversed(jobs[-30:]))
        rows = "".join(
            f'<div class="row"><span class="st {html.escape(j["status"].split()[0])}">{html.escape(j["status"])}</span>'
            f'<span>{html.escape(j.get("src_label") or os.path.basename(urllib.parse.unquote(j["src"])) or j["src"])}'
            f'<br><span class="mut">{html.escape(j["detail"])}</span>'
            + (f'<form method="post" action="/resolve" class="ask"><input type="hidden" name="id" value="{j["id"]}"><input type="hidden" name="pin" class="pinmirror">'
               f'<button name="do" value="add">Add anyway</button><button name="do" value="skip" class="skip">Skip</button></form>'
               if j.get("pending") else "")
            + '</span></div>' for j in js) or \
            '<div class="mut">Nothing yet.</div>'
        pin = ('<input name="pin" type="password" inputmode="numeric" placeholder="PIN" '
               'style="margin-bottom:10px;width:100%;box-sizing:border-box">') if PIN else ""
        self._send(PAGE.replace("%PIN%", pin).replace("%REMOTE%", html.escape(last_remote[0])).replace("%OPTIONS%", opts).replace("%JOBS%", rows)
                   .replace("%TERMINAL%", TERM_CARD.replace("%CWD%", html.escape(term_cwd[0])) if TERMINAL else ""))
    def do_PUT(self):
        if not self.path.startswith("/upload"):
            return self._send("not found", 404, "text/plain")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if PIN and (q.get("pin") or [""])[0].strip() != PIN:
            return self._send("wrong PIN", 403, "text/plain")
        name = safe_name((q.get("name") or ["upload.bin"])[0])
        system = (q.get("system") or ["auto"])[0]
        if system != "auto" and system not in systems_list(): system = "auto"
        n = int(self.headers.get("Content-Length") or 0)
        jd = os.path.join(WORK, f"up-{int(time.time()*1000)}"); os.makedirs(jd, exist_ok=True)
        dst = os.path.join(jd, name)
        try:
            with open(dst + ".part", "wb") as f:
                left = n
                while left > 0:
                    b = self.rfile.read(min(8 << 20, left))
                    if not b: raise IOError("upload cut off")
                    f.write(b); left -= len(b)
            os.replace(dst + ".part", dst)
        except Exception as x:
            shutil.rmtree(jd, ignore_errors=True)
            return self._send(f"upload failed: {x}", 500, "text/plain")
        j = new_job(dst, system); j["src_label"] = name
        log(f"[{j['id']}] uploaded from a browser: {name} ({n/1e6:.0f} MB)")
        return self._send("ok", 200, "text/plain")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        form = urllib.parse.parse_qs(self.rfile.read(n).decode(errors="replace"))
        if PIN and self.path.startswith(("/add", "/remote", "/mouse", "/resolve", "/term")) and \
                (form.get("pin") or [""])[0].strip() != PIN:
            if self.path.startswith("/add"):
                return self._send("<p style='font:18px sans-serif'>Wrong PIN. <a href='/'>Back</a></p>", 403)
            return self._send("wrong PIN - type it in the PIN box at the top first", 403, "text/plain")
        if self.path.startswith("/term"):
            if not TERMINAL:
                return self._send("the terminal is turned off (ROMDROP_TERMINAL=0)", 403, "text/plain")
            cmd = (form.get("cmd") or [""])[0]
            log("terminal: " + cmd[:200])
            out, rc, cwd = run_term(cmd)
            return self._send(json.dumps({"out": out, "rc": rc, "cwd": cwd}), ctype="application/json")
        if self.path.startswith("/mouse"):
            try:
                mouse(int(float((form.get("dx") or ["0"])[0])), int(float((form.get("dy") or ["0"])[0])),
                      (form.get("click") or [None])[0], int(float((form.get("wheel") or ["0"])[0])))
                return self._send("", 200, "text/plain")
            except Exception as x:
                return self._send(f"mouse didn't work: {x}", 200, "text/plain")
        if self.path.startswith("/remote"):
            k = (form.get("k") or [""])[0]; msg = ""
            try:
                if k in KEYS:
                    ok, how = press(k); msg = f"pressed {k}" if ok else how
                elif k == "type":
                    t = (form.get("text") or [""])[0][:300]
                    ok, how = press(text=t); msg = f"typed {len(t)} characters" if ok else how
                elif k == "reload":
                    reload_es(); msg = "game lists refreshed"
                elif k == "restart_es":
                    subprocess.Popen(["batocera-es-swissknife", "--restart"]); msg = "restarting the menu..."
                elif k == "reboot":
                    subprocess.Popen(["reboot"]); msg = "rebooting..."
            except Exception as x:
                msg = f"didn't work: {x}"
            last_remote[0] = time.strftime("%H:%M:%S ") + msg; log("remote: " + msg)
            return self._send(last_remote[0], 200, "text/plain")
        if self.path.startswith("/resolve"):
            jid, do = (form.get("id") or ["0"])[0], (form.get("do") or [""])[0]
            with jobs_lock: j = next((x for x in jobs if str(x["id"]) == jid and x.get("pending")), None)
            if j and do == "add":
                j["force"] = True; setj(j, "queued", "adding anyway"); work_q.put(j)
            elif j and do == "skip":
                path = j.pop("pending")[0]
                d = j.get("dir") or os.path.dirname(path)
                if os.path.realpath(d).startswith(os.path.realpath(WORK) + os.sep): shutil.rmtree(d, ignore_errors=True)
                setj(j, "skipped", "kept the copy you already had")
            self.send_response(303); self.send_header("Location", "/"); self.end_headers(); return
        system = (form.get("system") or ["auto"])[0]
        if system != "auto" and system not in systems_list(): system = "auto"
        for u in (form.get("urls") or [""])[0].split():
            if u.startswith(("http://", "https://")): new_job(u.strip(), system)
        self.send_response(303); self.send_header("Location", "/"); self.end_headers()

def main():
    for d in (BASE, WORK, DROP, UNSORTED): os.makedirs(d, exist_ok=True)
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=watch_drop, daemon=True).start()
    log(f"RomDrop listening on port {PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()

if __name__ == "__main__":
    main()
