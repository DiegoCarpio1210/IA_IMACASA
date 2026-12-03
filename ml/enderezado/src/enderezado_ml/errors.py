"""Errores públicos del módulo ENDEREZADO."""

from __future__ import annotations


class EnderezadoMLError(Exception):
    """Error base del módulo."""


class ImageValidationError(EnderezadoMLError):
    """La imagen no cumple las reglas de validación."""


class PatchCoreError(EnderezadoMLError):
    """El modelo PatchCore no puede construirse, entrenarse o inferir."""


class ArtifactError(PatchCoreError):
    """El artefacto guardado no existe, está incompleto o es inconsistente."""


class ManifestError(EnderezadoMLError):
    """El layout o el manifiesto derivado no es seguro para usar."""

    def __init__(self, errors: list[str] | tuple[str, ...]):
        self.errors = tuple(errors)
        message = "; ".join(self.errors) if self.errors else "manifiesto inválido"
        super().__init__(message)


class DatasetError(EnderezadoMLError):
    """El dataset no cumple el contrato de entrenamiento o es insuficiente."""


class MetricsError(EnderezadoMLError):
    """Las métricas no pueden calcularse con la evidencia disponible."""


class CalibrationError(EnderezadoMLError):
    """No existe evidencia humana suficiente para proponer un umbral."""


class RegistryError(EnderezadoMLError):
    """El registro de modelos o decisiones no es consistente."""


class MonitoringError(EnderezadoMLError):
    """El registro de inferencias o el monitoreo no puede completarse."""


class SufficiencyError(EnderezadoMLError):
    """No puede estimarse la suficiencia de evidencia."""
