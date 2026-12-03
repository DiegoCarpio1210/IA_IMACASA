"""
Generador del dataset PC08 (Enderezado) para PatchCore.

Parte de hojas reales ya alineadas (carpeta base/: imagen + máscara de la hoja) y produce
variaciones realistas de captura. Los golpes de prueba son SINTÉTICOS y llevan máscara.

Uso:
    python generar_dataset.py --base base --salida dataset_pc08_patchcore --semilla 2026

Decisiones pensadas para PatchCore:
- Orientación canónica fija (punta a la izquierda, mango fuera de cuadro): PatchCore compara
  parches por posición, así que la variación geométrica se mantiene pequeña (±3°, ±4 % escala,
  leve perspectiva), como pasaría con una pieza bien apoyada en la banda.
- Fondo uniforme gris (como un fondo de captura controlado) con leve variación de nivel.
- Variación fuerte de iluminación (brillo, contraste, gamma, balance de blancos, sombras y
  bandas de reflejo), que es lo que más cambia en una superficie de acero pulido.
- División por foto de origen: ninguna foto base aparece a la vez en entrenamiento y prueba.
"""
import argparse, csv, json, os, shutil
import cv2
import numpy as np

CW, CH, BG = 1024, 320, 128

# ---------------------------------------------------------------------------------------------
# Asignación de fotos base a cada partición (por foto de origen, nunca mezcladas)
# ---------------------------------------------------------------------------------------------
PARTICIONES = {
    "train_good": ["imacasa_A09-9_sup_h1", "imacasa_A09-9_sup_v1", "imacasa_A06-9_sup_1"],
    "test_good": ["imacasa_A09-9_sup_h2", "imacasa_A09-9_sup_v2", "imacasa_A06-9_sup_2"],
    "test_golpe": ["imacasa_A09-9_sup_h2", "imacasa_A09-9_sup_v2", "imacasa_A06-9_sup_2"],
    "test_otra_familia": ["truper_15868_sup_1"],
}
CANTIDAD = {"train_good": 140, "test_good": 20, "test_golpe": 20, "test_otra_familia": 20}  # por foto base
CARPETA = {"train_good": "train/good", "test_good": "test/good",
           "test_golpe": "test/golpe", "test_otra_familia": "test/otra_familia_truper",
           "test_usada": "test/usada_imacasa", "test_golpe_real": "test/golpe_real_m11-4"}
# Fase 2 (fotos de tienda, 1 dic): nueva familia F10 y una SEGUNDA pieza física de A09-9 (p2).
# La pieza A09-9 #2 se usa solo en prueba: el modelo nunca la ve en entrenamiento.
# Se genera después de la fase 1, así las 560 imágenes originales quedan idénticas.
FASE2 = [  # (partición, foto base, cantidad, umbral de grabado para ubicar golpes)
    ("train_good", "imacasa_F10_sup_1", 140, 32),
    ("test_good", "imacasa_F10_sup_2", 20, 32),
    ("test_good", "imacasa_A09-9p2_sup_h1", 20, 32),
    ("test_good", "imacasa_A09-9p2_sup_h2", 20, 32),
    ("test_good", "imacasa_A09-9p2_sup_v2", 20, 32),
    ("test_golpe", "imacasa_F10_sup_2", 20, 32),
    ("test_golpe", "imacasa_A09-9p2_sup_h1", 20, 32),
    ("test_golpe", "imacasa_A09-9p2_sup_h2", 20, 32),
    ("test_golpe", "imacasa_A09-9p2_sup_v2", 20, 32),
]
# Fase 3 (1 dic, noche): A09-9 USADO (foto real de internet, fondo quitado por el usuario).
# Pieza física distinta (#3), con desgaste de uso: rayones, mellas en el filo y manchas.
# No es un defecto de enderezado: es una prueba aparte de "otra condición de superficie".
FASE3 = [("test_usada", "imacasa_A09-9usada_sup_1", 20, 32)]
# Fase 4 (2 dic): machete IMACASA M11-4 comprado por el equipo (pieza física #1 de esa familia).
# - Fotos OK de antes de dañarlo: cara A 7 entrenamiento + 3 prueba; cara B 3 + 1.
# - Golpes SINTÉTICOS sobre las bases de prueba OK (igual que en las otras familias).
# - Golpes REALES: el equipo golpeó la cara A con un ladrillo. Quedaron marcas de impacto superficiales
#   (rayado blanco y, en una foto, residuo de ladrillo). No se ve hundimiento con luz difusa.
#   Máscara = zona dañada por consenso de las 6 fotos (scripts/mascara_consenso.py), en bases_reales/gt_real/.
M = "imacasa_M11-4_"
FASE4 = ([("train_good", f"{M}caraA_ok_{i:02d}", 40, 50) for i in (1, 2, 3, 5, 6, 8, 9)] +
         [("train_good", f"{M}caraB_ok_{i:02d}", 40, 50) for i in (1, 2, 4)] +
         [("test_good", f"{M}caraA_ok_{i:02d}", 20, 50) for i in (4, 7, 10)] + [("test_good", f"{M}caraB_ok_03", 20, 50)] +
         [("test_golpe", f"{M}caraA_ok_{i:02d}", 20, 50) for i in (4, 7, 10)] + [("test_golpe", f"{M}caraB_ok_03", 20, 50)] +
         [("test_golpe_real", f"{M}caraA_{n}", 10, 50) for n in
          ("impacto_1311", "impacto_1314", "impacto_131528", "impacto_131532", "impacto_131535", "impactoresiduo_1306")])
