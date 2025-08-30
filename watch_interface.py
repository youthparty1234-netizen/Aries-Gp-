#!/usr/bin/env python3
"""
watch_interface.py
Lightweight programming interface for Ztfit Ultra (or any watch/phone bridge).
Provides:
 - HTTP REST endpoint (/run_script) to receive simple scripts from the watch (JSON POST)
 - File polling for offline scripts: watch_commands.txt (placed in package root or synced by phone)
 - Script interpreter for simple commands (SAY, QUERY, PLAY, GRANT, REVOKE, LIVESTREAM, READ_BIBLE, UPLOAD)
 - Enforces ACCESS_CODE '777' and permission checks
 - Uses gp_core for queries (local brain) and gTTS/playsound for speech output
 - Works offline-first; online actions will only be attempted if permissions and network are available
Note: This runs alongside robot_main.py. It is safe to run on the same device.
"""

import os, time, threading, json, socket
from http.server import BaseHTTPRequestHandler, HTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VOICE_FOLDER = os.path.join(BASE_DIR, "voice_modules")
GP_KB = os.path.join(BASE_DIR, "gp_knowledge")
ACCESS_CODE = "777"

# lightweight imports for functionality
try:
    from gp_core import GpCore
    gp = GpCore(kb_dir=GP_KB)
except Exception as e:
    gp = None

try:
    from gtts import gTTS
    from playsound import playsound
except Exception as e:
    gTTS = None
    playsound = None

# Simple permission store (persistent file)
PERM_FILE = os.path.join(BASE_DIR, "watch_permissions.json")
DEFAULT_PERMS = {
    "LIVE_STREAM": False,
    "TIKTOK": False,
    "VIDEO_GEN": False,
    "IMAGE_GEN": False,
    "FILE_UPLOAD": False,
    "BIBLE_READ": False,
    "LYRICS_GEN": False,
    "DECODE": False
}

def load_perms():
    if os.path.exists(PERM_FILE):
        try:
            with open(PERM_FILE, "r") as f:
                return json.load(f)
        except:
            pass
    return DEFAULT_PERMS.copy()

def save_perms(perms):
    with open(PERM_FILE, "w") as f:
        json.dump(perms, f)

perms = load_perms()

def speak_text(text):
    if gTTS is None or playsound is None:
        print("[speak_text] gTTS or playsound not available. Text:", text)
        return
    tmp = os.path.join(BASE_DIR, "watch_tts.mp3")
    tts = gTTS(text=text, lang='en')
    tts.save(tmp)
    try:
        playsound(tmp)
    except Exception as e:
        print("playsound error:", e)
    try:
        os.remove(tmp)
    except:
        pass

def run_query(text):
    if gp is None:
        return "Gp brain not available."
    return gp.answer(text)

