"""Valida respuesta de infraestructura modo b, sin evaluar precisión."""
import json
import sys


def validate(b):
    assert b['verdict'] in {'OK', 'DEFECTO'}
    assert b['mode'] == 'b'
    assert isinstance(b['confidence'], (int, float)) and 0 <= b['confidence'] <= 1
    assert isinstance(b['inference_ms'], (int, float)) and b['inference_ms'] >= 0
    assert len(b['image_size']) == 2
    w, h = b['image_size']
    assert all(isinstance(v, int) and v > 0 for v in (w, h))
    assert isinstance(b['detections'], list)
    for d in b['detections']:
        assert 'label' not in d and 0 <= d['score'] <= 1
        assert len(d['bbox']) == 4 and all(isinstance(v, int) for v in d['bbox'])
        x, y, bw, bh = d['bbox']
        assert 0 <= x < w and 0 <= y < h and bw > 0 and bh > 0
        assert x + bw <= w and y + bh <= h


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8') as source:
        validate(json.load(source))
