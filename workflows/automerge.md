# Automerge

Automatically merge PRs labeled `automerge` using poll, native, or disabled mode.

## Usage

```yaml
on:
  pull_request:
    types: [opened, reopened, labeled, unlabeled, ready_for_review, synchronize]

jobs:
  automerge:
    if: ${{ github.event.pull_request.state == 'open' && github.event.pull_request.head.repo.full_name == github.repository }}
    permissions:
      contents: write
      pull-requests: write
      checks: read
    uses: athackst/ci/.github/workflows/automerge.yml@main
    with:
      pr-number: ${{ github.event.pull_request.number }}
      head-sha: ${{ github.event.pull_request.head.sha }}
      automerge-mode: native
    secrets:
      token: ${{ github.token }}
```

## Inputs

| Name | Description | Default |
| --- | --- | --- |
| `pr-number` | Pull request to update. | Required |
| `head-sha` | Expected PR head commit. Merge operations skip if the head has changed. | Required |
| `automerge-mode` | (optional) Merge strategy for PRs labeled `automerge`. Use `poll`, `native`, or `disabled`. | `poll` |

## Secrets

| Name | Description |
| --- | --- |
| `token` | Required token used to inspect pull requests, enable auto-merge, and merge pull requests. Callers can pass `${{ github.token }}`. |

## Permissions

- Requires `contents: write` and `pull-requests: write` to merge PRs directly or enable auto-merge.
- Requires `checks: read` to poll required checks in `poll` mode.

## Advanced

- Only open, non-draft pull requests from the same repository with the
  `automerge` label qualify for merging.
- To use `native` mode, enable auto-merge in the repository settings. GitHub
  enforces the repository's merge requirements. Use `poll` mode to wait for
  checks before merging directly.
- Removing `automerge` cancels native auto-merge through the pull request event.
  Poll mode checks that the label is still present before merging.
- In `disabled` mode, the workflow skips all work. Cancel any existing native
  auto-merge directly in GitHub.
