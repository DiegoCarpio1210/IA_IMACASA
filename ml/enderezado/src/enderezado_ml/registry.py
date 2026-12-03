"""Registro append-only de artefactos, aprobaciones humanas y rollback."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping

from .errors import RegistryError
from .reporting import (
    EVIDENCE_REAL,
    canonical_sha256,
    envelope,
    file_sha256,
    markdown_table,
    read_json,
    utc_now,
    write_json,
    write_text,
)

REGISTRY_SCHEMA = "enderezado-registry-v1"
GENESIS_HASH = "0" * 64
REGISTER_EVENT = "REGISTER_MODEL"
APPROVE_EVENT = "APPROVE_MODEL"
REJECT_EVENT = "REJECT_MODEL"
ROLLBACK_EVENT = "ROLLBACK"
ALLOWED_EVENTS = frozenset(
    {REGISTER_EVENT, APPROVE_EVENT, REJECT_EVENT, ROLLBACK_EVENT}
)


class _ChainError(RegistryError):
    pass


def _canonical_event(event: Mapping[str, Any]) -> str:
    return canonical_sha256(
        {
            "event": event["event"],
            "payload_sha256": event["payload_sha256"],
            "previous_hash": event["previous_hash"],
            "schema_version": event["schema_version"],
            "seq": event["seq"],
        }
    )


def append_event(
    path: Path,
    event: str,
    payload: Mapping[str, Any],
    *,
    evidence: str = EVIDENCE_REAL,
    source: str | None = None,
) -> dict[str, Any]:
    if event not in ALLOWED_EVENTS:
        raise RegistryError(f"evento no permitido: {event}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = read_events(path) if path.exists() else []
    previous_hash = existing[-1]["event_sha256"] if existing else GENESIS_HASH
    wrapped = envelope(
        "registry_event",
        dict(payload),
        evidence=evidence,
        source=source,
    )
    payload_hash = canonical_sha256(wrapped)
    record: dict[str, Any] = {
        "schema_version": REGISTRY_SCHEMA,
        "seq": len(existing) + 1,
        "previous_hash": previous_hash,
        "event": event,
        "payload_sha256": payload_hash,
    }
    record["event_sha256"] = _canonical_event(record)
    record["payload"] = wrapped
    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            canonical_sha256(record).join(["", ""]) if False else ""
        )
        handle.write(_json_line(record))
    return record


def _json_line(record: Mapping[str, Any]) -> str:
    import json

    return json.dumps(
        record,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ) + "\n"


def read_events(path: Path) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists():
        return []
    events: list[dict[str, Any]] = []
    previous_hash = GENESIS_HASH
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            import json

            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise _ChainError(f"registro corrupto en línea {index}: {exc}") from exc
        if not isinstance(event, dict):
            raise _ChainError(f"registro inválido en línea {index}")
        if event.get("schema_version") != REGISTRY_SCHEMA:
            raise _ChainError(f"schema inválido en línea {index}")
        if event.get("seq") != index:
            raise _ChainError(f"secuencia rota en línea {index}")
        if event.get("previous_hash") != previous_hash:
            raise _ChainError(f"cadena rota en línea {index}")
        if event.get("event") not in ALLOWED_EVENTS:
            raise _ChainError(f"evento desconocido en línea {index}")
        if event.get("payload_sha256") != canonical_sha256(event.get("payload", {})):
            raise _ChainError(f"payload modificado en línea {index}")
        if event.get("event_sha256") != _canonical_event(event):
            raise _ChainError(f"hash de evento inválido en línea {index}")
        events.append(event)
        previous_hash = str(event["event_sha256"])
    return events


def _file_hashes(paths: Mapping[str, Path]) -> dict[str, str]:
    result: dict[str, str] = {}
    for label, path in sorted(paths.items()):
        resolved = Path(path).resolve()
        if not resolved.is_file():
            raise RegistryError(f"falta archivo de evidencia: {resolved}")
        result[label] = file_sha256(resolved)
    return result


def register_model(
    path: Path,
    *,
    artifact_dir: Path,
    dataset_root: Path | None = None,
    split_manifest: Path | None = None,
    review_decisions: Path | None = None,
    metrics: Path | None = None,
    threshold_proposal: Path | None = None,
    note: str | None = None,
    evidence: str = EVIDENCE_REAL,
) -> dict[str, Any]:
    artifact = Path(artifact_dir).resolve()
    required = artifact / "metadata.json"
    bank = artifact / "memory_bank.npy"
    if not required.is_file() or not bank.is_file():
        raise RegistryError(
            f"artefacto incompleto en {artifact}: requiere metadata.json y memory_bank.npy"
        )
    optional: dict[str, Path] = {}
    if dataset_root is not None:
        optional["dataset_root"] = Path(dataset_root).resolve()
    if split_manifest is not None:
        optional["split_manifest"] = Path(split_manifest)
    if review_decisions is not None:
        optional["review_decisions"] = Path(review_decisions)
    if metrics is not None:
        optional["metrics"] = Path(metrics)
    if threshold_proposal is not None:
        optional["threshold_proposal"] = Path(threshold_proposal)

    metadata = read_json(required)
    if not isinstance(metadata, dict):
        raise RegistryError("metadata.json debe contener un objeto")
    hashes = _file_hashes({"metadata": required, "memory_bank": bank, **optional})
    model_id = canonical_sha256(
        {
            "artifact": str(artifact),
            "metadata_sha256": hashes["metadata"],
            "memory_bank_sha256": hashes["memory_bank"],
        }
    )
    payload = {
        "model_id": model_id,
        "artifact": str(artifact),
        "registered_at_utc": utc_now(),
        "status": "candidate",
        "module_version": metadata.get("module_version"),
        "model_version": metadata.get("model_version"),
        "dataset_manifest_sha256": (metadata.get("dataset") or {}).get(
            "manifest_sha256"
        ),
        "hashes": hashes,
        "human_review_status": "pending",
        "production_ready": False,
        "note": note,
    }
    return append_event(path, REGISTER_EVENT, payload, evidence=evidence)


def change_model_status(
    path: Path,
    *,
    model_id: str,
    event: str,
    actor: str,
    reason: str,
    evidence_files: Mapping[str, Path] | None = None,
) -> dict[str, Any]:
    if event not in {APPROVE_EVENT, REJECT_EVENT, ROLLBACK_EVENT}:
        raise RegistryError(f"evento de estado no permitido: {event}")
    if not actor.strip():
        raise RegistryError("se requiere actor humano")
    if not reason.strip():
        raise RegistryError("se requiere motivo")
    events = read_events(path)
    registrations = [
        item
        for item in events
        if item["event"] == REGISTER_EVENT
        and item["payload"]["data"].get("model_id") == model_id
    ]
    if not registrations:
        raise RegistryError(f"model_id no registrado: {model_id}")
    hashes = _file_hashes(dict(evidence_files or {}))
    payload = {
        "model_id": model_id,
        "changed_at_utc": utc_now(),
        "actor": actor.strip(),
        "reason": reason.strip(),
        "status": {
            APPROVE_EVENT: "approved_for_trial",
            REJECT_EVENT: "rejected",
            ROLLBACK_EVENT: "rolled_back",
        }[event],
        "production_ready": False,
        "evidence_hashes": hashes,
        "note": (
            "La aprobación humana registra una decisión; no publica el modelo "
            "a producción ni crea un umbral industrial."
        ),
    }
    return append_event(path, event, payload)


def summarize_registry(path: Path) -> dict[str, Any]:
    events = read_events(path)
    counts = Counter(str(item["event"]) for item in events)
    current: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"status": "unknown", "seq": 0, "updated_at_utc": None}
    )
    for event in events:
        payload = event["payload"]["data"]
        model_id = str(payload.get("model_id", ""))
        if not model_id:
            continue
        current[model_id] = {
            "status": payload.get("status", "unknown"),
            "seq": event["seq"],
            "updated_at_utc": payload.get(
                "changed_at_utc", payload.get("registered_at_utc")
            ),
            "artifact": payload.get("artifact"),
            "production_ready": bool(payload.get("production_ready", False)),
        }
    return {
        "events": len(events),
        "by_event": dict(sorted(counts.items())),
        "models": dict(sorted(current.items())),
        "chain_valid": True,
    }


def write_registry_report(
    path: Path,
    output_dir: Path,
    *,
    source: str | None = None,
) -> dict[str, str]:
    summary = summarize_registry(path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(
        output_dir / "registry_summary.json",
        envelope("registry_summary", summary, evidence=EVIDENCE_REAL, source=source),
    )
    rows = []
    for model_id, model in summary["models"].items():
        rows.append(
            {
                "model_id": model_id,
                "status": model["status"],
                "artifact": model.get("artifact"),
                "produccion": model.get("production_ready"),
            }
        )
    write_text(
        output_dir / "registry_summary.md",
        "# Registro de modelos\n\n"
        + markdown_table(("model_id", "status", "artifact", "produccion"), rows)
        + "\n",
    )
    return {
        "summary": str(output_dir / "registry_summary.json"),
        "markdown": str(output_dir / "registry_summary.md"),
    }
