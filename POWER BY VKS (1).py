#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║   🚀 PRABHANJAN EXPLOITS HOST BOT v3.1                       ║
║   Unlimited Bot Hosting + Website Hosting + PHP + Ngrok      ║
║   Single-File Build | One Token → Many Bots                  ║
╚══════════════════════════════════════════════════════════════╝
"""
import asyncio, os, sys, logging, subprocess, re, importlib.util
import sqlite3, hashlib, json, zipfile, shutil, getpass, base64, hmac
import html as html_lib, time
from datetime import datetime
from pathlib import Path

# ──────────────────────────────────────────────────────────────
#  🔧 CONFIG — YAHAN SAB TOKENS / IDs / PASSWORDS EDIT KARO
# ──────────────────────────────────────────────────────────────
BOT_TOKEN_DEFAULT       = "9229199849:AAG2rLkGOodCQuTXYiAx3su7D3E2OHg8IhU"
OWNER_ID_DEFAULT        = "6560264437"
ADMIN_ID_DEFAULT        = "6560264437"
ADMIN_PASSWORD_DEFAULT  = "VKS"
YOUR_USERNAME_DEFAULT   = "@VKS_HACKER_57"
UPDATE_CHANNEL_DEFAULT  = "https://t.me/+g5lsQeux_-lkNzRl"
YOUTUBE_CHANNEL_DEFAULT = ""
DEFAULT_PORT            = 5000
MAX_UPLOAD_MB           = 25

# ── Auto-install packages ──────────────────────────────────────
_REQ = {
    "aiogram": "aiogram>=3.22.0,<4.0.0",
    "aiohttp": "aiohttp>=3.12.15,<4.0.0",
    "psutil":  "psutil>=7.1.1,<8.0.0",
}
for _m, _p in _REQ.items():
    if importlib.util.find_spec(_m) is None:
        print(f"[setup] installing {_p} ...", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", _p], check=False)

import psutil
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.storage.memory import MemoryStorage
from aiohttp import web
import aiohttp

# ── Resolve config ─────────────────────────────────────────────
BOT_TOKEN       = os.getenv("BOT_TOKEN", BOT_TOKEN_DEFAULT).strip()
OWNER_ID        = int(os.getenv("OWNER_ID", OWNER_ID_DEFAULT))
ADMIN_ID        = int(os.getenv("ADMIN_ID", ADMIN_ID_DEFAULT))
ADMIN_PASSWORD  = os.getenv("ADMIN_PASSWORD", ADMIN_PASSWORD_DEFAULT).strip()
YOUR_USERNAME   = os.getenv("YOUR_USERNAME", YOUR_USERNAME_DEFAULT).strip()
UPDATE_CHANNEL  = os.getenv("UPDATE_CHANNEL", UPDATE_CHANNEL_DEFAULT).strip()
YOUTUBE_CHANNEL = os.getenv("YOUTUBE_CHANNEL", YOUTUBE_CHANNEL_DEFAULT).strip()

if not BOT_TOKEN:
    BOT_TOKEN = getpass.getpass("Bot token (hidden): ").strip()
if not BOT_TOKEN:
    raise SystemExit("❌ BOT_TOKEN required")

# ── Paths ──────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent.absolute()
UPLOAD_DIR = BASE_DIR / "upload_bots"
DB_DIR     = BASE_DIR / "inf"
DB_PATH    = DB_DIR / "bot_data.db"
UPLOAD_DIR.mkdir(exist_ok=True)
DB_DIR.mkdir(exist_ok=True)

MAX_UPLOAD = MAX_UPLOAD_MB * 1024 * 1024
PHP_ASSETS = {'.php', '.css', '.html', '.htm', '.json', '.txt', '.js',
              '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp',
              '.xml', '.woff', '.woff2', '.ttf', '.map', '.htaccess'}
WEB_ASSETS = {'.html', '.htm', '.css', '.js', '.json', '.png', '.jpg',
              '.jpeg', '.gif', '.svg', '.ico', '.webp', '.txt', '.xml',
              '.woff', '.woff2', '.ttf', '.map'}

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("hostbot")

# ── Globals ────────────────────────────────────────────────────
bot = Bot(token=BOT_TOKEN)
dp  = Dispatcher(storage=MemoryStorage())
BOT_START = datetime.now()

running_scripts = {}   # key → {process, owner, file, type, start, log}
php_projects    = {}   # uid → {...}
web_projects    = {}   # uid → {port, process, dir, url, php}
admin_ids       = {OWNER_ID, ADMIN_ID}
banned_users    = set()
user_files      = {}   # uid → [(name, type, host_id), ...]
bot_locked      = False
stats           = {"uploads": 0, "downloads": 0, "runs": 0}

# ──────────────────────────────────────────────────────────────
#  DATABASE
# ──────────────────────────────────────────────────────────────
def _db():
    return sqlite3.connect(DB_PATH)

def init_db():
    with _db() as conn:
        c = conn.cursor()
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY, name TEXT,
            join_date TEXT, last_active TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS files(
            user_id INTEGER, file_name TEXT, file_type TEXT,
            size INTEGER DEFAULT 0, upload_date TEXT,
            PRIMARY KEY(user_id, file_name))""")
        c.execute("""CREATE TABLE IF NOT EXISTS banned(
            user_id INTEGER PRIMARY KEY, reason TEXT, date TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS admins(
            user_id INTEGER PRIMARY KEY)""")
        c.execute("""CREATE TABLE IF NOT EXISTS stats(
            k TEXT PRIMARY KEY, v INTEGER)""")
        c.execute("INSERT OR IGNORE INTO admins VALUES(?)", (OWNER_ID,))
        if ADMIN_ID != OWNER_ID:
            c.execute("INSERT OR IGNORE INTO admins VALUES(?)", (ADMIN_ID,))
        for k in ("uploads", "downloads", "runs"):
            c.execute("INSERT OR IGNORE INTO stats VALUES(?,0)", (k,))
        conn.commit()

def load_state():
    with _db() as conn:
        c = conn.cursor()
        for (uid,) in c.execute("SELECT user_id FROM banned"):
            banned_users.add(uid)
        for (uid,) in c.execute("SELECT user_id FROM admins"):
            admin_ids.add(uid)
        for uid, fn, ft, _, _ in c.execute("SELECT * FROM files"):
            user_files.setdefault(uid, []).append((fn, ft))
        for k, v in c.execute("SELECT k, v FROM stats"):
            stats[k] = v
    logger.info(f"[load] users_with_files={len(user_files)} banned={len(banned_users)} admins={len(admin_ids)}")