# Fase 5 (2 dic, tarde): golpes con ladrillo en la CARA B. 3 fotos distintas (1 con residuo, 2 limpias;
# el equipo mandó 4 limpias pero 3 eran la misma foto). Máscara por foto (scripts/mascara_por_foto.py),
# porque las limpias se tomaron en diagonal y la zona no coincide entre fotos.
FASE5 = [("test_golpe_real", f"{M}caraB_{n}", 10, 50) for n in ("impactoresiduo_131718", "impacto_132755", "impacto_132823")]


def FAMILIA(n):
    for k, v in (("A09-9", "IMACASA A09-9"), ("A06-9", "IMACASA A06-9"), ("F10", "IMACASA F10"), ("M11-4", "IMACASA M11-4")):
        if k in n:
            return v
    return "TRUPER 15868"


def PIEZA(n):
    if "usada" in n:
        return FAMILIA(n) + " #3 (usada, internet)"
    if "M11-4" in n:
        return FAMILIA(n) + " #1 (comprado por el equipo)"
    return FAMILIA(n) + (" #2 (tienda)" if "p2_" in n else " #1")


PIEZAS_EN_TRAIN = ({PIEZA(n) for n in PARTICIONES["train_good"]} | {PIEZA(b) for p, b, _, _ in FASE2 if p == "train_good"}
                   | {PIEZA(b) for p, b, _, _ in FASE4 if p == "train_good"})


def cargar_base(carpeta, nombre):
    img = cv2.imread(os.path.join(carpeta, nombre + ".png"))
    m = cv2.imread(os.path.join(carpeta, nombre + "_mask.png"), 0) > 127
    return img, m


# ---------------------------------------------------------------------------------------------
# Golpes / abolladuras sintéticos (simulados como relieve visto con luz rasante)
# ---------------------------------------------------------------------------------------------
def zona_valida(img, m, umbral=70):
    """Interior de la hoja, lejos del borde y del grabado de la marca."""
    E = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    interior = cv2.erode(m.astype(np.uint8), E(22)) > 0
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    texto = cv2.dilate(((gris < umbral) & m).astype(np.uint8), E(18)) > 0
    return interior & ~texto


def un_golpe(alto, ancho, cx, cy, rx, ry, ang, prof):
    yy, xx = np.mgrid[0:alto, 0:ancho].astype(np.float32)
    c, s = np.cos(ang), np.sin(ang)
    u = ((xx - cx) * c + (yy - cy) * s) / rx
    v = (-(xx - cx) * s + (yy - cy) * c) / ry
    return -prof * np.exp(-(u ** 2 + v ** 2) * 1.6)


def aplicar_golpes(img, m, rng, umbral=70):
    h, w = m.shape
    zona = np.argwhere(zona_valida(img, m, umbral))
    tipo = rng.choice(["abolladura", "golpe_mordaza", "golpes_multiples"], p=[0.45, 0.3, 0.25])
    sev = rng.choice(["leve", "media", "fuerte"], p=[0.35, 0.4, 0.25])
    amp = {"leve": 22, "media": 38, "fuerte": 60}[sev]
    altura = np.zeros((h, w), np.float32)
    golpes = []
    if tipo == "abolladura":
        centros = [zona[rng.integers(len(zona))]]
        for (cy, cx) in centros:
            r = rng.uniform(7, 20); golpes.append((cx, cy, r * rng.uniform(1, 1.6), r, rng.uniform(0, np.pi)))
    elif tipo == "golpe_mordaza":
        cy, cx = zona[rng.integers(len(zona))]
        n = rng.integers(2, 5); paso = rng.uniform(10, 18); ang = rng.uniform(-0.3, 0.3)
        for i in range(n):
            golpes.append((cx + i * paso * np.cos(ang), cy + i * paso * np.sin(ang),
                           rng.uniform(3, 6), rng.uniform(6, 10), ang + rng.uniform(-0.2, 0.2)))
    else:
        for _ in range(rng.integers(2, 4)):
            cy, cx = zona[rng.integers(len(zona))]; r = rng.uniform(5, 12)
            golpes.append((cx, cy, r * rng.uniform(1, 1.5), r, rng.uniform(0, np.pi)))
    for (cx, cy, rx, ry, a) in golpes:
        altura += un_golpe(h, w, cx, cy, rx, ry, a, 1.0)
    # sombreado tipo luz rasante: derivada de la altura en la dirección de la luz
    luz = rng.uniform(0, 2 * np.pi)
    gx = cv2.Sobel(altura, cv2.CV_32F, 1, 0, ksize=5); gy = cv2.Sobel(altura, cv2.CV_32F, 0, 1, ksize=5)
    somb = gx * np.cos(luz) + gy * np.sin(luz)
    somb = somb / (np.abs(somb).max() + 1e-6)
    delta = amp * somb + 0.35 * amp * altura          # brillo/sombra + leve oscurecimiento al centro
    delta += rng.normal(0, 2.0, delta.shape) * (np.abs(altura) > 0.15)  # textura del metal deformado
    delta *= m
    out = np.clip(img.astype(np.float32) + delta[..., None], 0, 255).astype(np.uint8)
    mascara = ((np.abs(altura) > 0.12) & m).astype(np.uint8) * 255
    return out, mascara, {"tipo_golpe": tipo, "severidad": sev, "n_marcas": len(golpes)}


