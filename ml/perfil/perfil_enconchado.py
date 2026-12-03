"""
Método de perfil para ENCONCHADO (PC08 Enderezado) · sin aprendizaje.

Foto de perfil: hoja acostada sobre la mesa, celular a la altura de la mesa, mirando el canto.
Si la hoja está recta y apoyada, la hoja y su línea de apoyo/sombra se ven pegadas.
Si la punta quedó levantada (enconchado), aparece una franja clara entre la hoja y su apoyo
que CRECE hacia la punta.

Pasos:
 1. Silueta oscura de hoja + mango (gris < UMBRAL_GRIS), componente alargado más grande.
 2. Se normaliza el tamaño: la pieza se reescala a LARGO_REF px de largo.
 3. Punta = extremo más delgado. En cada columna de la mitad de la punta (sin el último 3 %),
    se cuenta la franja clara entre el primer y el último píxel oscuro.
 4. Se ajusta una recta a la franja (separación vs. distancia a la punta).
    "enconchado" si la franja máxima >= UMBRAL_FRANJA_REL del largo Y la pendiente < UMBRAL_PENDIENTE
    (pendiente negativa = la separación es mayor cerca de la punta).

Uso:
  python perfil_enconchado.py medir <foto> [<foto> ...]
  python perfil_enconchado.py set --positivas <carpeta> --control <carpeta> --salida <carpeta> [--n 30]
"""
import argparse, csv, glob, json, os, shutil, sys
import cv2, numpy as np

UMBRAL_GRIS = 150         # tope del umbral de "oscuro" (se baja si la foto está más oscura)
LARGO_REF = 600            # px de largo de la pieza (hoja + mango visible) tras normalizar
UMBRAL_FRANJA_REL = 0.006  # 0,6 % del largo (≈ 3,6 px a 600 px)
UMBRAL_PENDIENTE = -4.0    # la franja debe crecer claramente hacia la punta (px por largo de hoja).
# Calibración (2 dic): con solo la franja (>= 0,6 %) y pendiente < 0 hubo 3 falsas alarmas en 72 controles
# rectos (fotos del lado del filo con reflejos en la punta, pendiente entre -0,6 y -1,4). En este set las
# pendientes fueron: enconchado -12,1 a -8,6; recto -1,7 a +2,0. Se fijó -4 entre ambos grupos.
# OJO: umbral ajustado con los MISMOS datos que se reportan; falta validarlo con fotos nuevas.


def umbral(g):
    """Umbral relativo a la mesa (la mediana de la imagen es mesa clara): soporta cambios de luz."""
    return min(UMBRAL_GRIS, 0.72 * float(np.median(g)))