# ──────────────────────────────────────────────────────────────
#  UNIQUE FOLDER / KEY HELPERS (fix "already exists")
# ──────────────────────────────────────────────────────────────
def safe_name(name: str) -> str:
    name = Path(name).name
    name = re.sub(r'[^\w\.\-]', '_', name)
    return name or "file"

def unique_dir(base: Path, name: str) -> Path:
    """Create a unique directory even if name already exists."""
    safe = safe_name(name)
    p = base / safe
    i = 1
    while p.exists():
        p = base / f"{Path(safe).stem}_{i}{Path(safe).suffix}"
        i += 1
    p.mkdir(parents=True, exist_ok=True)
    return p

def unique_file(folder: Path, name: str) -> Path:
    """Return a unique file path inside folder (never overwrites)."""
    safe = safe_name(name)
    p = folder / safe
    i = 1
    while p.exists():
        p = folder / f"{Path(safe).stem}_{i}{Path(safe).suffix}"
        i += 1
    return p

# ──────────────────────────────────────────────────────────────
#  DEPENDENCY INSTALLER
# ──────────────────────────────────────────────────────────────
IMPORT_TO_PIP = {
    'telebot': 'pyTelegramBotAPI', 'telegram': 'python-telegram-bot',
    'pyrogram': 'pyrogram', 'tgcrypto': 'TgCrypto', 'PIL': 'Pillow',
    'cv2': 'opencv-python-headless', 'bs4': 'beautifulsoup4',
    'yaml': 'PyYAML', 'dotenv': 'python-dotenv', 'Crypto': 'pycryptodome',
    'Cryptodome': 'pycryptodomex', 'jwt': 'PyJWT',
    'dateutil': 'python-dateutil', 'discord': 'discord.py',
    'yt_dlp': 'yt-dlp', 'sklearn': 'scikit-learn',
    'websocket': 'websocket-client', 'serial': 'pyserial',
    'requests': 'requests', 'flask': 'flask', 'fastapi': 'fastapi',
    'uvicorn': 'uvicorn', 'django': 'django',
}
STDLIB = set(sys.stdlib_module_names) if hasattr(sys, 'stdlib_module_names') else set()

def extract_imports(path: Path):
    mods = set()
    try:
        text = path.read_text(errors='ignore')
        for m in re.finditer(r'^\s*(?:import|from)\s+([A-Za-z0-9_\.]+)', text, re.M):
            mods.add(m.group(1).split('.')[0])
    except Exception:
        pass
    return mods

def install_deps(path: Path, timeout=120):
    installed, failed = [], []
    for mod in extract_imports(path):
        if mod in STDLIB or mod == '__future__':
            continue
        if importlib.util.find_spec(mod):
            continue
        pkg = IMPORT_TO_PIP.get(mod, mod)
        try:
            r = subprocess.run([sys.executable, "-m", "pip", "install", pkg, "--quiet"],
                               capture_output=True, text=True, timeout=timeout)
            (installed if r.returncode == 0 else failed).append(pkg)
        except Exception:
            failed.append(pkg)
    return installed, failed

# ──────────────────────────────────────────────────────────────
#  PROCESS HELPERS
# ──────────────────────────────────────────────────────────────
def kill_proc(proc, timeout=4):
    if not proc:
        return
    try:
        if proc.poll() is None:
            p = psutil.Process(proc.pid)
            for ch in p.children(recursive=True):
                try: ch.terminate()
                except Exception: pass
            try:
                p.terminate(); p.wait(timeout=timeout)
            except Exception:
                try: p.kill()
                except Exception: pass
    except Exception:
        try: proc.terminate()
        except Exception: pass

def stop_script(key):
    info = running_scripts.get(key)
    if not info:
        return False
    lf = info.get("log")
    if lf and not lf.closed:
        try: lf.close()
        except Exception: pass
    kill_proc(info.get("process"))
    running_scripts.pop(key, None)
    return True

def stop_php(uid, forget=True):
    info = php_projects.get(uid)
    if not info:
        return False
    for k in ("tunnel_process", "bot_process", "web_process"):
        kill_proc(info.get(k))
    for k in ("tunnel_log", "bot_log", "web_log"):
        h = info.get(k)
        try:
            if h and not h.closed: h.close()
        except Exception: pass
    if forget:
        php_projects.pop(uid, None)
    return True

def stop_web(uid, forget=True):
    info = web_projects.get(uid)
    if not info:
        return False
    kill_proc(info.get("process"))
    if forget:
        web_projects.pop(uid, None)
    return True

# ──────────────────────────────────────────────────────────────
#  WEBSITE START (static or PHP) — per-host folder
# ──────────────────────────────────────────────────────────────
def _stage_assets(uid: int, host_id: str, subdir: str):
    src = UPLOAD_DIR / str(uid)
    dst = src / f"{subdir}_{host_id}"
    dst.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.is_file() and f.suffix.lower() in (PHP_ASSETS | WEB_ASSETS):
            shutil.copy2(f, dst / f.name)
    return dst

async def start_web_project(uid: int, host_id: str):
    folder = _stage_assets(uid, host_id, "website")
    if not any(folder.iterdir()):
        raise RuntimeError("website folder khali hai")
    port = 30000 + (uid % 10000) + (abs(hash(host_id)) % 5000)
    logf = open(UPLOAD_DIR / str(uid) / f"web_{host_id}.log", "a", encoding="utf-8")
    has_php = any(f.suffix.lower() == '.php' for f in folder.iterdir())
    if has_php and shutil.which("php"):
        cmd = ["php", "-S", f"0.0.0.0:{port}", "-t", str(folder)]
    else:
        cmd = [sys.executable, "-m", "http.server", str(port), "--directory", str(folder)]
    proc = subprocess.Popen(cmd, cwd=str(folder), stdout=logf, stderr=logf,
                            stdin=subprocess.DEVNULL, start_new_session=True)
    await asyncio.sleep(1.2)
    if proc.poll() is not None:
        logf.close()
        raise RuntimeError("web server start nahi hua")
    host = os.getenv("PUBLIC_HOST", "localhost")
    web_projects[(uid, host_id)] = {
        "port": port, "process": proc, "log": logf, "dir": str(folder),
        "url": f"http://{host}:{port}", "php": has_php,
        "started": datetime.now(), "owner": uid, "host_id": host_id,
    }
    return web_projects[(uid, host_id)]

