"""Backbone preentrenado para PatchCore (propuesta para ml/enderezado/src/enderezado_ml/).

Cumple el mismo contrato que DeterministicPatchBackbone: `name`, `feature_dim`, `extract(image) -> FeatureMap`.
Implementa la extracción del paper de PatchCore:
  - ResNet preentrenada en ImageNet, capas intermedias layer2 + layer3 (ni muy básicas ni muy de clase).
  - Agregación local 3x3 (cada parche "ve" a sus vecinos).
  - layer3 se reescala al tamaño de layer2 y se concatenan.
  - Proyección aleatoria FIJA (semilla) a `proj_dim` dimensiones: el coreset voraz pasa de horas a minutos
    y el banco ocupa mucho menos. La matriz se regenera igual con la semilla, no hay que guardarla.

Requiere: torch y torchvision.
Probar primero con:  python -m enderezado_ml train ... --max-images 20

NOTA: escrito sin poder descargar los pesos en el entorno donde se preparó. Revisar con una corrida corta.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from .backbones import FeatureMap

_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_STD = np.array([0.229, 0.224, 0.225], np.float32)


class TorchvisionBackbone:
    def __init__(self, arch: str = "resnet18", proj_dim: int = 128, seed: int = 0, device: str | None = None):
        import torch
        import torchvision

        if arch not in {"resnet18", "wide_resnet50_2"}:
            raise ValueError("arch debe ser resnet18 o wide_resnet50_2")
        pesos = {"resnet18": torchvision.models.ResNet18_Weights.IMAGENET1K_V1,
                 "wide_resnet50_2": torchvision.models.Wide_ResNet50_2_Weights.IMAGENET1K_V1}[arch]
        self._torch = torch
        self._arch, self._proj_dim, self._seed = arch, int(proj_dim), int(seed)
        self._device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        red = getattr(torchvision.models, arch)(weights=pesos).eval().to(self._device)
        self._red = red
        raw_dim = {"resnet18": 128 + 256, "wide_resnet50_2": 512 + 1024}[arch]
        rng = np.random.default_rng(self._seed)
        # Proyección gaussiana fija (Johnson-Lindenstrauss): conserva distancias aproximadas
        self._proj = torch.from_numpy(
            (rng.standard_normal((raw_dim, self._proj_dim)) / np.sqrt(self._proj_dim)).astype(np.float32)
        ).to(self._device)

    @property
    def name(self) -> str:
        return f"torchvision-{self._arch}-l2l3-proj{self._proj_dim}-s{self._seed}"

    @property
    def feature_dim(self) -> int:
        return self._proj_dim

    def extract(self, image: Image.Image) -> FeatureMap:
        torch = self._torch
        rgb = np.asarray(image.convert("RGB"), np.float32) / 255.0
        x = torch.from_numpy(((rgb - _MEAN) / _STD).transpose(2, 0, 1))[None].to(self._device)
        r = self._red
        with torch.no_grad():
            x = r.maxpool(r.relu(r.bn1(r.conv1(x))))
            l2 = r.layer2(r.layer1(x))
            l3 = r.layer3(l2)
            agg = torch.nn.functional.avg_pool2d
            l2 = agg(l2, 3, 1, 1)
            l3 = agg(l3, 3, 1, 1)
            l3 = torch.nn.functional.interpolate(l3, size=l2.shape[-2:], mode="bilinear", align_corners=False)
            f = torch.cat([l2, l3], 1)[0].permute(1, 2, 0)          # (alto, ancho, dim) con stride 8
            f = f @ self._proj
        return FeatureMap(f.cpu().numpy())

    def describe(self) -> dict:
        """Para metadata.json: con esto build_backbone_from_metadata puede reconstruirlo."""
        return {"type": "torchvision", "name": self.name, "arch": self._arch,
                "proj_dim": self._proj_dim, "seed": self._seed, "feature_dim": self._proj_dim}