def silueta(img):
    """Pieza oscura sobre la mesa clara. Si el fondo de atrás (plantas, bolsa) también es oscuro y se
    une a la pieza, se busca la pieza en una franja: subiendo desde abajo, la primera fila donde aparece
    algo oscuro es el borde de abajo de la pieza; se toma una franja de 7 % del alto hacia arriba."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    u = umbral(g)
    m = (cv2.GaussianBlur(g, (3, 3), 0) < u).astype(np.uint8)
    H, W = m.shape
    fr = cv2.blur(m.astype(np.float32), (1, 1)).mean(1)
    fr = np.convolve(fr, np.ones(5) / 5, "same")
    abajo = next((y for y in range(H - 6, 0, -1) if fr[y] > 0.12), None)
    if abajo is not None and m[: int(0.15 * H)].mean() > 0.3:     # fondo oscuro arriba: recortar franja
        roi = np.zeros_like(m); roi[max(0, abajo - int(0.07 * H)):abajo + 4] = 1; m &= roi
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    mejor, puntaje = 0, 0
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if w > 4 * h and a > 200 and w > puntaje:      # alargado y horizontal
            mejor, puntaje = i, w
    if not mejor:
        raise ValueError("no se encontró una pieza alargada")
    return (lab == mejor), g, u


def medir(img):
    m, _, _ = silueta(img)
    xs = np.nonzero(m.any(0))[0]; L = xs.max() - xs.min()
    s = LARGO_REF / L
    img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    m, g, u = silueta(img)
    xs = np.nonzero(m.any(0))[0]; x0, x1 = xs.min(), xs.max(); L = x1 - x0
    alto = np.array([m[:, x].sum() for x in range(x0, x1 + 1)])
    punta_izq = alto[: L // 5].mean() < alto[-L // 5:].mean()
    cols = range(x0 + int(0.03 * L), x0 + L // 2) if punta_izq else range(x1 - L // 2, x1 - int(0.03 * L))
    d, sep = [], []
    for x in cols:
        idx = np.nonzero(m[:, x])[0]
        if len(idx) < 2: continue
        tramo = g[idx[0]:idx[-1] + 1, x] >= u
        d.append(abs(x - (x0 if punta_izq else x1)) / L); sep.append(int(tramo.sum()))
    d, sep = np.array(d), np.array(sep, float)
    pend = float(np.polyfit(d, sep, 1)[0]) if len(d) > 5 else 0.0
    sep_s = np.convolve(sep, np.ones(5) / 5, "same")
    maxrel = float(sep_s.max() / L)
    return {"largo_px": int(L), "franja_max_px": round(float(sep_s.max()), 2), "franja_max_rel": round(maxrel, 4),
            "pendiente_px_por_largo": round(pend, 2),
            "enconchado": bool(maxrel >= UMBRAL_FRANJA_REL and pend < UMBRAL_PENDIENTE)}, (d, sep)


def variar(img, rng):
    """Variaciones de captura: rotación ±3°, escala, leve perspectiva, luz, ruido, desenfoque y JPEG."""
    H, W = img.shape[:2]
    ang = rng.uniform(-3, 3); esc = rng.uniform(0.9, 1.1)
    A = np.vstack([cv2.getRotationMatrix2D((W / 2, H / 2), ang, esc), [0, 0, 1]])
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]]); j = rng.uniform(-0.015, 0.015, (4, 2)) * [W, H]
    T = cv2.getPerspectiveTransform(src, (src + j).astype(np.float32)) @ A
    f = cv2.warpPerspective(img, T, (W, H), borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    b = rng.uniform(0.85, 1.1); c = rng.uniform(0.85, 1.15); gm = rng.uniform(0.85, 1.2)
    f = ((f - 128) * c + 128) * b; f = 255 * np.clip(f / 255, 0, 1) ** gm
    f += rng.normal(0, rng.uniform(0, 4), f.shape); f = np.clip(f, 0, 255).astype(np.uint8)
    s = rng.uniform(0, 1.0)
    if s > 0.4: f = cv2.GaussianBlur(f, (0, 0), s)
    q = int(rng.integers(85, 98)); f = cv2.imdecode(cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, q])[1], 1)
    return f, {"rot_grados": round(ang, 2), "escala": round(esc, 3), "brillo": round(b, 2), "contraste": round(c, 2),
               "gamma": round(gm, 2), "desenfoque": round(s, 2), "jpeg": q}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "medir":
        for f in sys.argv[2:]:
            print(f, medir(cv2.imread(f))[0])
        return
    ap = argparse.ArgumentParser(); ap.add_argument("modo"); ap.add_argument("--positivas", required=True)
    ap.add_argument("--control", required=True); ap.add_argument("--salida", required=True)
    ap.add_argument("--n", type=int, default=30); ap.add_argument("--n_control", type=int, default=5)
    ap.add_argument("--semilla", type=int, default=2026); a = ap.parse_args(); rng = np.random.default_rng(a.semilla)
    if os.path.exists(a.salida): shutil.rmtree(a.salida)
    filas = []
    for carpeta, clase, n in ((a.positivas, "enconchado", a.n), (a.control, "recto", a.n_control)):
        dst = os.path.join(a.salida, "enconchado_real_m11-4" if clase == "enconchado" else "control_recto_m11-4")
        os.makedirs(os.path.join(dst, "originales"), exist_ok=True)
        for f in sorted(glob.glob(os.path.join(carpeta, "*.*"))):
            nb = os.path.splitext(os.path.basename(f))[0]; img = cv2.imread(f)
            shutil.copy(f, os.path.join(dst, "originales", os.path.basename(f)))
            r, _ = medir(img); filas.append({"archivo": f"{os.path.basename(dst)}/originales/{os.path.basename(f)}",
                                             "clase": clase, "foto_base": nb, "tipo": "original", **r, "parametros": "{}"})
            for k in range(1, n + 1):
                v, p = variar(img, rng); ar = f"{os.path.basename(dst)}/{nb}_var{k:02d}.jpg"
                cv2.imwrite(os.path.join(a.salida, ar), v, [cv2.IMWRITE_JPEG_QUALITY, 95])
                r, _ = medir(v); filas.append({"archivo": ar, "clase": clase, "foto_base": nb, "tipo": "variacion", **r,
                                               "parametros": json.dumps(p)})
    with open(os.path.join(a.salida, "etiquetas_perfil.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys())); w.writeheader(); w.writerows(filas)
    for clase in ("enconchado", "recto"):
        r = [x for x in filas if x["clase"] == clase]
        print(f"{clase}: n={len(r)} detectadas={sum(x['enconchado'] for x in r)} "
              f"franja_rel mediana={np.median([x['franja_max_rel'] for x in r]):.4f}")


if __name__ == "__main__":
    main()
