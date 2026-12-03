"""
Set de prueba del MÉTODO DE PERFIL para ondulación (PC08 Enderezado).

- Positivos: imágenes SINTÉTICAS generadas con Gemini (hoja ondulada, sin mango).
- Control negativo: lomos de hojas IMACASA REALES (rectos), de las bases del dataset PatchCore.
A cada imagen base se le generan variaciones de captura y se mide la ondulación del lomo.

Método (sin aprendizaje): silueta -> alineación horizontal -> borde superior (lomo) columna por
columna -> línea base = polinomio de grado 2 (absorbe una curva suave, no ondas alternadas) ->
desviación -> amplitud relativa al ancho de la hoja y número de crestas/valles.

Uso:
  python perfil_ondulacion.py --gemini carpeta_gemini --control carpeta_bases --salida set_perfil
"""
import argparse, csv, glob, json, os, shutil
import cv2, numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks

ALTO = 400  # alto del lienzo de salida; el ancho sale de la proporción


def mascara_gemini(img):
    s = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 1]
    m = (cv2.GaussianBlur(s, (5, 5), 0) > 35).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    m = (lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = np.zeros_like(m); cv2.drawContours(out, cnts, -1, 1, -1)
    return out


def alinear(img, m, fondo):
    """Rota para dejar el eje largo horizontal, punta a la izquierda y espiga a la derecha."""
    ys, xs = np.nonzero(m); pts = np.stack([xs, ys], 1).astype(float); c = pts.mean(0)
    ev, evec = np.linalg.eigh(np.cov((pts - c).T)); ax = evec[:, np.argmax(ev)]
    ang = np.degrees(np.arctan2(ax[1], ax[0]))
    H, W = m.shape; D = int(np.hypot(H, W)) + 40
    M = cv2.getRotationMatrix2D(tuple(c), ang, 1.0); M[:, 2] += (D / 2 - c)
    ri = cv2.warpAffine(img, M, (D, D), borderValue=(fondo,) * 3)
    rm = cv2.warpAffine(m, M, (D, D), flags=cv2.INTER_NEAREST)
    cols = np.nonzero(rm.any(0))[0]; x0, x1 = cols.min(), cols.max(); L = x1 - x0
    ancho = rm.sum(0)
    if ancho[x0:x0 + L // 5].mean() < ancho[x1 - L // 5:x1].mean():   # la espiga (angosta) a la derecha
        ri = cv2.rotate(ri, cv2.ROTATE_180); rm = cv2.rotate(rm, cv2.ROTATE_180)
    ys, xs = np.nonzero(rm); pad = 30
    y0, y1, x0, x1 = max(0, ys.min() - pad), ys.max() + pad, max(0, xs.min() - pad), xs.max() + pad
    return ri[y0:y1, x0:x1], rm[y0:y1, x0:x1]


UMBRAL_AMP = 0.12      # amplitud pico a pico del lomo / ancho de la hoja
UMBRAL_EXTREMOS = 3    # crestas + valles mínimos para considerar "ondas alternadas"


def medir_lomo(m, recorte_der=0.0):
    """Ondulación del lomo (borde superior). recorte_der: fracción final a ignorar (espiga).
    - Suavizado de 1,5 % del largo: elimina ruido de segmentación, conserva las ondas.
    - Línea base: polinomio de grado 2 (absorbe una curva suave de diseño, no ondas alternadas).
    - Todo se normaliza por el ANCHO de la hoja, para comparar hojas de distinto tamaño."""
    cols = np.nonzero(m.any(0))[0]; x0, x1 = cols.min(), cols.max(); L = x1 - x0
    a, b = x0 + int(0.12 * L), x1 - int((0.05 + recorte_der) * L)       # sin punta ni espiga
    xs = np.arange(a, b)
    top = np.array([np.argmax(m[:, x] > 0) for x in xs], float)
    bot = np.array([m.shape[0] - 1 - np.argmax(m[::-1, x] > 0) for x in xs], float)
    w = float(np.median(bot - top))
    top = gaussian_filter1d(top, 0.015 * L)
    base = np.polyval(np.polyfit(xs, top, 2), xs)
    dev = top - base
    pk, _ = find_peaks(dev, prominence=0.06 * w); vl, _ = find_peaks(-dev, prominence=0.06 * w)
    amp = float((dev.max() - dev.min()) / w); ext = int(len(pk) + len(vl))
    return {"largo_px": int(L), "ancho_px": int(w), "amplitud_rel": round(amp, 3), "crestas": int(len(pk)),
            "valles": int(len(vl)), "detectada": bool(amp >= UMBRAL_AMP and ext >= UMBRAL_EXTREMOS)}, (xs, top, base, pk, vl)


def variar(img, m, rng, fondo):
    H, W = m.shape; pad = 40
    img = cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(fondo,) * 3)
    m = cv2.copyMakeBorder(m, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0); H, W = m.shape
    ang = rng.uniform(-6, 6); esc = rng.uniform(0.85, 1.05)
    A = np.vstack([cv2.getRotationMatrix2D((W / 2, H / 2), ang, esc), [0, 0, 1]])
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]]); j = rng.uniform(-0.02, 0.02, (4, 2)) * [W, H]
    T = cv2.getPerspectiveTransform(src, (src + j).astype(np.float32)) @ A
    im2 = cv2.warpPerspective(img, T, (W, H), borderValue=(fondo,) * 3)
    m2 = cv2.warpPerspective(m, T, (W, H), flags=cv2.INTER_NEAREST)
    f = im2.astype(np.float32)
    b = rng.uniform(0.85, 1.12); c = rng.uniform(0.85, 1.15); g = rng.uniform(0.85, 1.2)
    f = ((f - 128) * c + 128) * b; f = 255 * np.clip(f / 255, 0, 1) ** g
    f += rng.normal(0, rng.uniform(0, 5), f.shape); f = np.clip(f, 0, 255).astype(np.uint8)
    s = rng.uniform(0, 1.2)
    if s > 0.3: f = cv2.GaussianBlur(f, (0, 0), s)
    p = {"rot_grados": round(ang, 2), "escala": round(esc, 3), "brillo": round(b, 2),
         "contraste": round(c, 2), "gamma": round(g, 2), "desenfoque": round(s, 2)}
    return f, m2, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gemini", required=True); ap.add_argument("--control", required=True)
    ap.add_argument("--salida", required=True); ap.add_argument("--n_gemini", type=int, default=20)
    ap.add_argument("--n_control", type=int, default=6); ap.add_argument("--semilla", type=int, default=2026)
    a = ap.parse_args(); rng = np.random.default_rng(a.semilla)
    if os.path.exists(a.salida): shutil.rmtree(a.salida)
    for d in ["ondulacion_sintetica_gemini", "control_recto_imacasa", "bases"]:
        os.makedirs(os.path.join(a.salida, d), exist_ok=True)
    bases = []
    for i, f in enumerate(sorted(glob.glob(os.path.join(a.gemini, "*.png")))):
        img = cv2.imread(f); m = mascara_gemini(img); img, m = alinear(img, m, 160)
        nombre = f"gemini_ondulacion_{i + 1:02d}"
        bases.append(("ondulacion_sintetica_gemini", "ondulacion", "sintetica_gemini", nombre, img, m, 0.25, 160, a.n_gemini))
    for f in sorted(glob.glob(os.path.join(a.control, "imacasa_*_mask.png"))):
        nb = os.path.basename(f)[:-9]
        img = cv2.imread(os.path.join(a.control, nb + ".png")); m = (cv2.imread(f, 0) > 127).astype(np.uint8)
        bases.append(("control_recto_imacasa", "recto", "real", nb, img, m, 0.0, 128, a.n_control))
    filas = []
    for carpeta, clase, origen, nb, img, m, rd, fondo, n in bases:
        cv2.imwrite(os.path.join(a.salida, "bases", nb + ".png"), img)
        med, _ = medir_lomo(m, rd)
        filas.append({"archivo": f"bases/{nb}.png", "clase": clase, "origen": origen, "foto_base": nb, "tipo": "base", **med, "parametros": "{}"})
        for k in range(1, n + 1):
            im2, m2, p = variar(img, m, rng, fondo)
            ar = f"{carpeta}/{nb}_var{k:02d}.jpg"
            cv2.imwrite(os.path.join(a.salida, ar), im2, [cv2.IMWRITE_JPEG_QUALITY, 92])
            med, _ = medir_lomo(m2, rd)
            filas.append({"archivo": ar, "clase": clase, "origen": origen, "foto_base": nb, "tipo": "variacion", **med, "parametros": json.dumps(p)})
    with open(os.path.join(a.salida, "etiquetas.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys())); w.writeheader(); w.writerows(filas)
    for clase in ("ondulacion", "recto"):
        r = [x for x in filas if x["clase"] == clase]
        amp = np.array([x["amplitud_rel"] for x in r]); det = sum(x["detectada"] for x in r)
        print(f"{clase}: n={len(r)} detectadas={det} | amplitud_rel mediana={np.median(amp):.3f} min={amp.min():.3f} max={amp.max():.3f}")


if __name__ == "__main__":
    main()