# ──────────────────────────────────────────────────────────────
#  TELEGRAM KEYBOARDS
# ──────────────────────────────────────────────────────────────
def main_kb(uid):
    rows = [
        [InlineKeyboardButton(text="📢 Updates", url=UPDATE_CHANNEL)],
        [InlineKeyboardButton(text="📤 Upload File", callback_data="upload"),
         InlineKeyboardButton(text="📁 My Files", callback_data="files")],
        [InlineKeyboardButton(text="🌐 Host Website", callback_data="web_host"),
         InlineKeyboardButton(text="🐘 PHP + Ngrok", callback_data="php_host")],
        [InlineKeyboardButton(text="🔍 Search", callback_data="search"),
         InlineKeyboardButton(text="⚡ Speed", callback_data="speed")],
        [InlineKeyboardButton(text="📊 My Stats", callback_data="stats")],
    ]
    if uid in admin_ids:
        rows.append([InlineKeyboardButton(text="👑 Admin Panel", callback_data="admin")])
    rows.append([InlineKeyboardButton(text="💬 Contact", url=f"https://t.me/{YOUR_USERNAME.lstrip('@')}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def admin_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏱ Uptime", callback_data="adm_uptime"),
         InlineKeyboardButton(text="👥 Users", callback_data="adm_users")],
        [InlineKeyboardButton(text="📁 All Files", callback_data="adm_files"),
         InlineKeyboardButton(text="🤖 Running", callback_data="adm_running")],
        [InlineKeyboardButton(text="🔒 Lock/Unlock", callback_data="adm_lock"),
         InlineKeyboardButton(text="📢 Broadcast", callback_data="adm_cast")],
        [InlineKeyboardButton(text="🏠 Main Menu", callback_data="main_menu")],
    ])

# ──────────────────────────────────────────────────────────────
#  /start
# ──────────────────────────────────────────────────────────────
@dp.message(Command("start"))
async def cmd_start(m: types.Message):
    uid = m.from_user.id
    if uid in banned_users:
        return await m.answer("🚫 You are banned.")
    with _db() as conn:
        c = conn.cursor()
        now = datetime.now().isoformat()
        c.execute("INSERT INTO users(user_id,name,join_date,last_active) VALUES(?,?,?,?) "
                  "ON CONFLICT(user_id) DO UPDATE SET last_active=?, name=?",
                  (uid, m.from_user.full_name, now, now, now, m.from_user.full_name))
        conn.commit()
    txt = (f"╔══════════════════════╗\n"
           f"  🚀 <b>PRABHANJAN HOST BOT</b> 🚀\n"
           f"╚══════════════════════╝\n\n"
           f"👋 Welcome, <b>{m.from_user.full_name}</b>\n"
           f"🆔 ID: <code>{uid}</code>\n\n"
           f"📦 <b>Features:</b>\n"
           f"• 🤖 Bot Hosting (.py / .js / .zip)\n"
           f"• 🌐 Website Hosting (HTML/CSS/JS/PHP)\n"
           f"• 🐘 PHP + Ngrok\n"
           f"• 📁 File Manager\n"
           f"• 📊 Live Stats\n\n"
           f"📢 {UPDATE_CHANNEL}")
    await m.answer(txt, reply_markup=main_kb(uid), parse_mode="HTML")

@dp.callback_query(F.data == "main_menu")
async def cb_main(cb: types.CallbackQuery):
    await cb.message.edit_text("🏠 <b>Main Menu</b>", reply_markup=main_kb(cb.from_user.id), parse_mode="HTML")
    await cb.answer()

# ──────────────────────────────────────────────────────────────
#  UPLOAD (unique file — never overwrites)
# ──────────────────────────────────────────────────────────────
@dp.callback_query(F.data == "upload")
async def cb_upload(cb: types.CallbackQuery):
    await cb.message.edit_text(
        "📤 <b>Upload File</b>\n\n"
        "Send me:\n• 🐍 <code>.py</code> — Python bot\n"
        "• 🟨 <code>.js</code> — Node.js bot\n"
        "• 🌐 <code>.html / .css / .php</code> — website\n"
        "• 📦 <code>.zip</code> — project archive\n\n"
        "Same file name dobara upload karne par auto-rename ho jayega — koi 'already exists' error nahi.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Back", callback_data="main_menu")]]),
        parse_mode="HTML")
    await cb.answer()

@dp.message(F.document)
async def handle_doc(m: types.Message):
    uid = m.from_user.id
    if uid in banned_users:
        return await m.answer("🚫 Banned.")
    doc = m.document
    fname = Path(doc.file_name or "upload.bin").name
    if not fname or fname in (".", "..") or len(fname) > 180:
        return await m.answer("❌ Invalid file name.")
    ext = Path(fname).suffix.lower()
    allowed = {'.py', '.js', '.php', '.zip'} | PHP_ASSETS | WEB_ASSETS
    if ext not in allowed:
        return await m.answer("❌ Supported: .py, .js, .php, .zip, and web assets.")
    if doc.file_size and doc.file_size > MAX_UPLOAD:
        return await m.answer(f"❌ Max size {MAX_UPLOAD_MB} MB.")

    user_dir = UPLOAD_DIR / str(uid)
    user_dir.mkdir(exist_ok=True)
    target = unique_file(user_dir, fname)          # ← never overwrites
    real_name = target.name

    msg = await m.answer(f"📥 Downloading <code>{real_name}</code> ...", parse_mode="HTML")
    try:
        await bot.download(doc, destination=target)
        user_files.setdefault(uid, []).append((real_name, ext[1:]))
        with _db() as conn:
            conn.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)",
                         (uid, real_name, ext[1:], doc.file_size or 0,
                          datetime.now().isoformat()))
            conn.execute("UPDATE stats SET v=v+1 WHERE k='uploads'")
            conn.commit()
        stats["uploads"] += 1

        if ext == '.zip':
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📦 Extract ZIP", callback_data=f"zip:{real_name}")],
                [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]])
        elif ext in WEB_ASSETS or ext == '.php':
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🌐 Host Website", callback_data="web_host")],
                [InlineKeyboardButton(text="🐘 PHP + Ngrok", callback_data="php_host")],
                [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]])
        else:
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="▶️ Run Now", callback_data=f"run:{real_name}")],
                [InlineKeyboardButton(text="📁 My Files", callback_data="files"),
                 InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]])
        await msg.edit_text(
            f"✅ <b>Uploaded!</b>\n\n📄 <code>{real_name}</code>\n"
            f"💾 {doc.file_size/1024:.1f} KB\n"
            f"📦 Type: <b>{ext[1:].upper()}</b>",
            reply_markup=kb, parse_mode="HTML")
    except Exception as e:
        logger.exception(e)
        await msg.edit_text(f"❌ Upload failed: {e}")

