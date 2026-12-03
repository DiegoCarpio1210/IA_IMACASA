"""Autenticación: HTTP Basic (la que usa el docente con `curl -u usuario:clave`).
También acepta el Bearer del Checkpoint 1 para no romper la UI. Comparación en tiempo constante."""
import base64
import binascii
import secrets

from fastapi import HTTPException, Request

from .config import Config


def _iguales(a: str, b: str) -> bool:
    return bool(b) and secrets.compare_digest(a.encode(), b.encode())


def verificar(request: Request, cfg: Config) -> str:
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    scheme = scheme.lower()
    if scheme == "basic" and cfg.api_user:
        try:
            usuario, _, clave = base64.b64decode(value, validate=True).decode().partition(":")
        except (binascii.Error, UnicodeDecodeError):
            usuario, clave = "", ""
        # evaluar ambas comparaciones siempre (sin cortocircuito) para no filtrar cuál falló
        ok_u, ok_c = _iguales(usuario, cfg.api_user), _iguales(clave, cfg.api_password)
        if ok_u and ok_c:
            return usuario
    elif scheme == "bearer" and _iguales(value, cfg.api_token):
        return "token"
    raise HTTPException(401, "Credenciales ausentes o incorrectas",
                        headers={"WWW-Authenticate": 'Basic realm="pc08", charset="UTF-8"'})
