"""Prueba la API local o pública como lo hará el docente; nunca imprime credenciales.

Uso:  python verificar.py https://<url>            (lee API_USER y API_PASSWORD de .env)
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path


def pedir(base, path, cred=None, archivo=None):
    url = base.rstrip('/') + path
    data, headers = None, {}
    if cred:
        headers['Authorization'] = 'Basic ' + base64.b64encode(cred.encode()).decode()
    if archivo:
        b = uuid.uuid4().hex
        data = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{archivo.name}"\r\n'
                f'Content-Type: image/jpeg\r\n\r\n').encode() + archivo.read_bytes() + f'\r\n--{b}--\r\n'.encode()
        headers['Content-Type'] = f'multipart/form-data; boundary={b}'
    req = urllib.request.Request(url, data=data, headers=headers, method='POST' if archivo else 'GET')
    try:
        r = urllib.request.urlopen(req, timeout=60)
    except urllib.error.HTTPError as e:
        r = e
    with r:
        raw = r.read().decode()
        return r.status, (json.loads(raw) if raw.startswith('{') else raw)


ap = argparse.ArgumentParser()
ap.add_argument('url')
args = ap.parse_args()
env = {}
if Path('.env').exists():
    env = dict(line.split('=', 1) for line in Path('.env').read_text().splitlines() if '=' in line)
usuario = os.environ.get('API_USER') or env.get('API_USER', '')
clave = os.environ.get('API_PASSWORD') or env.get('API_PASSWORD', '')
if not (usuario and clave):
    sys.exit('Faltan API_USER y API_PASSWORD. Ejecuta preparar.ps1.')
cred = f'{usuario}:{clave}'

assert pedir(args.url, '/health') == (200, {'status': 'ok'}), 'health'
assert pedir(args.url, '/info')[0] == 401, 'info sin credenciales debe dar 401'
assert pedir(args.url, '/info', f'{usuario}:incorrecta')[0] == 401, 'clave incorrecta debe dar 401'
code, info = pedir(args.url, '/info', cred)
assert code == 200, f'info con credenciales: {code}'
print('INFO:', json.dumps(info, ensure_ascii=False))
for img in sorted(Path('muestras').glob('*/*.jpg')):
    code, body = pedir(args.url, '/predict', cred, img)
    assert code == 200, f'{img}: {code} {body}'
    print(f'{img}: {body["verdict"]} confianza={body["confidence"]} cajas={len(body.get("detections", []))} '
          f'{body["inference_ms"]} ms')
print('APROBADO: health 200, info 401 sin credenciales y 200 con Basic, predict 200 con las muestras del repo.')
