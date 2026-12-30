# Incident 008: GitHub Actions jobs stuck in Queued after a GitHub incident

- **Date:** 2026-12-30
- **Type:** real incident (external dependency)
- **Status:** resolved
- **Impact:** the required checks of PR #31 (reuse the HTTP connection to payments) did not
  start for several hours, so the PR could not be merged and the deploy was delayed
  from about 13:27 to about 18:25. The store was not affected.

## Summary
PR #31 triggered the CI workflow, but its jobs stayed in `Queued` and no GitHub-hosted runner
picked them up. Earlier that day, GitHub had an Actions incident ("Delays in Actions runner
group updates"), marked resolved at 13:21. A re-run and a new run from reopening the PR were
queued the same way. The ruleset `protect-main` blocked the merge, as designed.

## Timeline (UTC-03:00, approximate)
- **09:13 to 13:21** GitHub Actions incident on githubstatus.com:
  "Delays in Actions runner group updates".
- **~13:16** First `git push` of the branch failed with `Authentication failed`
  (the VS Code credential channel was stale again, as on 2026-12-14).
- **~13:25** GitHub CLI (`gh`) installed and configured as the Git credential helper;
  the push worked.
- **~13:27** PR #31 opened. CI run #42 created; `Test checkout` and `Test payments` in `Queued`.
- **13:55** Still queued after almost 30 minutes. githubstatus.com: Actions "Operational".
- **~13:58** Re-run of #42 (attempt 3): queued again.
- **14:03** PR closed and reopened: new run #43, queued again.
- **14:23** `gh api .../actions/jobs/<id>`: `"status": "queued"`, `"runner_name": null`,
  label `ubuntu-24.04`. No runner was ever assigned.
- **~14:35 to ~18:07** Machine suspended. During this time the checks ran and passed.
- **~18:13** PR #31 merged. Deploy PR #32 opened by the bot.
- **~18:20** PR #32 approved ("Approve workflows to run") and merged.
- **~18:25** Argo CD rolled out new checkout and payments pods.

## Root cause
Most likely, a backlog in the GitHub-hosted runner queue left by the Actions incident.
This is outside our control: the workflow, the runner label and the code were the same
that ran normally the day before (PR #29).

## Contributing factors
- The status page showed "Operational" while jobs in this repository were still not starting.
- Re-running and reopening only add new runs to the same queue.

## What went well
- The ruleset held: no merge without the required checks, even with the tests passing locally.
- The required checks were not removed to get around the problem (lesson from incident 005).
- `gh api` showed the real state of the jobs (`queued`, no runner) instead of guessing.
- The waiting time was used to measure the latency baseline before the change.

## Lessons learned
- `Queued` with `runner_name: null` means no runner picked up the job; nothing in the code ran.
  A code problem would show a job that starts and fails.
- If both test jobs are stuck, including one whose code did not change, suspect the platform.
- A status page can be "Operational" while effects of an incident remain; trust your own checks.
- CI is an external dependency of the deploy flow. When it is down, the safe choice is to wait.

## Action items
- [x] Use `gh` as the Git credential helper, so `git push` no longer depends on VS Code.
- [ ] Add githubstatus.com to the troubleshooting checklist for stuck CI.
- [ ] Decide in advance how long to wait before escalating (GitHub Support / Community).
