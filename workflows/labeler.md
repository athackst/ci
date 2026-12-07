# Labeler

Apply pull request labels from the shared CI config.

## Usage

```yaml
jobs:
  pr-labels:
    permissions:
      contents: read
      pull-requests: write
    uses: athackst/ci/.github/workflows/labeler.yml@main
    secrets:
      token: ${{ secrets.CI_BOT_TOKEN }}
```

## Secrets

| Name | Description |
| --- | --- |
| `token` | (optional) Token used to apply PR labels. Falls back to `${{ github.token }}`. |

## Permissions

- Requires `pull-requests: write` to add labels.
- Uses `contents: read` to check out the repository configuration.

## Advanced

- The `github.token` fallback can label Dependabot PRs with the caller's explicit
  `pull-requests: write` permission.
- Skip fork PRs in `pull_request` callers because they have a read-only token
  and cannot access repository secrets.
- Always reads `.github/ci-config.yml` from the checked-out repository.
- Delegates the actual labeling logic to the `pr-labeler` composite action.
- Adds a workflow summary only when labels were actually added.
