# PR Automerge

`pr_automerge.yml` automatically merges PRs labeled `automerge`.

## Generated when

Always generated.

## Runs on

- `pull_request` when a PR opens, reopens, receives new commits, becomes ready
  for review, or has labels added or removed
- Hourly at minute 17 (`17 * * * *`)
- `workflow_dispatch` for an immediate repository sweep

## Calls

- PR events call [`automerge.yml`](../workflows/automerge.md) at
  `athackst/ci/.github/workflows/automerge.yml@main`.
- Scheduled and manual runs call [`automerge_sweep.yml`](../workflows/automerge_sweep.md)
  at `athackst/ci/.github/workflows/automerge_sweep.yml@main`.

## Dependencies

```mermaid
flowchart LR
    template["Template workflow<br/>pr_automerge.yml"] --> automerge["Reusable workflow<br/>automerge.yml"]
    template --> sweep["Reusable workflow<br/>automerge_sweep.yml"]
    sweep --> automerge
    automerge --> checks["Action<br/>wechuli/allcheckspassed"]

    classDef template fill:#e0f2fe,stroke:#0284c7
    classDef workflow fill:#ede9fe,stroke:#7c3aed
    classDef action fill:#ecfccb,stroke:#65a30d
    class template template
    class automerge,sweep workflow
    class checks action
```

## Permissions

- `contents: write`
- `pull-requests: write`
- `checks: read`

## Behavior

- Both jobs use the same `automerge_mode` Copier setting. In `native` mode,
  enable auto-merge in the repository settings.
- The sweep picks up labels applied with `github.token`, including Dependabot
  labels. Run the workflow manually to process them before the next schedule.
- Removing `automerge` cancels native auto-merge through the pull request event.
  If that event is missed, cancel native auto-merge directly in GitHub.