# Script interpreter
def interpret_script(lines):
    """
    lines: list of script lines
    Script format:
      First non-empty line must be the access code (777)
      Commands (one per line):
        SAY <text>
        QUERY <text>    -> use gp_core to answer
        PLAY <module_key>  -> module_key like 'live','menu','bible' (plays mp3 if exists)
        GRANT <perm_key> / REVOKE <perm_key>  (perm keys: LIVE_STREAM, TIKTOK, etc.)
        LIVESTREAM START/STOP (requires LIVE_STREAM perm)
        READ_BIBLE <query>
        UPLOAD <filepath>  (expects file to be present in BASE_DIR; requires FILE_UPLOAD)
    """
    out = []
    if not lines:
        return "Empty script."
    # require access code on first non-empty line
    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    if idx >= len(lines):
        return "No access code provided."
    code = lines[idx].strip()
    if code != ACCESS_CODE:
        return "Access code invalid."
    idx += 1
    for i in range(idx, len(lines)):
        line = lines[i].strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(" ", 1)
        cmd = parts[0].upper()
        arg = parts[1] if len(parts) > 1 else ""
        if cmd == "SAY":
            speak_text(arg)
            out.append(f"SAY: {arg}")
        elif cmd == "QUERY":
            res = run_query(arg)
            speak_text(res)
            out.append(f"QUERY: {res}")
        elif cmd == "PLAY":
            key = arg.strip().lower()
            mp3 = os.path.join(VOICE_FOLDER, f"{key}.mp3")
            # also accept mapping like 'live' -> Live_Stream.mp3
            if not os.path.exists(mp3):
                # try modules mapping from robot package (fallback)
                mapping = {
                    "launch": "App_Launch.mp3","menu":"Main_Menu.mp3","twi":"Twi_Voice.mp3",
                    "decode":"Decoder.mp3","bible":"Bible.mp3","lyrics":"Lyrics_Generator.mp3",
                    "image":"Image_Video_Gen.mp3","video":"Image_Video_Gen.mp3","tiktok":"TikTok_WebView.mp3",
                    "live":"Live_Stream.mp3","upload":"File_Upload.mp3","interact":"Combined_Interaction.mp3","outro":"Outro.mp3"
                }
                mp3name = mapping.get(key)
                if mp3name:
                    mp3 = os.path.join(VOICE_FOLDER, mp3name)
            if os.path.exists(mp3):
                try:
                    playsound(mp3)
                    out.append(f"PLAYED {mp3}")
                except Exception as e:
                    out.append(f"PLAY ERROR: {e}")
            else:
                out.append(f"PLAY MISSING: {key}")
        elif cmd == "GRANT":
            k = arg.strip().upper()
            if k in perms:
                perms[k] = True
                save_perms(perms)
                out.append(f"GRANTED {k}")
            else:
                out.append(f"UNKNOWN PERM {k}")
        elif cmd == "REVOKE":
            k = arg.strip().upper()
            if k in perms:
                perms[k] = False
                save_perms(perms)
                out.append(f"REVOKED {k}")
            else:
                out.append(f"UNKNOWN PERM {k}")
        elif cmd == "LIVESTREAM":
            if arg.strip().upper() == "START":
                if not perms.get("LIVE_STREAM"):
                    out.append("LIVE_STREAM permission not granted.")
                else:
                    # require double confirmation? for watch scripts we assume user has permission
                    out.append("LIVE STREAM STARTED (simulated)")
                    # play live mp3 if present
                    mp = os.path.join(VOICE_FOLDER, "Live_Stream.mp3")
                    if os.path.exists(mp):
                        try:
                            playsound(mp)
                        except:
                            pass
            elif arg.strip().upper() == "STOP":
                out.append("LIVE STREAM STOPPED (simulated)")
            else:
                out.append("LIVESTREAM command needs START or STOP.")
        elif cmd == "READ_BIBLE":
            q = arg.strip()
            # use gp to answer about bible if possible
            res = run_query(q)
            speak_text(res)
            out.append(f"READ_BIBLE: {res}")
        elif cmd == "UPLOAD":
            if not perms.get("FILE_UPLOAD"):
                out.append("FILE_UPLOAD permission not granted.")
            else:
                path = os.path.join(BASE_DIR, arg.strip())
                if os.path.exists(path):
                    out.append(f"UPLOAD simulated for {path}")
                else:
                    out.append(f"UPLOAD MISSING FILE: {path}")
        else:
            out.append(f"UNKNOWN COMMAND: {line}")
    return "\\n".join(out)

# HTTP server to accept scripts (JSON { 'script': 'lines...'})
class ScriptHandler(BaseHTTPRequestHandler):
    def _set_headers(self, code=200):
        self.send_response(code)
        self.send_header('Content-type','application/json')
        self.end_headers()

    def do_POST(self):
        if self.path != "/run_script":
            self._set_headers(404)
            self.wfile.write(json.dumps({"error":"not found"}).encode())
            return
        length = int(self.headers.get('content-length',0))
        body = self.rfile.read(length)
        try:
            data = json.loads(body.decode())
            script_text = data.get("script","")
            # allow either raw string or list
            if isinstance(script_text, list):
                lines = script_text
            else:
                lines = script_text.splitlines()
            result = interpret_script(lines)
            self._set_headers(200)
            self.wfile.write(json.dumps({"result": result}).encode())
        except Exception as e:
            self._set_headers(500)
            self.wfile.write(json.dumps({"error": str(e)}).encode())

def run_http_server(port=8080):
    server_address = ('', port)
    httpd = HTTPServer(server_address, ScriptHandler)
    print(f"Watch interface HTTP server running on port {port}. Endpoint: /run_script")
    httpd.serve_forever()

# File poller for offline scripts (watch writes watch_commands.txt to BASE_DIR)
WATCH_FILE = os.path.join(BASE_DIR, "watch_commands.txt")

def poll_watch_file(interval=3):
    last_mtime = 0
    while True:
        if os.path.exists(WATCH_FILE):
            m = os.path.getmtime(WATCH_FILE)
            if m > last_mtime:
                print("Detected watch_commands.txt change - executing script")
                with open(WATCH_FILE, "r") as f:
                    lines = f.read().splitlines()
                res = interpret_script(lines)
                print("Script result:\\n", res)
                # rename processed file to avoid re-run
                os.rename(WATCH_FILE, WATCH_FILE + ".processed")
                last_mtime = m
        time.sleep(interval)

if __name__ == "__main__":
    # start poller and HTTP server in threads
    t1 = threading.Thread(target=poll_watch_file, daemon=True)
    t1.start()
    try:
        run_http_server(port=8080)
    except KeyboardInterrupt:
        print("Watch interface stopped by user.")