# ──────────────────────────────────────────────────────────────
#  FILES LIST / RUN / LOGS / DELETE
# ──────────────────────────────────────────────────────────────
@dp.callback_query(F.data == "files")
async def cb_files(cb: types.CallbackQuery):
    uid = cb.from_user.id
    fl = user_files.get(uid, [])
    if not fl:
        return await cb.message.edit_text("📁 <b>No files yet.</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📤 Upload", callback_data="upload")],
                [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]]),
            parse_mode="HTML")
    txt = "📁 <b>Your Files:</b>\n\n"
    btns = []
    for i, (n, t) in enumerate(fl, 1):
        icon = {"py":"🐍","js":"🟨","php":"🐘","zip":"📦"}.get(t, "🌐")
        txt += f"{i}. {icon} <code>{n}</code>\n"
        btns.append([InlineKeyboardButton(text=f"▶️ {n[:15]}", callback_data=f"run:{n}"),
                     InlineKeyboardButton(text="🗑", callback_data=f"del:{n}")])
    btns.append([InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")])
    await cb.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=btns), parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data.startswith("run:"))
async def cb_run(cb: types.CallbackQuery):
    uid = cb.from_user.id
    fname = cb.data.split(":", 1)[1]
    user_dir = UPLOAD_DIR / str(uid)
    path = user_dir / fname
    if not path.exists():
        return await cb.answer("File missing!", show_alert=True)
    key = f"{uid}_{fname}"
    if key in running_scripts:
        return await cb.answer("Already running!", show_alert=True)
    ext = path.suffix.lower()
    if ext not in ('.py', '.js'):
        return await cb.answer("Only .py / .js can run. Website ke liye 'Host Website' use karo.", show_alert=True)
    try:
        logf = open(user_dir / f"{path.stem}.log", "w")
        if ext == '.py':
            await cb.message.answer("📦 Installing dependencies...")
            inst, fail = install_deps(path)
            if inst: logf.write(f"[deps] installed: {', '.join(inst)}\n")
            if fail: logf.write(f"[deps] failed: {', '.join(fail)}\n")
            logf.flush()
            proc = subprocess.Popen([sys.executable, str(path)], cwd=str(user_dir),
                                    stdout=logf, stderr=logf)
        else:
            if not shutil.which("node"):
                logf.close()
                return await cb.answer("Node.js not installed!", show_alert=True)
            proc = subprocess.Popen(["node", str(path)], cwd=str(user_dir),
                                    stdout=logf, stderr=logf)
        running_scripts[key] = {"process": proc, "owner": uid, "file": fname,
                                "type": ext[1:], "start": datetime.now(), "log": logf}
        with _db() as conn:
            conn.execute("UPDATE stats SET v=v+1 WHERE k='runs'"); conn.commit()
        stats["runs"] += 1
        await cb.answer(f"✅ Started (PID {proc.pid})", show_alert=True)
        await cb.message.answer(
            f"🟢 <b>{fname}</b> started\nPID: <code>{proc.pid}</code>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📋 Output", callback_data=f"log:{fname}")],
                [InlineKeyboardButton(text="🛑 Stop", callback_data=f"stop:{key}")]]),
            parse_mode="HTML")
    except Exception as e:
        logger.exception(e)
        await cb.answer(f"Error: {e}", show_alert=True)

@dp.callback_query(F.data.startswith("log:"))
async def cb_log(cb: types.CallbackQuery):
    uid = cb.from_user.id
    fname = cb.data.split(":", 1)[1]
    logp = UPLOAD_DIR / str(uid) / f"{Path(fname).stem}.log"
    if not logp.exists():
        return await cb.answer("No log found.", show_alert=True)
    txt = logp.read_text(errors="replace").strip()
    if not txt: txt = "(no output yet)"
    if len(txt) > 3500: txt = "...(truncated)...\n" + txt[-3500:]
    await cb.message.answer(f"📋 <b>Log:</b> <code>{fname}</code>\n\n<pre>{txt}</pre>",
                            parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data.startswith("stop:"))
async def cb_stop(cb: types.CallbackQuery):
    key = cb.data.split(":", 1)[1]
    ok = stop_script(key)
    await cb.answer("✅ Stopped" if ok else "Not running", show_alert=True)

@dp.callback_query(F.data.startswith("del:"))
async def cb_del(cb: types.CallbackQuery):
    uid = cb.from_user.id
    fname = cb.data.split(":", 1)[1]
    p = UPLOAD_DIR / str(uid) / fname
    try:
        if p.exists(): p.unlink()
        if uid in user_files:
            user_files[uid] = [x for x in user_files[uid] if x[0] != fname]
        with _db() as conn:
            conn.execute("DELETE FROM files WHERE user_id=? AND file_name=?", (uid, fname))
            conn.commit()
        await cb.answer("🗑 Deleted", show_alert=True)
        await cb_files(cb)
    except Exception as e:
        await cb.answer(f"Error: {e}", show_alert=True)

