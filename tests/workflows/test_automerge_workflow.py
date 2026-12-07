import json
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
EVENTS = {'opened', 'reopened', 'ready_for_review', 'synchronize', 'labeled', 'unlabeled'}


def pull_request(number=123, **changes):
    return {
        'number': number, 'state': 'open', 'draft': False,
        'head': {'repo': {'full_name': 'owner/repo'}, 'sha': f'sha-{number}'},
        'labels': [{'name': 'automerge'}], 'auto_merge': None, **changes,
    }


def live_pr(**changes):
    return {'state': 'OPEN', 'labels': [{'name': 'automerge'}],
            'isDraft': False, 'isCrossRepository': False, 'headRefOid': 'checked-sha', **changes}


class AutomergeWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = yaml.safe_load((REPO_ROOT / '.github/workflows/automerge.yml').read_text())
        cls.jobs = cls.worker['jobs']
        cls.sweep = yaml.safe_load((REPO_ROOT / '.github/workflows/automerge_sweep.yml').read_text())

    def step(self, job_id, step_id):
        return next(step for step in self.jobs[job_id]['steps'] if step.get('id') == step_id)

    def run_step(self, step, env=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gh = root / 'gh'
            gh.write_text(
                '#!/bin/sh\n'
                'printf "%s\\n" "$*" >> "$GH_CALLS"\n'
                'if [ "$1" = "api" ]; then printf "%s" "$PR_PAGES"; '
                'elif [ "$1 $2" = "pr view" ]; then printf "%s" "$PR_DATA"; fi\n'
                'exit "${FAKE_GH_EXIT_CODE:-0}"\n'
            )
            gh.chmod(0o755)
            script = step['run'].replace('${{ inputs.pr-number }}', '123')
            script = script.replace('${{ github.repository }}', 'owner/repo')
            output = root / 'output'
            defaults = {
                'REPOSITORY': 'owner/repo', 'AUTOMERGE_MODE': 'native',
                'LABEL_REMOVED': 'false', 'PR_NUMBER': '123',
                'EXPECTED_HEAD_SHA': 'checked-sha', 'PR_PAGES': '[[]]',
                'PR_DATA': json.dumps(live_pr()),
            }
            subprocess.run(
                ['bash', '-c', script],
                env={**os.environ, **defaults, **(env or {}),
                     'PATH': f'{root}:{os.environ["PATH"]}',
                     'GITHUB_OUTPUT': str(output),
                     'GITHUB_STEP_SUMMARY': str(root / 'summary'), 'GH_CALLS': str(root / 'calls')},
                check=True, capture_output=True, text=True,
            )
            result = dict(line.split('=', 1) for line in output.read_text().splitlines()) if output.exists() else {}
            result['_gh_calls'] = (root / 'calls').read_text().splitlines() if (root / 'calls').exists() else []
            result['_summary'] = (root / 'summary').read_text() if (root / 'summary').exists() else ''
            return result

    def discover(self, **env):
        return self.run_step(self.sweep['jobs']['discover']['steps'][0], env)

    def callers(self, name):
        paths = (REPO_ROOT / f'.github/workflows/{name}.yml',
                 REPO_ROOT / f'copier/template/.github/workflows/{name}.yml.jinja')
        return [yaml.safe_load(path.read_text()) for path in paths]

    def test_entrypoint_routes_pr_events_to_shared_worker(self):
        for caller in self.callers('pr_automerge'):
            self.assertEqual(set(caller[True]), {'pull_request', 'schedule', 'workflow_dispatch'})
            self.assertEqual(set(caller[True]['pull_request']['types']), EVENTS)
            job = caller['jobs']['pr-automerge']
            self.assertEqual(job['if'], "${{ github.event_name == 'pull_request' && github.event.pull_request.state == 'open' && github.event.pull_request.head.repo.full_name == github.repository }}")
            self.assertIn('github.event.pull_request.head.repo.full_name == github.repository', job['if'])
            self.assertEqual(job['uses'], 'athackst/ci/.github/workflows/automerge.yml@main')
            self.assertEqual(job['with']['pr-number'], '${{ github.event.pull_request.number }}')
            self.assertEqual(job['with']['head-sha'], '${{ github.event.pull_request.head.sha }}')
            self.assertNotIn('disable-automerge', job['with'])
            self.assertEqual(job['secrets']['token'], '${{ github.token }}')

    def test_entrypoint_routes_scheduled_and_manual_runs_to_discovery(self):
        for caller in self.callers('pr_automerge'):
            self.assertEqual(caller[True]['schedule'], [{'cron': '17 * * * *'}])
            self.assertNotIn('concurrency', caller)
            job = caller['jobs']['sweep']
            self.assertEqual(job['if'], "${{ github.event_name == 'schedule' || github.event_name == 'workflow_dispatch' }}")
            self.assertEqual(job['concurrency'], {'group': 'automerge-sweep', 'cancel-in-progress': False})
            self.assertEqual(job['uses'], 'athackst/ci/.github/workflows/automerge_sweep.yml@main')
            self.assertEqual(job['secrets']['token'], '${{ github.token }}')
            self.assertEqual(job['with']['automerge-mode'], caller['jobs']['pr-automerge']['with']['automerge-mode'])

    def test_all_updates_share_per_pr_concurrency_and_worker(self):
        self.assertEqual(self.worker['concurrency'], {
            'group': 'automerge-${{ github.repository }}-${{ inputs.pr-number }}',
            'cancel-in-progress': False,
        })
        update = self.sweep['jobs']['update']
        self.assertEqual(update['uses'], './.github/workflows/automerge.yml')
        self.assertEqual(update['with'], {
            'pr-number': '${{ matrix.number }}', 'head-sha': '${{ matrix.head_sha }}',
            'automerge-mode': '${{ inputs.automerge-mode }}',
        })
        self.assertIs(update['strategy']['fail-fast'], False)
        self.assertNotIn('strategy', self.jobs['merge'])
        guard = self.step('precheck', 'decision')['env']['LABEL_REMOVED']
        for condition in ("github.event_name == 'pull_request'",
                          "github.event.action == 'unlabeled'",
                          "github.event.label.name == 'automerge'",
                          "github.event.pull_request.number == inputs.pr-number",
                          "github.event.pull_request.head.repo.full_name == github.repository"):
            self.assertIn(condition, guard)
        self.assertNotIn('disable-automerge', self.worker[True]['workflow_call']['inputs'])
        self.assertNotIn('GITHUB_EVENT_PATH', json.dumps(self.worker))

    def test_worker_selects_native_or_poll_only_for_eligible_pr(self):
        for mode in ('native', 'poll'):
            result = self.run_step(self.step('precheck', 'decision'), {'AUTOMERGE_MODE': mode})
            self.assertEqual(result['mode'], mode)
        for changes in ({'labels': []}, {'state': 'CLOSED'}, {'isDraft': True},
                        {'isCrossRepository': True}, {'headRefOid': 'new-sha'}):
            with self.subTest(changes=changes):
                result = self.run_step(self.step('precheck', 'decision'), {'PR_DATA': json.dumps(live_pr(**changes))})
                self.assertEqual(result['mode'], '')
                self.assertTrue(result['reason'])

    def test_label_removal_selects_disable_without_reading_pr_state(self):
        for mode in ('native', 'poll'):
            result = self.run_step(self.step('precheck', 'decision'), {
                'AUTOMERGE_MODE': mode, 'LABEL_REMOVED': 'true',
                'PR_DATA': json.dumps(live_pr(isDraft=True, labels=[])),
            })
            self.assertEqual(result['mode'], 'disable')
            self.assertEqual(result['_gh_calls'], [])

    def test_sweep_paginates_and_only_selects_labeled_prs(self):
        pages = [
            [pull_request(1), pull_request(2, labels=[], auto_merge={'enabled_by': {'login': 'github-actions[bot]'}})],
            [pull_request(3, labels=[]), pull_request(4, draft=True),
             pull_request(5, head={'repo': {'full_name': 'fork/repo'}, 'sha': 'fork-sha'}),
             pull_request(6, state='closed')],
        ]
        result = self.discover(PR_PAGES=json.dumps(pages))
        self.assertEqual(json.loads(result['matrix'])['include'], [
            {'number': 1, 'head_sha': 'sha-1'},
        ])
        self.assertEqual(result['count'], '1')
        self.assertEqual(result['_gh_calls'], ['api --paginate --slurp repos/owner/repo/pulls?state=open&per_page=100'])

    def test_empty_sweep_does_not_schedule_updates(self):
        for pages in ('[]', '[[]]'):
            self.assertEqual(self.discover(PR_PAGES=pages)['count'], '0')

    def test_disabled_skips_discovery_worker_and_summaries(self):
        # The job guards apply before any API query or disable request can run.
        self.assertEqual(self.jobs['precheck']['if'], "${{ inputs.automerge-mode != 'disabled' }}")
        self.assertEqual(self.sweep['jobs']['discover']['if'], "${{ inputs.automerge-mode != 'disabled' }}")
        self.assertIn("needs.precheck.result == 'success'", self.jobs['merge']['if'])
        self.assertIn("needs.discover.result == 'success'", self.sweep['jobs']['update']['if'])
        for workflow in (self.worker, self.sweep):
            self.assertEqual(workflow['jobs']['summary']['if'],
                             "${{ always() && inputs.automerge-mode != 'disabled' }}")

    def test_discovery_failures_and_invalid_modes_are_reported(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.discover(FAKE_GH_EXIT_CODE='1')
        with self.assertRaises(subprocess.CalledProcessError):
            self.discover(AUTOMERGE_MODE='unexpected')

    def test_disable_is_direct_and_does_not_hide_failures(self):
        step = self.step('merge', 'disable-merge')
        self.assertEqual(step['if'], "${{ needs.precheck.outputs.mode == 'disable' }}")
        self.assertEqual(self.run_step(step)['_gh_calls'], ['pr merge 123 --repo owner/repo --disable-auto'])
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_step(step, {'FAKE_GH_EXIT_CODE': '1'})

    def test_live_eligibility_requires_current_label_and_commit(self):
        for changes, expected in (({}, True), ({'labels': []}, False),
                                  ({'state': 'CLOSED'}, False), ({'isDraft': True}, False),
                                  ({'isCrossRepository': True}, False), ({'headRefOid': 'new-sha'}, False)):
            result = self.run_step(self.step('merge', 'eligibility'), {'PR_DATA': json.dumps(live_pr(**changes))})
            self.assertEqual(result['eligible'], str(expected).lower())

    def test_native_and_poll_modes_keep_their_check_handling(self):
        eligibility = self.step('merge', 'eligibility')
        self.assertEqual(eligibility['if'], "${{ needs.precheck.outputs.mode == 'native' || steps.checks.outcome == 'success' }}")
        for mode, step_id, auto_flag in (('native', 'native-merge', ' --auto'), ('poll', 'poll-merge', '')):
            step = self.step('merge', step_id)
            self.assertIn(f"needs.precheck.outputs.mode == '{mode}'", step['if'])
            self.assertIn("steps.eligibility.outputs.eligible == 'true'", step['if'])
            self.assertEqual(step['env']['EXPECTED_HEAD_SHA'], '${{ inputs.head-sha }}')
            self.assertEqual(self.run_step(step)['_gh_calls'], [
                f'pr merge 123 --repo owner/repo{auto_flag} --squash --match-head-commit checked-sha',
            ])
        self.assertIn("steps.checks.outcome == 'success'", self.step('merge', 'poll-merge')['if'])
        self.assertEqual(self.step('merge', 'checks')['with']['commit_sha'], '${{ inputs.head-sha }}')

    def test_poll_excludes_pending_worker_and_sweep_checks(self):
        pattern = self.step('merge', 'checks')['with']['checks_exclude']
        for workflow in (self.worker, self.sweep):
            for job in workflow['jobs'].values():
                self.assertIsNotNone(re.fullmatch(pattern, job['name']))

    def test_summary_covers_skips_and_failures(self):
        summary = self.jobs['summary']
        self.assertEqual(summary['if'], "${{ always() && inputs.automerge-mode != 'disabled' }}")
        env = {'AUTOMERGE_MODE': 'native', 'PRECHECK_RESULT': 'success', 'MERGE_RESULT': 'skipped',
               'PR_NUMBER': '123', 'REASON': 'PR is not eligible.', 'MERGE_SUMMARY': ''}
        self.assertIn('Skipped: PR is not eligible.', self.run_step(summary['steps'][0], env)['_summary'])
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_step(summary['steps'][0], {**env, 'PRECHECK_RESULT': 'failure'})
        sweep_summary = self.sweep['jobs']['summary']['steps'][0]
        self.assertIn('No automerge changes were needed.', self.run_step(sweep_summary, {
            'DISCOVERY_RESULT': 'success', 'UPDATE_RESULT': 'skipped', 'PLANNED_COUNT': '0',
        })['_summary'])

    def test_ci_updater_and_labeler_continue_to_opt_in_with_labels(self):
        workflow = yaml.safe_load((REPO_ROOT / '.github/workflows/ci_updater.yml').read_text())
        self.assertIn('automerge', workflow['jobs']['update']['with']['pr-labels'])
        config = yaml.safe_load((REPO_ROOT / '.github/ci-config.yml').read_text())
        self.assertIn({'head-branch': ['^dependabot/']}, config['labels']['automerge'])


if __name__ == '__main__':
    unittest.main()
