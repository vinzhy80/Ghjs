import unittest
from pathlib import Path


class EngineWorkflowScopeTests(unittest.TestCase):
    def test_feature_branches_use_pull_request_checks_without_duplicate_push_runs(self):
        workflow = Path(".github/workflows/engine-tests.yml").read_text(encoding="utf-8")
        self.assertIn("push:\n    # PR branches are validated by pull_request; avoid running the same suite twice.\n    branches:\n      - main\n    paths:", workflow)
        self.assertIn("pull_request:\n    paths:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("branches:\n      - main\n  pull_request:", workflow)


if __name__ == "__main__":
    unittest.main()