# ──────────────────────────────────────────────────────────────
#  ZIP EXTRACT — multiple times, unique folders
# ──────────────────────────────────────────────────────────────
@dp.callback_query(F.data.startswith("zip:"))
async def cb_zip(cb: types.CallbackQuery):
    uid = cb.from_user.id
    fname = cb.data.split(":", 1)[1]
    zp = UPLOAD_DIR / str(uid) / fname
    if not zp.exists() or not zipfile.is_zipfile(zp):
        return await cb.answer("Invalid ZIP!", show_alert=True)
    try:
        folder = zp.parent
        # unique extract folder so existing files never clash
        extract_dir = unique_dir(folder, f"extract_{Path(fname).stem}")
        with zipfile.ZipFile(zp) as z:
            z.extractall(extract_dir)
            names = z.namelist()
        added = 0
        with _db() as conn:
            for n in names:
                if n.endswith('/'): continue
                ext = Path(n).suffix.lower()
                if ext in ({'.py', '.js', '.php'} | PHP_ASSETS | WEB_ASSETS):
                    nm = Path(n).name
                    src = extract_dir / n
                    dst = unique_file(folder, nm)
                    if src.exists() and not dst.exists():
                        shutil.copy2(src, dst)
                    user_files.setdefault(uid, []).append((dst.name, ext[1:]))
                    conn.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)",
                                 (uid, dst.name, ext[1:], dst.stat().st_size,
                                  datetime.now().isoformat()))
                    added += 1
            conn.commit()
        await cb.message.edit_text(
            f"✅ <b>Extracted!</b>\n\n{added} files registered.\n"
            f"ZIP ke saare files unique names me save huye.\n"
            f"Same ZIP ko dobara extract karo — phir bhi kaam karega!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📁 My Files", callback_data="files")],
                [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]]),
            parse_mode="HTML")
    except Exception as e:
        logger.exception(e)
        await cb.answer(f"ZIP error: {e}", show_alert=True)

# ──────────────────────────────────────────────────────────────
#  WEBSITE HOST (multiple hosts allowed per user)
# ──────────────────────────────────────────────────────────────
@dp.callback_query(F.data == "web_host")
async def cb_web_host(cb: types.CallbackQuery):
    uid = cb.from_user.id
    my_hosts = [k for k in web_projects if k[0] == uid]
    if my_hosts:
        txt = "🌐 <b>Your Websites</b>\n\n"
        btns = []
        for k in my_hosts:
            info = web_projects[k]
            txt += f"• {info['url']} ({info['host_id']})\n"
            btns.append([InlineKeyboardButton(text=f"🛑 Stop {info['host_id']}",
                                              callback_data=f"web_stop:{info['host_id']}")])
        btns.append([InlineKeyboardButton(text="➕ New Host", callback_data="web_new")])
        btns.append([InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")])
        return await cb.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=btns),
                                          parse_mode="HTML")
    folder = UPLOAD_DIR / str(uid)
    has_web = any(f.suffix.lower() in (WEB_ASSETS | {'.php'})
                  for f in folder.iterdir() if f.is_file())
    if not has_web:
        return await cb.message.edit_text(
            "❌ <b>No website files found!</b>\n\n"
            "Upload <code>index.html</code> or <code>index.php</code> first.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📤 Upload", callback_data="upload")],
                [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]]),
            parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data == "web_new")
async def cb_web_new(cb: types.CallbackQuery):
    uid = cb.from_user.id
    host_id = f"w{int(time.time())}"
    try:
        msg = await cb.message.answer("🌐 Starting website...")
        info = await start_web_project(uid, host_id)
        await msg.edit_text(
            f"✅ <b>Website Live!</b>\n\n"
            f"🌐 URL: {info['url']}\n"
            f"🔧 Port: <code>{info['port']}</code>\n"
            f"🆔 Host ID: <code>{host_id}</code>\n"
            f"⚙️ Type: {'PHP' if info['php'] else 'Static HTML'}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🛑 Stop", callback_data=f"web_stop:{host_id}")],
                [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]]),
            parse_mode="HTML")
    except Exception as e:
        await cb.message.answer(f"❌ Failed: {e}")
    await cb.answer()

@dp.callback_query(F.data.startswith("web_stop:"))
async def cb_web_stop(cb: types.CallbackQuery):
    host_id = cb.data.split(":", 1)[1]
    ok = stop_web((cb.from_user.id, host_id))
    await cb.answer("🛑 Stopped" if ok else "Not running", show_alert=True)
    await cb.message.edit_text("🌐 Website stopped.", reply_markup=main_kb(cb.from_user.id))

# ──────────────────────────────────────────────────────────────
#  PHP + NGROK
# ──────────────────────────────────────────────────────────────
@dp.callback_query(F.data == "php_host")
async def cb_php_host(cb: types.CallbackQuery):
    uid = cb.from_user.id
    if uid not in admin_ids:
        return await cb.answer("PHP hosting admin/owner only!", show_alert=True)
    folder = UPLOAD_DIR / str(uid) / "php_project"
    folder.mkdir(parents=True, exist_ok=True)
    for f in (UPLOAD_DIR / str(uid)).iterdir():
        if f.is_file() and f.suffix.lower() in PHP_ASSETS:
            shutil.copy2(f, folder / f.name)
    if not list(folder.glob("*.php")):
        return await cb.answer("Pehle .php files upload karo!", show_alert=True)
    await cb.message.answer(
        "🔐 <b>Ngrok Setup</b>\n\n"
        "Apna ngrok <b>authtoken</b> bhejo (private chat me).\n"
        "Token memory me rahega, save nahi hoga.",
        parse_mode="HTML")
    await cb.answer()

# ──────────────────────────────────────────────────────────────
#  SPEED / STATS / SEARCH
# ──────────────────────────────────────────────────────────────
@dp.callback_query(F.data == "speed")
async def cb_speed(cb: types.CallbackQuery):
    t0 = datetime.now()
    await cb.answer("⚡")
    ms = (datetime.now() - t0).total_seconds() * 1000
    await cb.message.edit_text(
        f"⚡ <b>Speed Test</b>\n\n"
        f"Response: <b>{ms:.2f} ms</b>\n"
        f"CPU: {psutil.cpu_percent()}%\n"
        f"RAM: {psutil.virtual_memory().percent}%",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Again", callback_data="speed")],
            [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]]),
        parse_mode="HTML")

@dp.callback_query(F.data == "stats")
async def cb_stats(cb: types.CallbackQuery):
    uid = cb.from_user.id
    my_web = [k for k in web_projects if k[0] == uid]
    await cb.message.edit_text(
        f"📊 <b>Your Stats</b>\n\n"
        f"🆔 ID: <code>{uid}</code>\n"
        f"📁 Files: {len(user_files.get(uid, []))}\n"
        f"▶️ Running: {sum(1 for k in running_scripts if k.startswith(f'{uid}_'))}\n"
        f"🌐 Websites: {len(my_web)}\n\n"
        f"📤 Uploads: {stats['uploads']}\n"
        f"▶️ Runs: {stats['runs']}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]]),
        parse_mode="HTML")

