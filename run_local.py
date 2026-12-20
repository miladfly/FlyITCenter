"""Run Fly IT Center on this computer. Python 3.12+; Node.js is not needed."""
import argparse
import hashlib
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
import venv
import webbrowser

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description='Run Fly IT Center on localhost')
    parser.add_argument('--port', type=int, default=3000)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--ready', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        raise SystemExit('Please install Python 3.12 or newer, then run this file again.')
    if not (ROOT / 'dist' / 'index.html').is_file():
        raise SystemExit('Built UI missing. Download the localhost ZIP, or run npm ci and npm run build.')
    if not 1024 <= args.port <= 65535:
        raise SystemExit('Choose a port between 1024 and 65535.')
    if not args.ready:
        env_dir = ROOT / '.venv-local'
        python = env_dir / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        if not python.exists():
            print('Creating a private Python environment...', flush=True)
            venv.EnvBuilder(with_pip=True).create(env_dir)
        fingerprint = hashlib.sha256((ROOT / 'requirements.txt').read_bytes()).hexdigest()
        stamp = env_dir / '.rooja-dependencies'
        if not stamp.exists() or stamp.read_text() != fingerprint:
            print('Installing dependencies (internet required on first run)...', flush=True)
            subprocess.run([str(python), '-m', 'pip', 'install', '-r', str(ROOT / 'requirements.txt')], check=True)
            stamp.write_text(fingerprint)
        command = [str(python), str(Path(__file__).resolve()), '--ready', '--port', str(args.port)]
        if args.no_browser:
            command.append('--no-browser')
        return subprocess.call(command, cwd=ROOT)
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1', args.port))
        except OSError:
            raise SystemExit(f'Port {args.port} is already in use. Try: python run_local.py --port 3002')
    # Local mode affects this child process only. HTTPS deployments retain Secure cookies.
    env = os.environ.copy()
    env['ROOJA_COOKIE_SECURE'] = '0'
    env['ROOJA_DATA'] = str(ROOT / '.local')
    url = f'http://127.0.0.1:{args.port}'
    process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.app:app', '--host', '127.0.0.1', '--port', str(args.port)], cwd=ROOT, env=env)
    try:
        for _ in range(120):
            if process.poll() is not None:
                raise SystemExit('Server failed to start. See the error above.')
            try:
                with urllib.request.urlopen(url + '/api/status', timeout=1) as response:
                    import json
                    status = json.load(response)
                break
            except (OSError, ValueError):
                time.sleep(0.25)
        else:
            raise SystemExit('Server did not become ready.')
        print('\nFly IT Center is ready: ' + url, flush=True)
        if status['setup']:
            print('Setup key file: ' + str(ROOT / '.local' / 'bootstrap.txt'), flush=True)
            print('First-run setup key (paste into the setup form):', flush=True)
            print((ROOT / '.local' / 'bootstrap.txt').read_text().strip(), flush=True)
        print('Keep this window open. Press Ctrl+C to stop.\n', flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        process.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    return 0

if __name__ == '__main__':
    try:
        sys.exit(main())
    except subprocess.CalledProcessError:
        print('Dependency installation failed. Check your internet connection and rerun.', file=sys.stderr)
        sys.exit(1)
