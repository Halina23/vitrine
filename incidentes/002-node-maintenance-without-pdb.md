# Game day 002: node maintenance without a PDB

- **Date:** 2026-12-12
- **Type:** planned simulation (game day)
- **Status:** completed

## Scenario
On the eve of Black Friday, the platform team needs to perform maintenance on the
estudo-worker node. They run kubectl drain, which evicts the pods from the node so
they come back up elsewhere. Two of the three checkout pods are running on that node.

## Hypothesis
Without a PodDisruptionBudget, the drain evicts both checkout pods at the same time,
and the store serves traffic from a single pod until the replacements are ready.

## What I will observe
- How many checkout pods stay ready during the drain.
- Whether traffic keeps returning 200.

## Result without a PDB
- Hypothesis confirmed: the drain evicted both checkout pods on estudo-worker
  (gxktf and lzvhb) at the same time, with no wait.
- For about 5 seconds, only one checkout pod (292hg) was ready. The replacements
  (4zsvh and 24z77) became ready on estudo-worker2. Recovery was fast only because
  the nginx image was already cached and starts instantly.
- In the same drain, the web app (namespace estudo), which has a PDB with
  minAvailable: 2, was evicted one pod at a time: the drain retried every 5 seconds
  until the replacement was ready.
- After the drain, all three checkout pods ended up on estudo-worker2, a single
  point of failure.
- Near miss: the first drain attempt ran in a terminal still pointing to the
  portfolio cluster. It failed only because that VM was off. Fixed with the `lab`
  alias and `--context kind-estudo` on destructive commands.

## Result with a PDB
- Added loja/k8s/12-checkout-pdb.yaml (minAvailable: 2, selector
  app.kubernetes.io/name: checkout). With 3 ready pods, ALLOWED DISRUPTIONS = 1.
- Spread the pods again (uncordon + rollout restart): 2 pods on estudo-worker,
  1 on estudo-worker2, the same starting point as the first test.
- The drain evicted gw4xf, and the eviction of 5gf62 was refused ("Cannot evict pod
  as it would violate the pod's disruption budget"). After the replacement became
  ready, the drain retried and evicted 5gf62.
- The replacements (2ckdb and dzvnl) were created 5 seconds apart, one after the
  other. The checkout never had fewer than 2 ready pods.

## Lessons learned
- A PDB only protects voluntary disruptions (drain, cluster upgrades). It does not
  protect against a node crash or an OOM kill.
- minAvailable must leave room: with 3 replicas, minAvailable: 2 allows one pod out
  at a time. With minAvailable equal to the replica count, a drain would hang forever.
- The PDB selector must match the pod labels, or it silently protects nothing.
- uncordon does not move pods back. After both drains, all checkout pods ended up on
  a single node. Next step: topologySpreadConstraints to keep replicas on different nodes.
- rollout restart adds a restartedAt annotation to the pod template. It creates a new
  ReplicaSet and a known drift between Git and the cluster.
- Always confirm the cluster before destructive commands (`lab`, `--context`).
