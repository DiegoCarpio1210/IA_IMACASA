"""Pruebas del preproceso y del postproceso, sin modelo."""
import numpy as np

from app.inference import postprocess
from app.inference.preprocess import CH, CW, caja_a_original, preprocesar
from app.inference.schemas import Detection, Prediction


def test_confianza_en_rango_y_monotona():
    assert postprocess.confianza(0.5, 0.5) == 0.5
    assert postprocess.confianza(1.0, 0.5) == 1.0 and postprocess.confianza(0.0, 0.5) == 1.0
    assert postprocess.confianza(0.7, 0.5) < postprocess.confianza(0.9, 0.5)


def test_regiones_solo_dentro_de_la_hoja():
    mapa = np.zeros((CH, CW), np.float32)
    mapa[100:140, 200:260] = 0.9          # dentro de la hoja
    mapa[0:30, 0:60] = 0.95               # en el fondo: no debe salir
    mascara = np.zeros((CH, CW), bool)
    mascara[60:260, 50:950] = True
    r = postprocess.regiones(mapa, mascara, 0.5)
    assert len(r) == 1
    (x, y, w, h), s = r[0]
    assert (x, y, w, h) == (200, 100, 60, 40) and abs(s - 0.9) < 1e-6


def test_caja_vuelve_a_la_foto_original():
    img = np.full((600, 800, 3), 230, np.uint8)
    img[250:330, 100:650] = 150
    img[255:325, 650:760] = 20
    pre = preprocesar(img)
    # una caja de todo el lienzo debe quedar dentro de la foto
    x, y, w, h = caja_a_original([0, 0, CW, CH], pre.T, (800, 600))
    assert 0 <= x <= 800 and 0 <= y <= 600 and x + w <= 800 and y + h <= 600


def test_contrato_por_modo():
    base = dict(verdict="DEFECTO", confidence=0.8, image_size=[10, 10], inference_ms=1.0,
                detections=[Detection(bbox=[1, 2, 3, 4], score=0.9, label="golpe")])
    assert "detections" not in Prediction(mode="a", **base).para_modo()
    assert "label" not in Prediction(mode="b", **base).para_modo()["detections"][0]
    assert Prediction(mode="c", **base).para_modo()["detections"][0]["label"] == "golpe"


def test_motor_patchcore_normaliza_por_umbral_del_modelo():
    """0,5 normalizado = umbral del modelo de machete; el mapa por parche se lleva al tamaño del lienzo."""
    from types import SimpleNamespace

    from app.inference.engine import PatchCoreEngine

    m = PatchCoreEngine.__new__(PatchCoreEngine)
    m.modelos, m.modelo_defecto = {"M11-4": 2.0, "A09-9": 4.0}, "M11-4"
    mapa = np.zeros((20, 64), np.float32)
    mapa[5, 10] = 2.0
    m._modelo = SimpleNamespace(predict=lambda img: SimpleNamespace(anomaly_score=2.0, anomaly_map=mapa))
    lienzo = np.zeros((CH, CW, 3), np.uint8)
    s, mp = m.predecir(lienzo)                 # modelo por defecto (umbral 2.0)
    assert abs(s - 0.5) < 1e-6 and mp.shape == (CH, CW) and mp.max() > 0
    s, _ = m.predecir(lienzo, "A09-9")         # umbral 4.0 -> mismo puntaje queda por debajo
    assert abs(s - 0.25) < 1e-6


def test_lienzo_del_dataset_se_usa_tal_cual():
    """Una imagen que ya es lienzo 1024 x 320 no se re-alinea (re-alinearla la voltea y deforma)."""
    img = np.full((CH, CW, 3), 120, np.uint8)
    img[110:210, 80:900] = 200                       # hoja
    pre = preprocesar(img)
    assert pre.segmentada and np.array_equal(pre.lienzo, img)
    assert pre.mascara[160, 500] and not pre.mascara[20, 20]
    assert caja_a_original([100, 120, 50, 40], pre.T, (CW, CH)) == [100, 120, 50, 40]
    chico = preprocesar(img[::2, ::2].copy())         # 512 x 160 -> se escala al lienzo
    assert chico.lienzo.shape[:2] == (CH, CW)
    assert caja_a_original([100, 120, 50, 40], chico.T, (CW // 2, CH // 2)) == [50, 60, 25, 20]