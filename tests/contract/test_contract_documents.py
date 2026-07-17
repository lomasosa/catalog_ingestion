from __future__ import annotations

import json
from pathlib import Path
import unittest

from tests.support import PROJECT_ROOT


class ContractDocumentTests(unittest.TestCase):
    def test_contract_documents_are_strict_and_versioned(self):
        paths = sorted((PROJECT_ROOT / "config" / "contracts").glob("*.json"))
        self.assertEqual(len(paths), 9)
        for path in paths:
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(document["type"], "object", path.name)
            self.assertFalse(document["additionalProperties"], path.name)
            self.assertTrue(str(document["contract_version"]).endswith(".v1"), path.name)
            self.assertEqual(set(document["required"]), set(document["properties"]), path.name)

    def test_dataset_registry_paths_exist_in_golden_output(self):
        registry = json.loads(
            (PROJECT_ROOT / "config" / "control_plane" / "dataset_registry.json").read_text(encoding="utf-8")
        )
        expected = PROJECT_ROOT / "examples" / "synthetic_catalog" / "expected"
        for dataset in registry["datasets"]:
            self.assertTrue((expected / dataset["artifact"]).is_file(), dataset["name"])

    def test_quality_policy_documents_simple_resolution(self):
        policy = json.loads(
            (PROJECT_ROOT / "config" / "control_plane" / "quality_policy.json").read_text(encoding="utf-8")
        )
        self.assertEqual(policy["resolution_policy"]["method"], "normalized_exact_keys")
        self.assertFalse(policy["resolution_policy"]["probabilistic_scoring"])
        self.assertFalse(policy["resolution_policy"]["hidden_dictionaries"])


if __name__ == "__main__":
    unittest.main()
