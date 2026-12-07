# PR Labeler

Apply pull request labels using a centralized labeler configuration.

## Usage

```yaml
- name: Label pull request
  id: labeler
  uses: athackst/ci/actions/pr-labeler@main
  with:
    token: ${{ github.token }}
```

## Inputs

| Name | Description | Default |
| --- | --- | --- |
| `token` | (optional) GitHub token used to read pull requests and add labels. | `${{ github.token }}` |
| `configuration-path` | (optional) Path to the labeler configuration file. | Bundled `labeler.yml` |

## Outputs

| Name | Description |
| --- | --- |
| `new-labels` | Comma-separated labels added by the action. |

## Permissions

- Requires a token that can read the pull request and add labels to it.

## Advanced

If the file specified by `configuration-path` is missing, the action uses its
bundled configuration.

## Examples

Use a repository-specific labeler config:

```yaml
- name: Label pull request
  uses: athackst/ci/actions/pr-labeler@main
  with:
    token: ${{ secrets.CI_BOT_TOKEN }}
    configuration-path: .github/ci-config.yml
```
