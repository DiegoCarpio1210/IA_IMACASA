import sqlite3
from app import store
from app import api


def test_additive_migration_preserves_legacy(tmp_path, monkeypatch):
    db = tmp_path / "history.sqlite3"
    monkeypatch.setattr(store, "DB", db)
    store.migrate()
    with sqlite3.connect(db) as c:
        c.execute("INSERT INTO events(station,defect,verdict,confidence,stamp) VALUES('PC08','Golpes','Defecto',70,'2026-12-03')")
        before = c.execute('SELECT id,station,defect,verdict,confidence,stamp FROM events').fetchall()
    store.migrate()
    store.migrate()
    with sqlite3.connect(db) as c:
        assert c.execute('SELECT id,station,defect,verdict,confidence,stamp FROM events').fetchall() == before
        assert c.execute('SELECT model_version,dataset_manifest_sha256,inference_ms FROM events').fetchone() == (None, None, None)


def test_trace_uses_loaded_metadata(monkeypatch):
    class Model:
        metadata = {"dataset": {"manifest_sha256": "actual-test-manifest"}}
    class Engine:
        nombre = "actual-test-artifact"
        _modelo = Model()
    monkeypatch.setitem(api.ESTADO, "motor", Engine())
    assert api.trazabilidad() == {"model_version": "actual-test-artifact", "dataset_manifest_sha256": "actual-test-manifest"}

