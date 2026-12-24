# Incident 005: broken change merged because required checks were not saved

- **Date:** 2026-12-23
- **Type:** real incident during a planned test
- **Status:** resolved
- **Impact:** a broken checkout change reached `main` for about 15 minutes.
  No deploy happened (there is no CD yet), so the store in the cluster was not affected.

## Summary
A branch ruleset (`protect-main`) was created to block merges into `main` unless
the four CI checks pass. To prove it, a pull request broke the checkout on purpose
(it returned 200 instead of 502 when payments fails). CI failed as expected, but
the pull request could still be merged, and it was. The required checks had been
added in the ruleset form but never saved.

## Timeline (UTC-03:00)
- **22:02** Ruleset `protect-main` created: active, targeting `main`.
- **22:07** PR #4 opened with the broken change. `Test checkout` failed.
- **~22:10** PR #4 merged. The merge box said "Able to merge".
- **22:13** Investigation: the target (`main`) and the enforcement were correct.
- **22:19** PR #5 opened with `git revert -m 1` of the merge commit.
- **~22:25** PR #5 merged with green checks. `main` back to the good code.
- **22:36** Retest with PR #6: the merge box said "Some non-required checks are failing".
- **22:39** The four checks added to "Require status checks to pass" and saved.
- **22:40** PR #6 showed "Required checks failing" and a disabled merge button.
  PR #6 closed without merge; test branches deleted.

## Root cause
The "Require status checks to pass" rule had no checks saved, so GitHub treated
every check as optional. The ruleset was active and targeted `main`, which made it
look correct at first glance.

## Contributing factors
- A rule that had never been tested was assumed to work.
- During the retest, `git switch -c` failed because the branch name already
  existed, and the next commands kept running on `main`. The broken commit landed
  on local `main` only; it was moved to a new branch with `git branch` and
  `git reset --hard origin/main` before any push.

## What went well
- CI caught the bug: the unit tests expect 502 and failed on 200.
- `needs: test` skipped the image build for the broken code.
- The fix used `git revert`, so the history of `main` was not rewritten.
- The ruleset was retested with the same broken change after the fix.

## Lessons learned
- "Some non-required checks are failing" means CI only warns.
  "Required checks failing" with a disabled merge button means the lock works.
- Always prove a protection rule with a change that must be blocked.
- When one command in a sequence fails, read the output before going on.
- `git push --delete` with several branches is all or nothing: if one does not
  exist, none are deleted.
- If a CI job is renamed, update the ruleset, or every pull request will wait
  forever for the old check name ("Expected").

## Action items
- [x] Save the four required checks in `protect-main`.
- [x] Revert the broken change on `main`.
- [ ] Before CD (phase 5.4), confirm that a red pull request cannot be merged.
