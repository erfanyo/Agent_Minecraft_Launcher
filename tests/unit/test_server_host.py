import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

from launcher_app.servers import server_host
from launcher_app.servers.server_host_client import managed_status, send_server_command


class ServerHostTests(unittest.TestCase):
    def test_write_json_retries_transient_replace_contention(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root, 'host.json')
            target.write_text('{"running": true}', encoding='utf-8')
            real_replace = os.replace
            attempts = []

            def flaky_replace(src, dst):
                attempts.append(1)
                if len(attempts) < 4:
                    raise PermissionError(5, 'Access is denied')
                return real_replace(src, dst)

            with unittest.mock.patch.object(os, 'replace', side_effect=flaky_replace):
                server_host._write_json(target, {'running': False, 'exitCode': 0})
            self.assertGreaterEqual(len(attempts), 4)
            saved = json.loads(target.read_text(encoding='utf-8'))
            self.assertEqual(saved, {'running': False, 'exitCode': 0})
            self.assertFalse(list(Path(root).glob('*.pending')))

    def test_write_json_gives_up_after_persistent_lock(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root, 'host.json')
            fake_now = [0.0]

            def fake_monotonic():
                fake_now[0] += 1.0
                return fake_now[0]

            with unittest.mock.patch.object(os, 'replace',
                                           side_effect=PermissionError(5, 'locked')), \
                    unittest.mock.patch.object(server_host.time, 'monotonic',
                                               side_effect=fake_monotonic), \
                    unittest.mock.patch.object(server_host.time, 'sleep'):
                with self.assertRaises(PermissionError):
                    server_host._write_json(target, {'running': False})
            # Temp files are cleaned up on failure and no partial state is left behind.
            self.assertFalse(list(Path(root).glob('*.pending')))

    def test_removed_server_directory_has_no_managed_session(self):
        with tempfile.TemporaryDirectory() as root:
            missing = Path(root, 'removed-server')
            self.assertIsNone(managed_status(missing))

    def test_detached_host_reconnects_logs_and_commands(self):
        with tempfile.TemporaryDirectory() as root:
            script = Path(root, 'fake_server.py')
            script.write_text(
                "import sys\n"
                "print('SERVER READY', flush=True)\n"
                "for line in sys.stdin:\n"
                "    command = line.strip()\n"
                "    print('COMMAND ' + command, flush=True)\n"
                "    if command == 'stop': break\n",
                encoding='utf-8')
            starter = (
                'import sys; from launcher_app.servers.server_host_client import start_managed_server; '
                'start_managed_server(sys.argv[1], sys.executable, [sys.argv[2]], timeout=8)')
            subprocess.run([sys.executable, '-c', starter, root, str(script)],
                           cwd=Path(__file__).resolve().parents[2], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            # The process that launched the host has now exited: this models
            # closing AMCL and opening it again before reconnecting.
            state = managed_status(root)
            try:
                self.assertTrue(state['running'])
                reconnected = managed_status(root)
                self.assertTrue(reconnected['running'])
                self.assertEqual(reconnected['sessionId'], state['sessionId'])
                send_server_command(root, 'say hello')
                deadline = time.monotonic() + 5
                log = Path(state['logFile'])
                while time.monotonic() < deadline:
                    text = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
                    if 'COMMAND say hello' in text:
                        break
                    time.sleep(0.05)
                self.assertIn('SERVER READY', text)
                self.assertIn('COMMAND say hello', text)
            finally:
                for _ in range(5):
                    try:
                        send_server_command(root, 'stop')
                        break
                    except Exception:
                        time.sleep(0.05)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                ended = managed_status(root, probe=False)
                if ended and not ended['running']:
                    break
                time.sleep(0.05)
            self.assertFalse(ended['running'])
            self.assertEqual(ended['exitCode'], 0)
            # host.json is finalized just before the detached helper exits;
            # wait until Windows releases its working-directory handle.
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                try:
                    os.kill(ended['hostPid'], 0)
                except OSError:
                    break
                time.sleep(0.05)
            time.sleep(0.3)


if __name__ == '__main__':
    unittest.main()
