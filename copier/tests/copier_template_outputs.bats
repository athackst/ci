#!/usr/bin/env bats

setup() {
  out_dir="$(mktemp -d)"
  manifest_path="${BATS_TEST_DIRNAME}/../../copier_update_paths.txt"
  [ -f "${manifest_path}" ]
}

teardown() {
  if [ -n "${out_dir:-}" ] && [ -d "${out_dir}" ]; then
    rm -rf "${out_dir}"
  fi
}

render_variant() {
  local variant="$1"
  local do_releases="${2:-true}"
  local automerge_mode="${3:-poll}"

  copier copy --trust --defaults --vcs-ref=HEAD \
    --data "site_generator=${variant}" \
    --data "do_releases=${do_releases}" \
    --data "automerge_mode=${automerge_mode}" \
    . "${out_dir}"
}

collect_copier_managed_paths() {
  local variants=("$@")
  local variant_dir
  local rel_path
  local all_paths=()

  for variant in "${variants[@]}"; do
    for do_releases in true false; do
      variant_dir="$(mktemp -d "${out_dir}/render-${variant}-${do_releases}.XXXXXX")"
      copier copy --trust --defaults --vcs-ref=HEAD \
        --data "site_generator=${variant}" \
        --data "do_releases=${do_releases}" \
        --data "automerge_mode=poll" \
        . "${variant_dir}" >/dev/null 2>&1

      while IFS= read -r rel_path; do
        all_paths+=("${rel_path}")
      done < <(cd "${variant_dir}" && find .github -type f | sort)
    done
  done

  printf '%s\n' "${all_paths[@]}" | sort -u
}

@test "copier renders mkdocs variant" {
  render_variant mkdocs true
  wf_dir="${out_dir}/.github/workflows"
  answers_file="${out_dir}/.copier-answers.ci.yml"

  [ -f "${wf_dir}/ci_update.yml" ]
  [ -f "${wf_dir}/pr_automerge.yml" ]
  [ ! -f "${wf_dir}/automerge_sweep.yml" ]
  [ -f "${wf_dir}/pr_labeler.yml" ]
  [ -f "${wf_dir}/release_draft.yml" ]
  [ -f "${wf_dir}/setup_labels.yml" ]
  [ -f "${wf_dir}/site.yml" ]
  [ -f "${answers_file}" ]

  run grep -q "mkdocs_site.yml@main" "${wf_dir}/site.yml"
  [ "$status" -eq 0 ]

  run grep -q "site_generator: mkdocs" "${answers_file}"
  [ "$status" -eq 0 ]

  run grep -q "do_releases: true" "${answers_file}"
  [ "$status" -eq 0 ]

  run grep -q "automerge_mode: poll" "${answers_file}"
  [ "$status" -eq 0 ]

  run grep -q "automerge-mode: poll" "${wf_dir}/pr_automerge.yml"
  [ "$status" -eq 0 ]

  run grep -Fq 'token: ${{ github.token }}' "${wf_dir}/pr_automerge.yml"
  [ "$status" -eq 0 ]

  run grep -Fq "cron: '17 * * * *'" "${wf_dir}/pr_automerge.yml"
  [ "$status" -eq 0 ]

  run grep -q '^      group: automerge-sweep$' "${wf_dir}/pr_automerge.yml"
  [ "$status" -eq 0 ]

  for workflow in pr_labeler ci_update; do
    run grep -Fq 'token: ${{ secrets.CI_BOT_TOKEN }}' "${wf_dir}/${workflow}.yml"
    [ "$status" -eq 0 ]
  done

  for workflow in pr_labeler pr_automerge; do
    run grep -q '^  pull_request:' "${wf_dir}/${workflow}.yml"
    [ "$status" -eq 0 ]

    run grep -q 'pull_request_target:' "${wf_dir}/${workflow}.yml"
    [ "$status" -ne 0 ]
  done

  run grep -Fq "head-branch: ['^dependabot/']" "${out_dir}/.github/ci-config.yml"
  [ "$status" -eq 0 ]

  run grep -q '^  schedule:' "${wf_dir}/pr_automerge.yml"
  [ "$status" -eq 0 ]

  run grep -Fq 'pr-number: ${{ github.event.pull_request.number }}' "${wf_dir}/pr_automerge.yml"
  [ "$status" -eq 0 ]

  run grep -Fq 'automerge_sweep.yml@main' "${wf_dir}/pr_automerge.yml"
  [ "$status" -eq 0 ]

  run grep -c "automerge-mode: poll" "${wf_dir}/pr_automerge.yml"
  [ "$output" = 2 ]

  run grep -q "DRAFT_RELEASE_ID" "${wf_dir}/release_draft.yml"
  [ "$status" -ne 0 ]
}

