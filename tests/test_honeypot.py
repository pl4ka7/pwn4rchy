import contextlib
import http.client
from http.server import HTTPServer
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import honeypot
from common import PwnError


class HoneypotTests(unittest.TestCase):
    def test_configuration_requires_explicit_non_loopback(self):
        config = dict(honeypot.DEFAULT, bind_address='0.0.0.0')
        with self.assertRaises(PwnError):
            honeypot.validate(config)
        config['allow_non_loopback'] = True
        self.assertEqual(honeypot.validate(config)['bind_address'], '0.0.0.0')
        with self.assertRaises(PwnError):
            honeypot.validate(dict(honeypot.DEFAULT, bind_address=2130706433))
        with self.assertRaises(PwnError):
            honeypot.validate(dict(honeypot.DEFAULT, port=True))

    def test_systemd_notification_is_sent_only_after_binding(self):
        with patch.dict(honeypot.os.environ, {'NOTIFY_SOCKET': '@test-notify'}), \
             patch.object(honeypot.socket, 'socket') as factory:
            honeypot.notify_ready()
            factory.return_value.__enter__.return_value.sendto.assert_called_once_with(b'READY=1', '\0test-notify')

    def test_existing_config_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'honeypot.json'
            path.write_text('custom')
            with patch.object(honeypot, 'CONFIG_FILE', path):
                with self.assertRaises(PwnError):
                    honeypot.init_config()
                self.assertEqual(path.read_text(), 'custom')

    def test_http_events_omit_credentials_body_and_query(self):
        server = HTTPServer(('127.0.0.1', 0), honeypot.Handler)
        server.honeypot_config = dict(honeypot.DEFAULT, record_path=True)
        output = io.StringIO()
        worker = threading.Thread(target=server.handle_request)
        try:
            with contextlib.redirect_stdout(output):
                worker.start()
                conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
                conn.request('POST', '/admin?secret=do-not-log', body='private-body',
                             headers={'Authorization': 'private-auth'})
                response = conn.getresponse()
                self.assertEqual(response.status, 404)
                self.assertEqual(response.read(), b'Not found\n')
                conn.close()
                worker.join(timeout=3)
            event = json.loads(output.getvalue())
            self.assertEqual(event['path'], '/admin')
            self.assertEqual(event['method'], 'POST')
            self.assertNotIn('private', output.getvalue())
            self.assertNotIn('do-not-log', output.getvalue())
        finally:
            server.server_close()
            worker.join(timeout=3)


if __name__ == '__main__':
    unittest.main()
