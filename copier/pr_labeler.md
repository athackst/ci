# PR Labeler

`pr_labeler.yml` applies pull request labels from `.github/ci-config.yml`.

## Generated when

Always generated.

## Runs on

- `pull_request`

## Calls

```yaml
uses: athackst/ci/.github/workflows/labeler.yml@main
```

See [`labeler.yml`](../workflows/labeler.md) for the reusable workflow
contract.

## Dependencies

```mermaid
flowchart LR
    template["Template workflow<br/>pr_labeler.yml"] --> labeler["Reusable workflow<br/>labeler.yml"]
    labeler --> checkout["Action<br/>actions/checkout"]
    labeler --> wrapper["Composite action<br/>pr-labeler"]
    wrapper --> upstream["Action<br/>actions/labeler"]

    classDef template fill:#e0f2fe,stroke:#0284c7
    classDef workflow fill:#ede9fe,stroke:#7c3aed
    classDef action fill:#ecfccb,stroke:#65a30d
    class template template
    class labeler workflow
    class checkout,wrapper,upstream action
```

## Permissions

- `contents: read` to check out `.github/ci-config.yml`.
- `pull-requests: write` to apply PR labels.

## Behavior

- Applies labels from `.github/ci-config.yml` to pull requests from the same
  repository.
- For Dependabot runs, the labeler can use `github.token` without a Dependabot
  secret. The [automerge sweep](pr_automerge.md) picks up the resulting labels.