# ---------------------------------------------------------------------------------------------
# Variaciones de captura
# ---------------------------------------------------------------------------------------------
def transformar_geometria(img, m, extra, rng, intentos=30):
    for _ in range(intentos):
        ang = rng.uniform(-3, 3); esc = rng.uniform(0.92, 1.0)
        tx = rng.uniform(-22, 22); ty = rng.uniform(-14, 14)
        A = cv2.getRotationMatrix2D((CW / 2, CH / 2), ang, esc); A[:, 2] += (tx, ty)
        H = np.vstack([A, [0, 0, 1]]).astype(np.float64)
        # leve perspectiva: cámara no perfectamente paralela
        j = rng.uniform(-0.012, 0.012, (4, 2)) * [CW, CH]
        src = np.float32([[0, 0], [CW, 0], [CW, CH], [0, CH]])
        P = cv2.getPerspectiveTransform(src, (src + j).astype(np.float32))
        T = P @ H
        mm = cv2.warpPerspective(m.astype(np.uint8) * 255, T, (CW, CH), flags=cv2.INTER_NEAREST)
        ys, xs = np.nonzero(mm)
        if len(xs) and xs.min() > 4 and xs.max() < CW - 5 and ys.min() > 4 and ys.max() < CH - 5:
            im = cv2.warpPerspective(img, T, (CW, CH), flags=cv2.INTER_LINEAR,
                                     borderMode=cv2.BORDER_CONSTANT, borderValue=(BG, BG, BG))
            ex = None if extra is None else cv2.warpPerspective(extra, T, (CW, CH), flags=cv2.INTER_NEAREST)
            return im, mm > 127, ex, {"rot_grados": round(ang, 2), "escala": round(esc, 3),
                                       "desplaz_px": [round(tx, 1), round(ty, 1)]}
    raise RuntimeError("no se encontró una transformación que deje la hoja dentro del cuadro")