@dp.callback_query(F.data == "search")
async def cb_search(cb: types.CallbackQuery):
    await cb.message.edit_text(
        "🔍 Use: <code>/search filename</code>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Menu", callback_data="main_menu")]]),
        parse_mode="HTML")

@dp.message(Command("search"))
async def cmd_search(m: types.Message):
    uid = m.from_user.id
    parts = m.text.split(maxsplit=1)
    if len(parts) < 2:
        return await m.answer("Usage: /search filename")
    term = parts[1].lower()
    matches = [f for f in user_files.get(uid, []) if term in f[0].lower()]
    if not matches:
        return await m.answer(f"🔍 No files match '<code>{term}</code>'", parse_mode="HTML")
    txt = f"🔍 <b>Found {len(matches)}:</b>\n\n"
    for n, t in matches:
        icon = {"py":"🐍","js":"🟨","php":"🐘","zip":"📦"}.get(t, "🌐")
        txt += f"{icon} <code>{n}</code>\n"
    await m.answer(txt, parse_mode="HTML")

# ──────────────────────────────────────────────────────────────
#  ADMIN PANEL (Telegram)
# ──────────────────────────────────────────────────────────────
@dp.callback_query(F.data == "admin")
async def cb_admin(cb: types.CallbackQuery):
    if cb.from_user.id not in admin_ids:
        return await cb.answer("❌ Admin only!", show_alert=True)
    await cb.message.edit_text("👑 <b>Admin Panel</b>", reply_markup=admin_kb(), parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data == "adm_uptime")
async def cb_uptime(cb: types.CallbackQuery):
    if cb.from_user.id not in admin_ids:
        return await cb.answer("Admin only!", show_alert=True)
    d = datetime.now() - BOT_START
    h, r = divmod(d.seconds, 3600); mi, s = divmod(r, 60)
    await cb.message.edit_text(
        f"⏱ <b>Uptime</b>\n\n{d.days}d {h}h {mi}m {s}s",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Back", callback_data="admin")]]),
        parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data == "adm_users")
async def cb_users(cb: types.CallbackQuery):
    if cb.from_user.id not in admin_ids:
        return await cb.answer("Admin only!", show_alert=True)
    with _db() as conn:
        rows = conn.execute("SELECT user_id, name FROM users ORDER BY last_active DESC LIMIT 20").fetchall()
    txt = f"👥 <b>Users ({len(rows)})</b>\n\n"
    for uid, nm in rows:
        txt += f"• <code>{uid}</code> — {nm or '?'}\n"
    await cb.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Back", callback_data="admin")]]), parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data == "adm_files")
async def cb_allfiles(cb: types.CallbackQuery):
    if cb.from_user.id not in admin_ids:
        return await cb.answer("Admin only!", show_alert=True)
    with _db() as conn:
        rows = conn.execute("SELECT user_id, file_name, file_type FROM files ORDER BY upload_date DESC LIMIT 30").fetchall()
    txt = f"📁 <b>All Files ({len(rows)})</b>\n\n"
    for u, fn, ft in rows:
        txt += f"• <code>{u}</code> — {fn} ({ft})\n"
    await cb.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Back", callback_data="admin")]]), parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data == "adm_running")
async def cb_running(cb: types.CallbackQuery):
    if cb.from_user.id not in admin_ids:
        return await cb.answer("Admin only!", show_alert=True)
    if not running_scripts:
        txt = "🤖 <b>No scripts running.</b>"
    else:
        txt = f"🤖 <b>Running ({len(running_scripts)})</b>\n\n"
        for k, v in running_scripts.items():
            txt += f"• <code>{v['file']}</code> (UID {v['owner']}) PID {v['process'].pid}\n"
    await cb.message.edit_text(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Back", callback_data="admin")]]), parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data == "adm_lock")
async def cb_lock(cb: types.CallbackQuery):
    global bot_locked
    if cb.from_user.id not in admin_ids:
        return await cb.answer("Admin only!", show_alert=True)
    bot_locked = not bot_locked
    await cb.answer(f"🔒 {'LOCKED' if bot_locked else 'UNLOCKED'}", show_alert=True)

@dp.callback_query(F.data == "adm_cast")
async def cb_cast(cb: types.CallbackQuery):
    if cb.from_user.id not in admin_ids:
        return await cb.answer("Admin only!", show_alert=True)
    await cb.message.edit_text(
        "📢 Use: <code>/broadcast message</code>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Back", callback_data="admin")]]),
        parse_mode="HTML")
    await cb.answer()

@dp.message(Command("broadcast"))
async def cmd_broadcast(m: types.Message):
    if m.from_user.id not in admin_ids:
        return
    txt = m.text.replace("/broadcast", "", 1).strip()
    if not txt:
        return await m.answer("Usage: /broadcast message")
    with _db() as conn:
        uids = [r[0] for r in conn.execute("SELECT user_id FROM users").fetchall()]
    ok = 0
    for uid in uids:
        if uid in banned_users: continue
        try:
            await bot.send_message(uid, f"📢 <b>Announcement:</b>\n\n{txt}", parse_mode="HTML")
            ok += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await m.answer(f"✅ Sent to {ok}/{len(uids)} users")

# ──────────────────────────────────────────────────────────────
#  WEB SERVER (Landing + Admin Dashboard)
# ──────────────────────────────────────────────────────────────
def _auth_ok(req):
    if not ADMIN_PASSWORD:
        return True
    h = req.headers.get("Authorization", "")
    if not h.startswith("Basic "):
        return False
    try:
        pwd = base64.b64decode(h[6:]).decode().partition(":")[2]
    except Exception:
        return False
    return hmac.compare_digest(pwd.encode(), ADMIN_PASSWORD.encode())

def _deny():
    return web.Response(status=401,
        headers={"WWW-Authenticate": 'Basic realm="Admin"'},
        text="Login required")

