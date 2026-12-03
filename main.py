import requests
import time
import os
import sys
import http.server
import socketserver
import threading
import traceback
import logging
import faulthandler
from datetime import datetime

# ── Diagnostics ──
faulthandler.enable()   # thread hang hone pe stack dump milega

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('sender.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger(__name__)

STOP = threading.Event()


# ═══════════════════════════════════════════════════
# HTTP KEEP-ALIVE SERVER (daemon thread)
# ═══════════════════════════════════════════════════
class MyHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b"-- SERVER RUNNING>>RAJ MISHRA H3R3")

    def log_message(self, format, *args):
        return  # spam rok


def execute_server():
    PORT = int(os.environ.get("PORT", 3000))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), MyHandler) as httpd:
        log.info("HTTP server running at http://localhost:{}".format(PORT))
        httpd.serve_forever()


# ═══════════════════════════════════════════════════
# STRONG HEADERS (desktop Firefox — silent block kam)
# ═══════════════════════════════════════════════════
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Accept-Encoding': 'gzip, deflate, br',
    'Content-Type': 'application/x-www-form-urlencoded',
    'Origin': 'https://www.facebook.com',
    'Referer': 'https://www.facebook.com/',
    'Sec-Fetch-Dest': 'empty',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'same-origin',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
    'Cache-Control': 'no-cache',
    'Pragma': 'no-cache',
}

# Per-token session cache
SESSIONS = {}
SESSIONS_LOCK = threading.Lock()


def get_session(token):
    """Per-token session reuse — connection stable rehti hai"""
    with SESSIONS_LOCK:
        if token not in SESSIONS:
            s = requests.Session()
            s.headers.update(HEADERS)
            adapter = requests.adapters.HTTPAdapter(
                pool_connections=5,
                pool_maxsize=5,
                max_retries=2,
            )
            s.mount('https://', adapter)
            s.mount('http://', adapter)
            SESSIONS[token] = s
            log.info("New session for token ...{}".format(token[-6:]))
        return SESSIONS[token]


def send_one(session, url, parameters):
    """
    Ek message bhejta hai.
    Returns: (success: bool, reason: str|None)
    """
    try:
        response = session.post(url, data=parameters, timeout=(10, 30))
    except requests.exceptions.Timeout:
        return False, "TIMEOUT (no response in 30s)"
    except requests.exceptions.ConnectionError as e:
        return False, "CONN_ERR: {}".format(str(e)[:120])
    except requests.exceptions.RequestException as e:
        return False, "REQ_ERR: {}".format(str(e)[:120])

    if response.status_code != 200:
        return False, "HTTP {}: {}".format(response.status_code, response.text[:150])

    try:
        body = response.json() if response.text else {}
    except ValueError:
        return False, "BAD_JSON: {}".format(response.text[:100])

    if 'error' in body:
        return False, "API_ERR: {}".format(str(body['error'])[:180])

    return True, None


# ═══════════════════════════════════════════════════
# MAIN SENDER LOOP
# ═══════════════════════════════════════════════════
def send_messages_from_file():
    with open('convo.txt') as f:
        convo_id = f.read().strip()
    with open('File.txt') as f:
        messages = [l.strip() for l in f if l.strip()]
    with open('tokennum.txt') as f:
        tokens = [l.strip() for l in f if l.strip()]
    with open('hatersname.txt') as f:
        haters_name = f.read().strip()
    with open('time.txt') as f:
        speed = int(f.read().strip())

    if not messages or not tokens:
        log.error("Empty File.txt or tokennum.txt — abort")
        return

    url_template = "https://graph.facebook.com/v19.0/t_{}/"
    log.info("Loaded: convo={}, msgs={}, tokens={}, interval={}s".format(
        convo_id, len(messages), len(tokens), speed))

    cycle = 0
    total_sent = 0
    total_failed = 0
    consecutive_failures = 0

    while not STOP.is_set():
        cycle += 1
        log.info("=== Cycle {} start (sent={}, failed={}) ===".format(
            cycle, total_sent, total_failed))

        for message_index, message in enumerate(messages):
            if STOP.is_set():
                break

            token_index = message_index % len(tokens)   # ← saare tokens use honge
            access_token = tokens[token_index]

            url = url_template.format('t_' + convo_id)
            parameters = {
                'access_token': access_token,
                'message': '{} {}'.format(haters_name, message),
            }

            session = get_session(access_token)
            success, err = send_one(session, url, parameters)
            ts = datetime.now().strftime('%Y-%m-%d %I:%M:%S %p')

            if success:
                total_sent += 1
                consecutive_failures = 0
                log.info("[{}] ✅ Sent msg {}/{} tok {} | {}{} | total={}".format(
                    ts, message_index + 1, len(messages), token_index + 1,
                    haters_name, message[:40], total_sent))
            else:
                total_failed += 1
                consecutive_failures += 1
                log.error("[{}] ❌ Failed msg {}/{} tok {} | {} | reason={}".format(
                    ts, message_index + 1, len(messages), token_index + 1,
                    message[:40], err))

                # Auto-recovery: 10+ lagataar fail → 60s rest + naye session
                if consecutive_failures >= 10:
                    log.warning("10+ consecutive failures — resting 60s, resetting sessions")
                    with SESSIONS_LOCK:
                        SESSIONS.clear()
                    if STOP.wait(60):
                        break
                    consecutive_failures = 0
                    continue

            # Interruptible sleep — Ctrl+C turant rukna
            if STOP.wait(speed):
                break

        if not STOP.is_set():
            log.info("=== Cycle {} done. Restarting... ===".format(cycle))


def main():
    server_thread = threading.Thread(target=execute_server, name="HTTPServer", daemon=True)
    server_thread.start()

    try:
        send_messages_from_file()
    except KeyboardInterrupt:
        log.info("Interrupted by user — shutting down")
        STOP.set()
    except Exception as e:
        log.exception("FATAL crash in sender: {}".format(e))
        sys.exit(1)


if __name__ == '__main__':
    main()
