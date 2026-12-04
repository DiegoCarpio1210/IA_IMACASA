import os
import tempfile
from pathlib import Path
os.environ['API_TOKEN'] = 'test-only-token'
os.environ['UI_PASSWORD'] = 'test-only-password'
os.environ['DB_PATH'] = str(Path(tempfile.mkdtemp())/'test.sqlite3')
from fastapi.testclient import TestClient
from app.api import app as api
from app.ui import app as ui

def test_api_contract():
    client=TestClient(api)
    # Entrega 2: el mock evolucionó a servicio de inferencia (/predict) con autenticación Basic.
    assert {r.path for r in api.routes} == {'/health','/info','/predict'}
    assert client.get('/health').json() == {'status':'ok'}
    for headers in ({},{'Authorization':'Bearer wrong'},{'Authorization':'Basic test-only-token'}):
        r=client.get('/info',headers=headers)
        assert r.status_code == 401
        assert r.headers['www-authenticate'].startswith('Basic')
    with TestClient(api) as c:
        r=c.get('/info',headers={'Authorization':'Bearer test-only-token'})
    assert r.status_code==200
    assert {'team','station','version','mode','model','timestamp'} <= set(r.json())
    assert 'PC08' in r.json()['station']
    assert client.get('/docs').status_code==404

def login(client):
    return client.post('/ui/login',json={'username':'pimientero','password':'test-only-password'},headers={'X-Demo-Request':'1'})

def test_ui_access_filters_and_persistence():
    with TestClient(ui) as client:
        assert client.get('/ui/events').status_code==401
        assert client.post('/ui/login',json={'username':'pimientero','password':'incorrecta'},headers={'X-Demo-Request':'1'}).status_code==401
        assert login(client).status_code==200
        assert 'httponly' in login(client).headers['set-cookie'].lower()
        assert client.get('/ui/session').status_code==200
        assert client.post('/ui/simulate',json={'station':'PC08','defect':'Golpes'}).status_code==403
        h={'X-Demo-Request':'1'}
        assert client.post('/ui/simulate',json={'station':'PC08','defect':'Desface de cacha'},headers=h).status_code==422
        event=client.post('/ui/simulate',json={'station':'PC08','defect':'Golpes'},headers=h).json()
        rows=client.get('/ui/events',params={'station':'PC08','defect':'Golpes','date':event['stamp'][:10]}).json()['events']
        assert rows and all(x['station']=='PC08' and x['defect']=='Golpes' for x in rows)
        assert client.get('/ui/events?date=2000-01-01').json()['events']==[]
        for station in ('PC10','PC12'):
            # Explicit demo events; the new app never seeds hidden statistics.
            client.post('/ui/simulate',json={'station':station,'defect':'Desface de cacha'},headers=h)
            rows=client.get('/ui/events',params={'station':station,'defect':'Desface de cacha'}).json()['events']
            assert rows and all(r['station']==station for r in rows)
        assert client.post('/ui/logout',headers=h).status_code==200
        assert client.get('/ui/events').status_code==401
    with TestClient(ui) as client:
        login(client)
        assert any(x['id']==event['id'] for x in client.get('/ui/events?station=PC08').json()['events'])

def test_proxy_preserves_authorization(monkeypatch):
    from app import ui as module
    captured=[]
    class MockClient:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def get(self,url,headers):
            captured.append(headers['Authorization'])
            with TestClient(api) as backend:   # `with` ejecuta el lifespan (carga el motor)
                return backend.get('/info',headers=headers)
    monkeypatch.setattr(module.httpx,'AsyncClient',MockClient)
    with TestClient(ui) as client:
        assert client.get('/info').status_code==401
        assert client.get('/info',headers={'Authorization':'Bearer test-only-token'}).status_code==200
    assert captured==['','Bearer test-only-token']

def test_inspeccion_con_modelo_desde_la_ui(monkeypatch):
    """La UI reenvía la foto a /predict con las credenciales del servidor y guarda un evento «MODELO»."""
    from app import rbac
    monkeypatch.setenv('API_USER', 'ui-servidor')
    monkeypatch.setenv('API_PASSWORD', 'clave-del-servidor')
    enviado = {}

    class Respuesta:
        status_code = 200
        def json(self):
            return {'verdict': 'DEFECTO', 'confidence': 0.61, 'mode': 'b', 'image_size': [800, 600],
                    'inference_ms': 512.0, 'detections': [{'bbox': [100, 200, 50, 40], 'score': 0.9}]}

    class MockClient:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, files, data, headers):
            enviado.update(url=url, files=files, data=data, auth=headers['Authorization'])
            return Respuesta()

    monkeypatch.setattr(rbac.httpx, 'AsyncClient', MockClient)
    foto = b'\xff\xd8\xff\xe0' + b'0' * 100
    h = {'X-Demo-Request': '1'}
    with TestClient(ui) as client:
        assert client.post('/ui/inspect', files={'file': ('a.jpg', foto, 'image/jpeg')}, headers=h).status_code == 401
        login(client)
        assert client.post('/ui/inspect', files={'file': ('a.jpg', foto, 'image/jpeg')}).status_code == 403
        assert client.post('/ui/inspect', files={'file': ('a.txt', b'x', 'text/plain')}, headers=h).status_code == 415
        assert client.post('/ui/inspect', files={'file': ('a.jpg', foto, 'image/jpeg')},
                           data={'modelo': 'X'}, headers=h).status_code == 422
        r = client.post('/ui/inspect', files={'file': ('a.jpg', foto, 'image/jpeg')},
                        data={'modelo': 'A09-9'}, headers=h)
        assert r.status_code == 200, r.text
        ev = r.json()
        assert ev['origin'] == 'MODELO' and ev['verdict'] == 'Defecto' and ev['defect'] == 'Golpes'
        assert ev['confidence'] == 61.0 and ev['image_id'].startswith('IMG-') and ev['blade_model'] == 'A09-9'
        assert enviado['url'].endswith('/predict') and enviado['data'] == {'modelo': 'A09-9'}
        assert enviado['auth'].startswith('Basic ')   # credenciales del servidor, no del navegador
        img = client.get(f"/ui/images/{ev['id']}")
        assert img.status_code == 200 and img.content == foto
        assert any(x['id'] == ev['id'] for x in client.get('/ui/events?station=PC08').json()['events'])
    with TestClient(ui) as anonimo:
        assert anonimo.get(f"/ui/images/{ev['id']}").status_code == 401
