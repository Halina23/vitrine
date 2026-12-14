# Game day 004: bad image tag and rollback

- **Date:** 2026-12-14
- **Type:** planned simulation (game day)
- **Status:** completed

## Scenario
A deploy changes the checkout image to a tag with a typo (nginx:1.27-alpne).
The image does not exist, so the new pods cannot start.

## Hypothesis
The rolling update keeps the old pods serving traffic while the new pods fail,
so the store stays online. kubectl rollout undo restores the previous version in
seconds, and Git must then be reverted so the file matches the cluster again.

## Result
- The bad change was committed and applied. kubectl rollout status --timeout=60s
  timed out: the rollout was stuck.
- One new pod (ReplicaSet b499f5b69) stayed in ImagePullBackOff. Its events showed
  the root cause: "nginx:1.27-alpne: not found" on docker.io, with the kubelet
  retrying with an exponential back-off (5 pull attempts in about 5 minutes).
- The three old pods (ReplicaSet 5f748cff94) kept running and serving traffic.
  With 3 replicas, the default maxUnavailable of 25% rounds down to 0, so no old
  pod is removed before a new one is ready. The in-cluster curl returned 200.
- kubectl rollout undo restored the previous revision immediately: the broken pod
  was removed and the three old pods were kept.
- After the rollback, kubectl diff showed drift: the file in Git still had the bad
  image. git revert fixed the file, and kubectl diff came back empty.

## Lessons learned
- A rolling update with readiness probes protects the store from a broken image:
  the failed version never receives traffic.
- ImagePullBackOff: read the Failed event in kubectl describe pod. "not found"
  means a wrong name or tag; "unauthorized" means a private registry without a
  pull secret.
- Mitigate first in the cluster (rollout undo), then fix the source of truth (git
  revert). Skipping the Git step leaves drift, and the next apply or GitOps sync
  would bring the bad version back.
- Pin image tags carefully and validate them in CI before deploying (phase 5).
