# Game day 003: all checkout replicas on a single node

- **Date:** 2026-12-14
- **Type:** planned simulation (game day)
- **Status:** completed

## Scenario
After the node maintenance in game day 002, all three checkout pods ended up on
estudo-worker2. kubectl uncordon does not move pods back, and nothing in the
Deployment asks the scheduler to spread the replicas across nodes.

## Risk
The PodDisruptionBudget only protects voluntary disruptions. If estudo-worker2
crashes, all checkout replicas go down at the same time and the store is offline
until new pods are scheduled and become ready on another node.

## Hypothesis
Adding topologySpreadConstraints with topologyKey kubernetes.io/hostname makes the
scheduler place the replicas on different nodes (2 + 1 with two workers), so a
single node failure no longer takes the whole checkout down.

## Change
- Added topologySpreadConstraints to the checkout Deployment: maxSkew 1,
  topologyKey kubernetes.io/hostname, whenUnsatisfiable DoNotSchedule,
  nodeTaintsPolicy Honor and matchLabelKeys pod-template-hash.
- nodeTaintsPolicy Honor is required in this cluster: without it, the tainted
  control-plane node counts as a domain with 0 pods, and the third replica would
  stay Pending forever.
- After the rollout, the pods were spread 2 + 1 across estudo-worker and estudo-worker2.

## Result
### Test 1 (evidence lost)
- Stopped estudo-worker with docker stop to simulate a node crash.
- The node became NotReady after about 40-50 seconds and its pods left the
  EndpointSlice. After about 5 minutes, the two lost pods were replaced on
  estudo-worker2, so all three replicas ended up on the same node again.
- The test client pod had been scheduled on the crashed node. It was a bare pod
  (kubectl run, no controller), so it was deleted with the node and its logs were lost.

### Test 2 (client pinned to the safe node)
- Spread the pods again (2 on estudo-worker, 1 on estudo-worker2) and pinned the
  client pod to estudo-worker2 with nodeName.
- Stopped estudo-worker at about 17:27:34 UTC.
- The client ran 67 requests: 60 returned 200 and 7 failed (000). All failures
  happened between 17:27:36 and 17:28:25 UTC, about 49 seconds, while Kubernetes
  had not yet detected the crash and still sent part of the traffic to the dead pods.
- After the node became NotReady, every request returned 200, served by the single
  pod on estudo-worker2. The store never went fully down.
- The node was restarted before the 5-minute eviction timeout, so the two pods were
  not replaced: the kubelet restarted their containers on the same node (RESTARTS 1,
  same IPs) and they rejoined the EndpointSlice. The spread stayed 2 + 1.
- Raw client log: 003-client-log.txt.

## Lessons learned
- topologySpreadConstraints keeps a single node crash from taking the whole
  checkout down, but it does not remove errors during the detection window
  (about 40-50 seconds in this cluster).
- Spreading only applies at scheduling time. After the 5-minute eviction, all
  replacements went to the only healthy worker, and nothing rebalanced them when
  the node came back (a rollout restart or a descheduler is needed).
- Bare pods are not recreated when their node is lost. Test tools must run on a
  node that will not be disrupted, or be managed by a controller.
- kubectl logs reads from the node's kubelet: when the node is down, the logs are
  unreachable or lost. Centralized logging is needed (phase 6).
- Remedies for the detection window: client retries and circuit breakers /
  outlier detection (phases 7 and 9), and alerts on node health (phase 6).
