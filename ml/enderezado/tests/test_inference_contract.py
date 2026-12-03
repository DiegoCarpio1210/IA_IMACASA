from __future__ import annotations

import json

import numpy as np
from PIL import Image

from enderezado_ml.backbones import DeterministicPatchBackbone
from enderezado_ml.config import PatchCoreConfig, PreprocessConfig
from enderezado_ml.infer import infer
from enderezado_ml.patchcore import NormalImage
from enderezado_ml.train import train_patchcore


def test_inference_contract_returns_score_and_map():
    backbone = DeterministicPatchBackbone(patch_size=8)
    config = PatchCoreConfig(
        preprocess=PreprocessConfig(image_size=(32, 32), resample="nearest"),
        coreset_ratio=1.0,
    )
    image = Image.new("RGB", (32, 32), (90, 90, 90))
    model = train_patchcore([NormalImage("normal-1", image)], backbone, config)

    result = infer(model, image, image_id="synthetic-1")
    payload = result.to_dict()

    assert isinstance(result.anomaly_score, float)
    assert result.anomaly_map.shape == (4, 4)
    assert result.anomaly_map.dtype == np.float32
    assert result.grid_size == (4, 4)
    assert result.image_size == (32, 32)
    assert result.image_id == "synthetic-1"
    assert payload["anomaly_score"] == result.anomaly_score
    assert payload["anomaly_map"] == result.anomaly_map.tolist()
    assert json.loads(json.dumps(payload)) == payload
    assert "threshold" not in payload
    assert "precision" not in payload
    assert "recall" not in payload
    assert "f1" not in payload
