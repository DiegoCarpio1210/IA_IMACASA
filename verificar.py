"""Prueba la API local o pública como lo hará el docente; nunca imprime credenciales.

Uso:  python verificar.py https://<url>            (lee API_USER y API_PASSWORD de .env)
      python verificar.py https://<url> --carpeta dataset/defectos_PC08 --max 20 --csv resultados.csv
      (además manda hasta --max fotos de cada subcarpeta y cuenta cuántas salen DEFECTO, para ver
       qué pasa si el docente usa otras imágenes del repo)
"""
import csv
import random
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
        cuerpo = json.loads(raw) if raw.startswith('{') else raw
        if isinstance(cuerpo, dict) and archivo:
            cuerpo['_segmentacion'] = r.headers.get('X-Segmentacion', '?')
        return r.status, cuerpo


ap = argparse.ArgumentParser()
ap.add_argument('url')
ap.add_argument('--carpeta', help='carpeta con subcarpetas de imágenes (p. ej. dataset/defectos_PC08)')
ap.add_argument('--max', type=int, default=20, help='máximo de imágenes por subcarpeta (muestra fija)')
ap.add_argument('--csv', help='guardar el detalle por imagen en este CSV')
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
assert 'PatchCore' in info.get('model', ''), 'Entrega requiere PatchCore real'
assert info.get('mode') == 'b'
print('INFO:', json.dumps(info, ensure_ascii=False))
for img in sorted(Path('muestras').glob('*/*.jpg')):
    code, body = pedir(args.url, '/predict', cred, img)
    assert code == 200, f'{img}: {code} {body}'
    assert body['verdict'] == ('OK' if img.parent.name == 'ok' else 'DEFECTO'), str(img)
    assert body['mode'] == 'b' and 0 <= body['confidence'] <= 1
    assert body['inference_ms'] >= 0
    w, h = body['image_size']
    assert w > 0 and h > 0
    for det in body['detections']:
        assert 'label' not in det and 0 <= det['score'] <= 1
        x, y, bw, bh = det['bbox']
        assert 0 <= x < w and 0 <= y < h and bw > 0 and bh > 0
        assert x + bw <= w and y + bh <= h
    print(f'{img}: {body["verdict"]} confianza={body["confidence"]} cajas={len(body.get("detections", []))} '
          f'{body["inference_ms"]} ms')
basura = Path(os.environ.get('TEMP', '/tmp')) / 'no_es_imagen.jpg'
basura.write_bytes(b'esto no es una imagen')
assert pedir(args.url, '/predict', cred, basura)[0] == 422, 'archivo que no es imagen debe dar 422'
assert pedir(args.url, '/predict', None, Path(sorted(Path('muestras').glob('*/*.jpg'))[0]))[0] == 401, \
    'predict sin credenciales debe dar 401'
basura.unlink()
print('APROBADO: health 200, info 401/200, predict 200 con las muestras, 401 sin credenciales y 422 si no es imagen.')

if args.carpeta:
    raiz, filas = Path(args.carpeta), []
    grupos = {}
    for img in sorted(p for p in raiz.rglob('*') if p.suffix.lower() in {'.jpg', '.jpeg', '.png'}):
        grupos.setdefault(img.parent, []).append(img)
    print(f'\n{"carpeta":<55} {"n":>4} {"DEFECTO":>8} {"OK":>4} {"fallback":>8} {"error":>6}')
    for carpeta, imgs in sorted(grupos.items()):
        random.Random(0).shuffle(imgs)
        cuenta = {'DEFECTO': 0, 'OK': 0, 'fallback': 0, 'error': 0}
        for img in imgs[:args.max]:
            code, body = pedir(args.url, '/predict', cred, img)
            if code != 200:
                cuenta['error'] += 1
                filas.append([img.as_posix(), code, '', '', '', ''])
                continue
            cuenta[body['verdict']] += 1
            cuenta['fallback'] += body['_segmentacion'] == 'fallback'
            filas.append([img.as_posix(), code, body['verdict'], body['confidence'],
                          len(body.get('detections', [])), body['_segmentacion']])
        n = min(len(imgs), args.max)
        print(f'{carpeta.relative_to(raiz).as_posix():<55} {n:>4} {cuenta["DEFECTO"]:>8} {cuenta["OK"]:>4} '
              f'{cuenta["fallback"]:>8} {cuenta["error"]:>6}')
    if args.csv:
        with open(args.csv, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['imagen', 'http', 'veredicto', 'confianza', 'cajas', 'segmentacion'])
            w.writerows(filas)
        print('Detalle guardado en', args.csv)