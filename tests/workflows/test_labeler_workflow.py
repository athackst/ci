from pathlib import Path
import unittest

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]


class LabelerWorkflowTests(unittest.TestCase):
    def test_missing_dependabot_secret_falls_back_to_github_token(self):
        workflow = yaml.safe_load(
            (REPO_ROOT / ".github/workflows/labeler.yml").read_text(encoding="utf-8")
        )
        labeler = next(
            step for step in workflow["jobs"]["pr-labeler"]["steps"]
            if step.get("id") == "labeler"
        )
        self.assertEqual(labeler["with"]["token"], "${{ secrets.token || github.token }}")

    def test_callers_use_default_pull_request_activity_types(self):
        paths = (
            REPO_ROOT / ".github/workflows/pr_labeler.yml",
            REPO_ROOT / "copier/template/.github/workflows/pr_labeler.yml.jinja",
        )
        for path in paths:
            with self.subTest(path=path):
                caller = yaml.safe_load(path.read_text(encoding="utf-8"))
                self.assertEqual(caller[True], {"pull_request": None})

    def test_callers_allow_same_repo_dependabot_and_skip_forks(self):
        paths = (
            REPO_ROOT / ".github/workflows/pr_labeler.yml",
            REPO_ROOT / "copier/template/.github/workflows/pr_labeler.yml.jinja",
        )
        for path in paths:
            with self.subTest(path=path):
                caller = yaml.safe_load(path.read_text(encoding="utf-8"))
                job = caller["jobs"]["pr-label"]
                self.assertEqual(
                    job["if"],
                    "${{ github.event.pull_request.head.repo.full_name == github.repository }}",
                )
                self.assertEqual(job["secrets"]["token"], "${{ secrets.CI_BOT_TOKEN }}")


if __name__ == "__main__":
    unittest.main()