@test "copier skips site workflow when disabled" {
  render_variant none true
  wf_dir="${out_dir}/.github/workflows"
  answers_file="${out_dir}/.copier-answers.ci.yml"

  [ -f "${wf_dir}/ci_update.yml" ]
  [ -f "${wf_dir}/pr_automerge.yml" ]
  [ -f "${wf_dir}/pr_labeler.yml" ]
  [ -f "${wf_dir}/release_draft.yml" ]
  [ -f "${wf_dir}/setup_labels.yml" ]
  [ ! -f "${wf_dir}/site.yml" ]
  [ -f "${answers_file}" ]

  run grep -q "site_generator: none" "${answers_file}"
  [ "$status" -eq 0 ]
}

@test "copier renders jekyll variant" {
  render_variant jekyll true
  wf_dir="${out_dir}/.github/workflows"
  answers_file="${out_dir}/.copier-answers.ci.yml"

  [ -f "${wf_dir}/ci_update.yml" ]
  [ -f "${wf_dir}/pr_automerge.yml" ]
  [ -f "${wf_dir}/pr_labeler.yml" ]
  [ -f "${wf_dir}/release_draft.yml" ]
  [ -f "${wf_dir}/setup_labels.yml" ]
  [ -f "${wf_dir}/site.yml" ]
  [ -f "${answers_file}" ]

  run grep -q "jekyll_site.yml@main" "${wf_dir}/site.yml"
  [ "$status" -eq 0 ]

  run grep -q "site_generator: jekyll" "${answers_file}"
  [ "$status" -eq 0 ]
}

@test "copier skips release draft workflow when do_releases is false" {
  render_variant mkdocs false
  wf_dir="${out_dir}/.github/workflows"
  answers_file="${out_dir}/.copier-answers.ci.yml"

  [ -f "${wf_dir}/ci_update.yml" ]
  [ -f "${wf_dir}/pr_automerge.yml" ]
  [ -f "${wf_dir}/pr_labeler.yml" ]
  [ ! -f "${wf_dir}/release_draft.yml" ]
  [ -f "${wf_dir}/setup_labels.yml" ]
  [ -f "${wf_dir}/site.yml" ]
  [ -f "${answers_file}" ]

  run grep -q "do_releases: false" "${answers_file}"
  [ "$status" -eq 0 ]
}

@test "copier renders native automerge mode" {
  render_variant mkdocs true native
  wf_dir="${out_dir}/.github/workflows"
  answers_file="${out_dir}/.copier-answers.ci.yml"

  run grep -q "automerge_mode: native" "${answers_file}"
  [ "$status" -eq 0 ]

  run grep -c "automerge-mode: native" "${wf_dir}/pr_automerge.yml"
  [ "$status" -eq 0 ]
  [ "$output" = 2 ]
}

@test "copier update manifest matches rendered managed paths" {
  expected="$(cat "${manifest_path}")"

  actual="$(
    collect_copier_managed_paths none mkdocs jekyll | sed '/^$/d' | sort -u
  )"
  [ "$?" -eq 0 ]

  if [ "$actual" != "$expected" ]; then
    echo "Manifest mismatch."
    echo
    echo "Expected:"
    printf '%s\n' "$expected"
    echo
    echo "Actual:"
    printf '%s\n' "$actual"
    false
  fi
}
