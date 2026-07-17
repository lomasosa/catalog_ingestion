"""Deterministic run identity and lifecycle context."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from catalog_ingestion import PIPELINE_CONTRACT_VERSION
from catalog_ingestion.contracts.validation import ContractViolation, require_safe_id, require_sha256


def _run_id(input_digest: str) -> str:
    material = f"{PIPELINE_CONTRACT_VERSION}:{input_digest}".encode("utf-8")
    return f"run-{sha256(material).hexdigest()[:20]}"


@dataclass(frozen=True, slots=True)
class RunContext:
    run_id: str
    fixture_set_id: str
    input_digest: str
    output_root: Path
    pipeline_contract_version: str = PIPELINE_CONTRACT_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "run_id", require_safe_id(self.run_id, "run_id"))
        object.__setattr__(self, "fixture_set_id", require_safe_id(self.fixture_set_id, "fixture_set_id"))
        object.__setattr__(self, "input_digest", require_sha256(self.input_digest, "input_digest"))
        if self.pipeline_contract_version != PIPELINE_CONTRACT_VERSION:
            raise ContractViolation(
                "pipeline_contract_version",
                "does not match the installed pipeline contract",
            )
        output_root = Path(self.output_root)
        if "://" in str(output_root):
            raise ContractViolation("output_root", "must be a local filesystem path")
        object.__setattr__(self, "output_root", output_root.resolve())

    @property
    def run_directory(self) -> Path:
        return self.output_root / "runs" / self.run_id


def create_run_context(*, fixture_set_id: str, input_digest: str, output_root: Path | str) -> RunContext:
    return RunContext(
        run_id=_run_id(input_digest),
        fixture_set_id=fixture_set_id,
        input_digest=input_digest,
        output_root=Path(output_root),
    )