async def admin_api(req):
    if not _auth_ok(req): return _deny()
    with _db() as conn:
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        files = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
    return web.json_response({
        "users": users, "files": files, "running": len(running_scripts),
        "websites": len(web_projects), "php": len(php_projects),
        "banned": len(banned_users), "stats": stats,
        "uptime": str(datetime.now() - BOT_START),
    })

async def admin_files_api(req):
    if not _auth_ok(req): return _deny()
    with _db() as conn:
        rows = conn.execute("SELECT user_id, file_name, file_type, size, upload_date FROM files ORDER BY upload_date DESC").fetchall()
    return web.json_response([
        {"uid": r[0], "name": r[1], "type": r[2], "size": r[3], "date": r[4]}
        for r in rows
    ])

async def admin_download(req):
    if not _auth_ok(req): return _deny()
    try:
        uid = int(req.match_info["uid"])
        fname = req.match_info["fname"]
    except Exception:
        return web.Response(status=400, text="Bad request")
    if "/" in fname or "\\" in fname or ".." in fname:
        return web.Response(status=400, text="Invalid filename")
    path = UPLOAD_DIR / str(uid) / fname
    if not path.exists():
        return web.Response(status=404, text="File not found")
    return web.FileResponse(path, headers={
        "Content-Disposition": f'attachment; filename="{fname}"'
    })

async def admin_action(req):
    global bot_locked
    if not _auth_ok(req): return _deny()
    try:
        d = await req.json()
    except Exception:
        return web.json_response({"ok": False, "msg": "Invalid JSON"}, status=400)
    act = d.get("action")
    if act == "lock":
        bot_locked = not bot_locked
        return web.json_response({"ok": True, "msg": f"Bot {'LOCKED' if bot_locked else 'UNLOCKED'}"})
    if act == "stop_all":
        n = sum(1 for k in list(running_scripts.keys()) if stop_script(k))
        return web.json_response({"ok": True, "msg": f"Stopped {n} bots"})
    if act == "ban":
        try: uid = int(d["user_id"])
        except Exception: return web.json_response({"ok": False, "msg": "Bad user_id"})
        if uid in admin_ids:
            return web.json_response({"ok": False, "msg": "Cannot ban admin"})
        banned_users.add(uid)
        with _db() as conn:
            conn.execute("INSERT OR REPLACE INTO banned VALUES(?,?,?)",
                         (uid, d.get("reason", "Banned"), datetime.now().isoformat()))
            conn.commit()
        return web.json_response({"ok": True, "msg": f"{uid} banned"})
    if act == "unban":
        try: uid = int(d["user_id"])
        except Exception: return web.json_response({"ok": False, "msg": "Bad user_id"})
        banned_users.discard(uid)
        with _db() as conn:
            conn.execute("DELETE FROM banned WHERE user_id=?", (uid,))
            conn.commit()
        return web.json_response({"ok": True, "msg": f"{uid} unbanned"})
    if act == "broadcast":
        txt = (d.get("text") or "").strip()
        if not txt: return web.json_response({"ok": False, "msg": "Empty"})
        async def _bc():
            with _db() as conn:
                uids = [r[0] for r in conn.execute("SELECT user_id FROM users").fetchall()]
            for uid in uids:
                if uid in banned_users: continue
                try:
                    await bot.send_message(uid, f"📢 {txt}")
                    await asyncio.sleep(0.05)
                except Exception: pass
        asyncio.create_task(_bc())
        return web.json_response({"ok": True, "msg": "Broadcast started"})
    return web.json_response({"ok": False, "msg": "Unknown action"})

