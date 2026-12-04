"""A configurable, low-interaction HTTP honeypot with structured journal events."""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
import os
from pathlib import Path
import socket

from common import CONFIG, PwnError, atomic_write, json_bytes

CONFIG_FILE = CONFIG / 'pwn4rchy/honeypot.json'
DEFAULT = {'bind_address': '127.0.0.1', 'port': 8787, 'allow_non_loopback': False,
           'status_code': 404, 'response_body': 'Not found\n', 'record_path': False}


def validate(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULT):
        raise PwnError('Honeypot configuration must contain exactly the documented fields.')
    if not isinstance(value['bind_address'], str):
        raise PwnError('bind_address must be a numeric IPv4 address string.')
    try:
        addr = ipaddress.IPv4Address(value['bind_address'])
    except (ipaddress.AddressValueError, TypeError) as exc:
        raise PwnError('bind_address must be a numeric IPv4 address.') from exc
    if type(value['allow_non_loopback']) is not bool or type(value['record_path']) is not bool:
        raise PwnError('allow_non_loopback and record_path must be booleans.')
    if not addr.is_loopback and not value['allow_non_loopback']:
        raise PwnError('Non-loopback binding requires allow_non_loopback: true.')
    if type(value['port']) is not int or not 1024 <= value['port'] <= 65535:
        raise PwnError('Honeypot port must be between 1024 and 65535.')
    if type(value['status_code']) is not int or value['status_code'] not in {200, 400, 401, 403, 404, 500}:
        raise PwnError('Unsupported HTTP response code.')
    body = value['response_body']
    if not isinstance(body, str) or len(body.encode('utf-8')) > 4096:
        raise PwnError('response_body must be text of at most 4096 UTF-8 bytes.')
    return value


def load_config():
    if CONFIG_FILE.is_symlink() or not CONFIG_FILE.is_file():
        raise PwnError(f'Honeypot config is missing or not a regular file: {CONFIG_FILE}')
    if CONFIG_FILE.stat().st_size > 16384:
        raise PwnError('Honeypot config exceeds 16 KiB.')
    try:
        return validate(json.loads(CONFIG_FILE.read_text()))
    except (ValueError, UnicodeError) as exc:
        raise PwnError(f'Invalid honeypot configuration: {exc}') from exc


def init_config():
    if CONFIG_FILE.is_symlink() or CONFIG_FILE.exists():
        raise PwnError(f'Configuration already exists; it was not overwritten: {CONFIG_FILE}')
    atomic_write(CONFIG_FILE, json_bytes(DEFAULT), 0o600)
    print(f'Created: {CONFIG_FILE}')


class Handler(BaseHTTPRequestHandler):
    server_version = 'Pwn4rchy-Honeypot'
    sys_version = ''
    protocol_version = 'HTTP/1.1'

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def respond(self):
        config = self.server.honeypot_config
        body = config['response_body'].encode('utf-8')
        event = {'event': 'request', 'timestamp': datetime.now(timezone.utc).isoformat(),
                 'source': self.client_address[0], 'method': self.command,
                 'status': config['status_code']}
        if config['record_path']:
            event['path'] = self.path.split('?', 1)[0][:256]
        print(json.dumps(event, ensure_ascii=True), flush=True)
        self.send_response(config['status_code'])
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.close_connection = True
        if self.command != 'HEAD':
            self.wfile.write(body)

    do_GET = do_POST = do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = respond

    def log_message(self, _format, *_args):
        # The standard logger includes untrusted paths; structured output is above.
        pass


def notify_ready():
    address = os.environ.get('NOTIFY_SOCKET')
    if not address:
        return
    if address.startswith('@'):
        address = '\0' + address[1:]
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notifier:
            notifier.sendto(b'READY=1', address)
    except OSError as exc:
        raise PwnError(f'Could not notify systemd that the honeypot is ready: {exc}') from exc


def serve():
    config = load_config()
    server = HTTPServer((config['bind_address'], config['port']), Handler)
    server.honeypot_config = config
    notify_ready()
    print(json.dumps({'event': 'started', 'address': config['bind_address'],
                      'port': config['port']}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
