"""Contrato de respuesta de /predict (Entrega 2). `detections` solo en modos b y c; `label` solo en c."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class Detection(BaseModel):
    bbox: List[int] = Field(..., min_length=4, max_length=4, description="[x, y, w, h] en px de la imagen enviada")
    score: float = Field(..., ge=0.0, le=1.0)
    label: Optional[str] = None


class Prediction(BaseModel):
    verdict: Literal["OK", "DEFECTO"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    mode: Literal["a", "b", "c"]
    detections: Optional[List[Detection]] = None
    image_size: List[int] = Field(..., min_length=2, max_length=2, description="[w, h]")
    inference_ms: float = Field(..., ge=0.0)

    def para_modo(self) -> dict:
        """Serializa respetando el contrato: sin `detections` en modo a y sin `label` fuera del modo c."""
        d = self.model_dump()
        if self.mode == "a":
            d.pop("detections", None)
        else:
            d["detections"] = [
                {k: v for k, v in det.items() if k != "label" or self.mode == "c"} for det in d["detections"] or []
            ]
        return d