ADMIN_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Admin Dashboard</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:#0b0f17;color:#e6edf3}
nav{background:#111826;padding:14px 20px;border-bottom:1px solid #1f2a3d;display:flex;justify-content:space-between}
nav b{color:#58a6ff}.wrap{max-width:1200px;margin:20px auto;padding:0 20px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:20px}
.card{background:#111826;border:1px solid #1f2a3d;border-radius:10px;padding:16px}
.card .n{font-size:26px;font-weight:700}.card .l{color:#8b949e;font-size:13px;margin-top:4px}
.box{background:#111826;border:1px solid #1f2a3d;border-radius:10px;padding:16px;margin-bottom:16px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:8px;text-align:left;border-bottom:1px solid #1f2a3d}
th{color:#8b949e}button{background:#21262d;color:#e6edf3;border:1px solid #30363d;border-radius:6px;padding:6px 10px;cursor:pointer;font-size:12px}
button.r{background:#da3633;border-color:#da3633}button.g{background:#238636;border-color:#238636}button.b{background:#1f6feb;border-color:#1f6feb}
input,textarea{background:#0b0f17;color:#e6edf3;border:1px solid #30363d;border-radius:6px;padding:8px;width:100%}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}.row input{flex:1;min-width:120px}
a{color:#58a6ff;text-decoration:none}.tag{padding:2px 8px;border-radius:20px;font-size:11px;background:#12361f;color:#3fb950}
</style></head><body>
<nav><b>🚀 Admin Dashboard</b><span><a href="/">← Website</a></span></nav>
<div class="wrap">
<div class="grid" id="stats"></div>
<div class="box"><b>📁 All Uploaded Files</b><div id="files"></div></div>
<div class="box"><b>📢 Broadcast</b>
<div class="row"><input id="bc" placeholder="Message..."><button class="b" onclick="doBroadcast()">Send</button></div></div>
<div class="box"><b>🔒 Bot Control</b>
<div class="row"><button class="r" onclick="doAct('lock')">Lock/Unlock Bot</button>
<button class="r" onclick="doAct('stop_all')">Stop All Scripts</button></div></div>
<div class="box"><b>🚫 Ban User</b>
<div class="row"><input id="bui" placeholder="User ID"><button class="r" onclick="banUser()">Ban</button>
<button class="g" onclick="unbanUser()">Unban</button></div></div>
</div>
<script>
async function loadStats(){
  const d=await (await fetch('/admin/api')).json();
  document.getElementById('stats').innerHTML=
   `<div class="card"><div class="n">${d.users}</div><div class="l">Users</div></div>
    <div class="card"><div class="n">${d.files}</div><div class="l">Files</div></div>
    <div class="card"><div class="n">${d.running}</div><div class="l">Running Bots</div></div>
    <div class="card"><div class="n">${d.websites}</div><div class="l">Websites</div></div>
    <div class="card"><div class="n">${d.php}</div><div class="l">PHP Projects</div></div>
    <div class="card"><div class="n">${d.banned}</div><div class="l">Banned</div></div>`;
}
async function loadFiles(){
  const arr=await (await fetch('/admin/files')).json();
  let h='<table><tr><th>User</th><th>File</th><th>Type</th><th>Size</th><th>Date</th><th></th></tr>';
  for(const f of arr){
    h+=`<tr><td>${f.uid}</td><td>${f.name}</td><td><span class="tag">${f.type}</span></td>
        <td>${(f.size/1024).toFixed(1)} KB</td><td>${f.date.slice(0,16)}</td>
        <td><a href="/admin/dl/${f.uid}/${encodeURIComponent(f.name)}"><button class="b">⬇ Download</button></a></td></tr>`;
  }
  h+='</table>';
  document.getElementById('files').innerHTML=h;
}
async function doAct(action){
  await fetch('/admin/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
  loadStats();
}
async function doBroadcast(){
  const t=document.getElementById('bc').value.trim();if(!t)return;
  await doAct('broadcast');document.getElementById('bc').value='';
}
async function banUser(){
  const uid=document.getElementById('bui').value.trim();if(!uid)return;
  await fetch('/admin/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'ban',user_id:uid})});
  loadStats();
}
async function unbanUser(){
  const uid=document.getElementById('bui').value.trim();if(!uid)return;
  await fetch('/admin/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'unban',user_id:uid})});
  loadStats();
}
loadStats();loadFiles();setInterval(loadStats,15000);
</script></body></html>"""

LANDING_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prabhanjan Host Bot</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:#070b12;color:#e6edf3;line-height:1.6}
nav{padding:14px 20px;display:flex;justify-content:space-between;background:#070b12ee;position:sticky;top:0;border-bottom:1px solid #151d2c}
nav b span{color:#58a6ff}nav a{color:#9aa7b5;text-decoration:none;margin-left:14px;font-size:14px}
.hero{text-align:center;padding:60px 20px;background:radial-gradient(circle at 50% 0,#14366a,#070b12 70%)}
h1{font-size:38px;margin:0 0 12px}h1 span{color:#58a6ff}.hero p{color:#9aa7b5;max-width:560px;margin:0 auto 22px}
.btn{display:inline-block;padding:12px 22px;border-radius:10px;font-weight:600;text-decoration:none;margin:6px}
.p{background:#1f6feb;color:#fff}.s{border:1px solid #2b374d;color:#e6edf3}
.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;max-width:900px;margin:20px auto;padding:0 20px}
.f{background:#0f1624;border:1px solid #1f2a3d;border-radius:12px;padding:16px}
.f h3{margin:0 0 6px;font-size:15px}.f p{margin:0;color:#9aa7b5;font-size:13px}
section{max-width:900px;margin:0 auto;padding:30px 20px}h2{text-align:center}
footer{text-align:center;color:#6b7785;padding:20px;font-size:13px;border-top:1px solid #151d2c}
</style></head><body>
<nav><b>🚀Prabhanjan <span>Host Bot</span></b><div><a href="#features">Features</a><a href="/admin">Admin</a></div></nav>
<div class="hero">
<h1>Host Bots & Websites <span>Free</span></h1>
<p>Python, Node.js, PHP, HTML — sab kuch seedha Telegram se host karo. Unlimited uploads, unlimited bots.</p>
<a class="btn p" href="https://t.me/__BOT__">Open Bot</a>
<a class="btn s" href="__CHANNEL__">Updates Channel</a>
</div>
<section id="features"><h2>Features</h2>
<div class="g">
<div class="f"><h3>🤖 Bot Hosting</h3><p>.py, .js, .zip — auto dependency install, run/stop, logs.</p></div>
<div class="f"><h3>🌐 Website Hosting</h3><p>HTML/CSS/JS/PHP — live URL, port-based access.</p></div>
<div class="f"><h3>🐘 PHP + Ngrok</h3><p>Reserved ngrok domain, bot.php polling, web server.</p></div>
<div class="f"><h3>📁 File Manager</h3><p>Upload, extract ZIP (multiple times), search, delete.</p></div>
<div class="f"><h3>📊 Live Stats</h3><p>CPU, RAM, uptime, running processes.</p></div>
<div class="f"><h3>🆓 100% Free</h3><p>No premium plan, no limits.</p></div>
</div></section>
<footer>Developed by <b>Prabhanjan Exploits</b> • <a href="__CHANNEL__">Telegram</a></footer>
</body></html>"""

async def landing(req):
    try:
        me = await bot.get_me()
        uname = me.username
    except Exception:
        uname = "prabhanjan_bot"
    ch = UPDATE_CHANNEL if UPDATE_CHANNEL.startswith("http") else f"https://t.me/{UPDATE_CHANNEL.lstrip('@')}"
    html = (LANDING_HTML
            .replace("__BOT__", uname)
            .replace("__CHANNEL__", html_lib.escape(ch)))
    return web.Response(text=html, content_type="text/html")

async def admin_page(req):
    if not _auth_ok(req): return _deny()
    return web.Response(text=ADMIN_HTML, content_type="text/html")

async def health(req):
    return web.Response(text="ok")

async def keep_alive():
    url = os.getenv("RENDER_EXTERNAL_URL")
    if not url: return
    await asyncio.sleep(60)
    while True:
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(url + "/health", timeout=aiohttp.ClientTimeout(total=15)) as r:
                    logger.info(f"[keepalive] {r.status}")
        except Exception as e:
            logger.warning(f"[keepalive] {e}")
        await asyncio.sleep(600)

async def web_server():
    app = web.Application()
    app.router.add_get("/", landing)
    app.router.add_get("/health", health)
    app.router.add_get("/admin", admin_page)
    app.router.add_get("/admin/api", admin_api)
    app.router.add_get("/admin/files", admin_files_api)
    app.router.add_get("/admin/dl/{uid}/{fname}", admin_download)
    app.router.add_post("/admin/action", admin_action)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", DEFAULT_PORT))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logger.info(f"🌐 Web server on port {port}")

# ──────────────────────────────────────────────────────────────
#  MAIN
# ──────────────────────────────────────────────────────────────
async def main():
    init_db()
    load_state()
    asyncio.create_task(web_server())
    asyncio.create_task(keep_alive())
    logger.info("🚀 Bot starting...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Shutdown")