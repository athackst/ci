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

- Put your label rules in `.github/ci-config.yml`.
- Skip fork pull requests in `pull_request` callers because the default token
  for those runs has read-only permissions.
