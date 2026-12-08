"""Quarantine the 9router DATA_DIR sqlite mount as a temporary bridge."""

from __future__ import annotations

from pathlib import Path

import pytest

from services.ninerouter.metadata import NineRouterMetadataClient, NineRouterMetadataError


ROOT = Path(__file__).resolve().parents[3]
OVERLAY = ROOT / "docker-compose.openhands.yml"
EVIDENCE = ROOT / "docs/architecture/evidence/9router-datadir-bridge.md"
BOOTSTRAP = ROOT / "deploy/openhands/bootstrap_native_llm.py"
WORKER = ROOT / "services/agents/model_job_worker.py"
BRIDGE_MARK = "TEMPORARY BRIDGE"
DELETION_MARK = "Deletion condition"
PREFERRED = "Agent Server → supported 9router control/API"
OFFICIAL_KEY_API = "POST /api/keys"


def _service_block(compose: str, name: str) -> str:
    header = f"  {name}:"
    lines = compose.splitlines()
    start = next((index for index, line in enumerate(lines) if line == header), None)
    if start is None:
        return ""
    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if line.startswith("  ") and not line.startswith("    ") and line.endswith(":"):
            end = index
            break
        if line and not line.startswith(" ") and not line.startswith("#"):
            end = index
            break
    return "\n".join(lines[start:end])


def test_datadir_bridge_is_documented_temporary_with_deletion_condition():
    evidence = EVIDENCE.read_text(encoding="utf-8")
    assert BRIDGE_MARK in evidence
    assert DELETION_MARK in evidence
    assert PREFERRED in evidence
    assert OFFICIAL_KEY_API in evidence
    assert "provisional" in evidence.lower()
    assert "not settled" in evidence.lower()


def test_overlay_datadir_mounts_are_quarantined_not_owned_by_odysseus():
    compose = OVERLAY.read_text(encoding="utf-8")
    odysseus = _service_block(compose, "odysseus")
    agent = _service_block(compose, "openhands-agent-server")
    worker = _service_block(compose, "odysseus-model-jobs")
    router = _service_block(compose, "9router")
    assert odysseus, "overlay must keep odysseus service"
    assert agent, "overlay must keep Agent Server"
    assert worker, "overlay must keep model-job worker"
    assert router == "", "bundled 9router service is removed"
    assert "9router:/opt/odysseus/9router-data" not in agent
    assert "9router:/opt/odysseus/9router-data" not in worker
    assert "host.docker.internal:20128" in agent
    assert "MODEL_GATEWAY_URL" in worker
    assert "NINE_ROUTER_SQLITE" not in odysseus
    assert "9router:/opt/odysseus/9router-data" not in odysseus
    assert "db/data.sqlite" not in odysseus
    assert "NINE_ROUTER_DATA_DIR" not in odysseus
    assert "9router/machine-id" not in odysseus
    assert "9router/auth:" not in odysseus
    assert "native-llm-api-key" in odysseus
    assert "OPENHANDS_NATIVE_LLM_API_KEY_FILE" in odysseus
    assert BRIDGE_MARK not in odysseus
    for block in (agent, worker):
        assert "9router:/app/data" not in block
        assert BRIDGE_MARK not in block


def test_sqlite_minters_use_host_gateway_key():
    bootstrap = BOOTSTRAP.read_text(encoding="utf-8")
    worker = WORKER.read_text(encoding="utf-8")
    assert "MODEL_GATEWAY_API_KEY" in bootstrap
    assert "MODEL_GATEWAY_API_KEY" in worker
    assert "gateway_api_key()" in bootstrap
    assert "_mint_virtual_key()" not in bootstrap


def test_odysseus_metadata_client_cannot_mint_9router_keys():
    seen: list[str] = []

    def fetch(path: str, headers: dict[str, str]) -> dict[str, object]:
        seen.append(path)
        return {"ok": True}

    client = NineRouterMetadataClient(base_url="http://9router:20128", fetch=fetch)
    with pytest.raises(NineRouterMetadataError, match="allowlist"):
        client.get("/api/keys")
    assert not hasattr(client, "post")
    assert not hasattr(client, "request")
    assert seen == []