def variar_luz(img, m, rng):
    f = img.astype(np.float32)
    p = {}
    # fondo: uniforme con leve variación de nivel
    nivel = rng.uniform(118, 138); p["fondo"] = round(nivel, 1)
    a = cv2.GaussianBlur(m.astype(np.float32), (5, 5), 0)[..., None]
    f = f * a + nivel * (1 - a)
    # brillo, contraste, gamma, balance de blancos
    b = rng.uniform(0.85, 1.10); c = rng.uniform(0.85, 1.15); g = rng.uniform(0.85, 1.2)
    f = (f - 128) * c + 128; f = f * b
    f = 255 * np.clip(f / 255, 0, 1) ** g
    wb = rng.uniform(0.975, 1.025, 3); f = f * wb
    p.update(brillo=round(b, 3), contraste=round(c, 3), gamma=round(g, 3), balance=[round(x, 3) for x in wb])
    # sombra suave (degradado)
    if rng.random() < 0.5:
        ang = rng.uniform(0, 2 * np.pi); yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
        t = (xx * np.cos(ang) + yy * np.sin(ang)); t = (t - t.min()) / (t.max() - t.min() + 1e-6)
        k = rng.uniform(0.75, 0.95); f *= (k + (1 - k) * t)[..., None]; p["sombra"] = round(k, 2)
    # banda de reflejo sobre el acero (como las que se ven en las fotos reales)
    if rng.random() < 0.6:
        x0 = rng.uniform(0.1, 0.9) * CW; ancho = rng.uniform(25, 120); amp = rng.uniform(8, 32)
        inc = rng.uniform(-0.4, 0.4); yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
        d = (xx - x0) - inc * (yy - CH / 2)
        f += (amp * np.exp(-(d / ancho) ** 2) * m)[..., None]; p["reflejo"] = [round(x0), round(ancho), round(amp, 1)]
    # ruido de sensor
    s = rng.uniform(0, 5); f += rng.normal(0, s, f.shape); p["ruido"] = round(s, 2)
    f = np.clip(f, 0, 255).astype(np.uint8)
    # desenfoque o movimiento leve
    r = rng.random()
    if r < 0.25:
        sg = rng.uniform(0.4, 1.0); f = cv2.GaussianBlur(f, (0, 0), sg); p["desenfoque"] = round(sg, 2)
    elif r < 0.37:
        k = int(rng.integers(3, 6)); ker = np.zeros((k, k), np.float32); ker[k // 2, :] = 1 / k
        f = cv2.filter2D(f, -1, ker); p["movimiento_px"] = k
    return f, p


# ---------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True); ap.add_argument("--salida", required=True)
    ap.add_argument("--semilla", type=int, default=2026)
    a = ap.parse_args()
    rng = np.random.default_rng(a.semilla)
    if os.path.exists(a.salida): shutil.rmtree(a.salida)
    for c in list(CARPETA.values()) + ["ground_truth/golpe", "ground_truth/golpe_real_m11-4"]:
        os.makedirs(os.path.join(a.salida, c), exist_ok=True)
    filas = []
    contador = {}

    def generar(part, nb, n, umbral):
        img0, m0 = cargar_base(a.base, nb)
        for _ in range(n):
            k = contador[part] = contador.get(part, 0) + 1
            info = {}
            img, m, mk = img0, m0, None
            if part == "test_golpe":
                img, mk, info = aplicar_golpes(img0, m0, rng, umbral)
            elif part == "test_golpe_real":
                mk = cv2.imread(os.path.join(a.base, "gt_real", nb + ".png"), 0)
                info = {"tipo_golpe": "marcas_impacto_ladrillo" + ("_con_residuo" if "residuo" in nb else ""), "severidad": "real"}
            img, m, mk, geo = transformar_geometria(img, m, mk, rng)
            img, luz = variar_luz(img, m, rng)
            pref = {"train_good": "ok", "test_good": "ok", "test_golpe": "golpe", "test_otra_familia": "truper", "test_usada": "usada", "test_golpe_real": "golpereal"}[part]
            nombre = f"{pref}_{k:04d}"
            q = int(rng.integers(85, 98))
            cv2.imwrite(os.path.join(a.salida, CARPETA[part], nombre + ".jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, q])
            ruta_mask = ""
            if mk is not None:
                ruta_mask = f"ground_truth/{'golpe_real_m11-4' if part == 'test_golpe_real' else 'golpe'}/{nombre}.png"
                cv2.imwrite(os.path.join(a.salida, ruta_mask), ((mk > 127).astype(np.uint8)) * 255)
            filas.append({
                "archivo": f"{CARPETA[part]}/{nombre}.jpg", "particion": part.split("_")[0],
                "clase": {"train_good": "good", "test_good": "good", "test_golpe": "golpe",
                          "test_otra_familia": "otra_familia", "test_usada": "usada_desgaste",
                          "test_golpe_real": "golpe_superficial_real"}[part],
                "familia": FAMILIA(nb), "pieza_fisica": PIEZA(nb),
                "pieza_vista_en_train": "si" if PIEZA(nb) in PIEZAS_EN_TRAIN else "no",
                "foto_base": nb, "sintetica": {"test_golpe": "variacion+golpe_sintetico", "test_golpe_real": "variacion (defecto real)"}.get(part, "variacion"),
                "tipo_golpe": info.get("tipo_golpe", ""), "severidad": info.get("severidad", ""),
                "mascara": ruta_mask, "calidad_jpeg": q,
                "parametros": json.dumps({**geo, **luz}, ensure_ascii=False)})

    for part, bases in PARTICIONES.items():          # fase 1: las 560 originales
        for nb in bases:
            generar(part, nb, CANTIDAD[part], 70)
    for part, nb, n, umbral in FASE2:                 # fase 2: fotos de tienda
        generar(part, nb, n, umbral)
    for part, nb, n, umbral in FASE3:                 # fase 3: machete usado
        generar(part, nb, n, umbral)
    for part, nb, n, umbral in FASE4:                 # fase 4: M11-4 del equipo (OK y golpes reales)
        generar(part, nb, n, umbral)
    for part, nb, n, umbral in FASE5:                 # fase 5: golpes reales en la cara B del M11-4
        generar(part, nb, n, umbral)
    with open(os.path.join(a.salida, "etiquetas.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys())); w.writeheader(); w.writerows(filas)
    print("imagenes:", len(filas))


if __name__ == "__main__":
    main()
