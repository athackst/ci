# Automerge Sweep

Retry open, non-draft pull requests from the same repository with the `automerge` label.

## Usage

```yaml
on:
  schedule:
    - cron: '17 * * * *'
  workflow_dispatch:

jobs:
  sweep:
    if: ${{ github.event_name == 'schedule' || github.event_name == 'workflow_dispatch' }}
    concurrency:
      group: automerge-sweep
      cancel-in-progress: false
    permissions:
      contents: write
      pull-requests: write
      checks: read
    uses: athackst/ci/.github/workflows/automerge_sweep.yml@main
    with:
      automerge-mode: native
    secrets:
      token: ${{ github.token }}
```

## Inputs

| Name | Description | Default |
| --- | --- | --- |
| `automerge-mode` | (optional) Merge strategy for labeled PRs: `poll`, `native`, or `disabled`. | `poll` |

## Secrets

| Name | Description |
| --- | --- |
| `token` | Required token for PR discovery and worker operations. Callers can pass `${{ github.token }}`. |

## Permissions

- Requires `pull-requests: read` for discovery.
- The shared worker requires `contents: write`, `pull-requests: write`, and `checks: read`.

## Advanced

- The sweep picks up labels applied with `github.token`, including Dependabot
  labels. You can run it manually to process those labels before the next schedule.
- The sweep only attempts merges. If the label removal event is missed, cancel
  any existing native auto-merge directly in GitHub.
- In `disabled` mode, the sweep skips all work.
