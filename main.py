import requests
import json
import time
import sys
from platform import system
import os
import subprocess
import http.server
import socketserver
import threading
import random


class MyHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b"-- SERVER RUNNING>>RAJ MISHRA H3R3")

    def log_message(self, format, *args):
        # Continuous ping requests se console logs overflow hone se rokne ke liye
        return


def execute_server():
    # Render dynamic port allot karta hai, local pe 3000 chalega
    PORT = int(os.environ.get("PORT", 3000))

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), MyHandler) as httpd:
        print("Server running at http://localhost:{}".format(PORT))
        httpd.serve_forever()


def load_config():
    with open('convo.txt', 'r', encoding='utf-8') as file:
        convo_id = file.read().strip()

    with open('File.txt', 'r', encoding='utf-8') as file:
        messages = [line.strip() for line in file if line.strip()]

    with open('tokennum.txt', 'r', encoding='utf-8') as file:
        tokens = [line.strip() for line in file if line.strip()]

    with open('hatersname.txt', 'r', encoding='utf-8') as file:
        haters_name = file.read().strip()

    with open('time.txt', 'r', encoding='utf-8') as file:
        speed = max(1, int(file.read().strip()))

    return convo_id, messages, tokens, haters_name, speed


def send_messages_from_file():
    def liness():
        print('\033[1;92m' + '•─────────────────────────────────────────────────────────•')

    headers = {
        'Connection': 'keep-alive',
        'Cache-Control': 'max-age=0',
        'Upgrade-Insecure-Requests': '1',
        'User-Agent': 'Mozilla/5.0 (Linux; Android 8.0.0; Samsung Galaxy S9 Build/OPR6.170623.017; wv) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.125 Mobile Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
        'Accept-Encoding': 'gzip, deflate',
        'Accept-Language': 'en-US,en;q=0.9,fr;q=0.8',
        'referer': 'www.google.com'
    }

    while True:
        try:
            convo_id, messages, tokens, haters_name, speed = load_config()
            num_messages = len(messages)
            num_tokens = len(tokens)

            if num_messages == 0 or num_tokens == 0:
                print("[!] File.txt ya tokennum.txt khali hai. 10s baad retry hoga...")
                time.sleep(10)
                continue

            max_tokens = min(num_tokens, num_messages)

            for message_index in range(num_messages):
                token_index = message_index % max_tokens
                access_token = tokens[token_index]
                message = messages[message_index]

                url = "https://graph.facebook.com/v17.0/{}/".format('t_' + convo_id)
                parameters = {'access_token': access_token, 'message': haters_name + ' ' + message}

                try:
                    response = requests.post(
                        url,
                        json=parameters,
                        headers=headers,
                        timeout=(10, 30)
                    )

                    if response.ok:
                        print("\033[1;92m[+] Han Chla Gya Massage {} of Convo {} Token {}: {}".format(
                            message_index + 1, convo_id, token_index + 1, haters_name + ' ' + message))
                        liness()
                        liness()
                    else:
                        print("\033[1;91m[x] Failed to send Message {} of Convo {} with Token {}: {} (HTTP {})".format(
                            message_index + 1, convo_id, token_index + 1, haters_name + ' ' + message, response.status_code))
                        liness()
                        liness()
                except requests.RequestException as req_err:
                    print("\033[1;91m[x] Network/Timeout on Message {} Token {}: {}".format(
                        message_index + 1, token_index + 1, req_err))
                    liness()
                    liness()

                time.sleep(speed)

            print("\n[+] All messages sent. Restarting the process...\n")
        except Exception as e:
            print("[!] An error occurred: {}".format(e))
            time.sleep(5)


def main():
    server_thread = threading.Thread(target=execute_server)
    server_thread.daemon = True
    server_thread.start()

    send_messages_from_file()


if __name__ == '__main__':
    main()
