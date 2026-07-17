from __future__ import annotations

from pathlib import Path
import unittest

from catalog_ingestion.observability import EventRecorder, redact_mapping


class ObservabilityTests(unittest.TestCase):
    def test_redaction_removes_payload_and_absolute_path_values(self):
        redacted = redact_mapping(
            {
                "payload_body": "sensitive",
                "working_directory": Path("/private/example"),
                "safe_ref": "captures/example.json#items/0",
            }
        )
        self.assertEqual(redacted["payload_body"], "[redacted]")
        self.assertEqual(redacted["working_directory"], "[redacted-path]")
        self.assertEqual(redacted["safe_ref"], "captures/example.json#items/0")

    def test_event_sequence_is_deterministic(self):
        recorder = EventRecorder("run-example")
        recorder.emit("run_started", count=1)
        recorder.emit("run_completed", count=2)
        self.assertEqual([event.sequence for event in recorder.records], [1, 2])


if __name__ == "__main__":
    unittest.main()
