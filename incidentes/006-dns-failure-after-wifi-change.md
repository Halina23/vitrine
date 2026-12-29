# Incident 006: Argo CD down after a Wi-Fi change (DNS failure in WSL)

- **Date:** 2026-12-29
- **Type:** real incident
- **Status:** resolved
- **Impact:** for about 75 minutes, Argo CD could not compare or sync the app
  (Sync Status "Unknown"), so the deploy of `6d0ec6c` was delayed.
  The store kept working: checkout and payments use `imagePullPolicy: IfNotPresent`
  and their images were already on the nodes.

## Summary
After the machine was restarted and the Wi-Fi network was changed, DNS stopped working
inside WSL. Most Argo CD components use `imagePullPolicy: Always`, so when their
containers restarted they had to reach the registry, and the image pulls failed.
Without `argocd-repo-server`, Argo CD could not generate the manifests from Git.

## Timeline (UTC-03:00, approximate)
- **~12:00** Machine restarted. Later, the Wi-Fi network was changed.
- **~12:38** `argocd-repo-server` and `argocd-redis` start failing to pull their images.
- **~12:57** Deploy PR #14 (`6d0ec6c`) merged.
- **13:06** Argo CD UI: Sync Status "Unknown", App Conditions "1 Error":
  `ComparisonError ... dial tcp 10.96.221.191:8081: i/o timeout` (the repo-server Service).
- **13:10** `kubectl get pods -o wide`: repo-server and redis in `ErrImagePull`.
  The repo-server EndpointSlice pointed to the right pod IP, so the Service was fine.
- **13:16** Pod events: `lookup quay.io on 172.17.0.1:53: server misbehaving`.
- **13:24** First hypothesis (Docker kept an old WSL DNS address) rejected:
  WSL and the nodes used the same upstream, `172.28.64.1`.
- **13:37** `getent hosts` failed for `quay.io` and `github.com` in WSL and on the nodes.
  The problem was WSL DNS, not Kubernetes or Docker.
- **13:38** Trigger confirmed: the Wi-Fi network had been changed.
- **13:45** First fix: `generateResolvConf = false` in `/etc/wsl.conf` and a static
  `/etc/resolv.conf`, then `wsl --shutdown`.
- **13:47** The first fix made it worse: `systemd-resolved` recreated the `/etc/resolv.conf`
  symlink (stub `127.0.0.53`) with no upstream servers. All Argo CD pods went to
  `ImagePullBackOff`.
- **13:49** Second fix: `/etc/systemd/resolved.conf.d/dns.conf` with public DNS servers.
  `resolvectl status` showed `1.1.1.1 8.8.8.8`, and `quay.io` resolved in WSL.
- **13:50** Both worker nodes resolved `quay.io`.
- **13:51** All 7 Argo CD pods `Running`.
- **13:53** Argo CD Synced to `main`; the store shows "deployed by Argo CD".

## Root cause
In the default (NAT) networking mode, WSL forwards DNS queries to Windows at
`172.28.64.1`. After the Wi-Fi change, that forwarder stopped answering. The kind nodes
inherit DNS from WSL through Docker, so every image pull from a registry failed.

## Contributing factors
- Argo CD components use `imagePullPolicy: Always`, so every container restart needs
  the registry, even when the image is already on the node.
- The first fix did not account for `systemd-resolved` (enabled by `systemd=true`), which
  manages `/etc/resolv.conf` in this Ubuntu. Replacing the file was undone on restart.
- DNS tunneling, the option Microsoft recommends for this problem, needs Windows 11 22H2
  or later, and this machine runs Windows 10.

## What went well
- The store stayed up the whole time.
- The diagnosis went layer by layer: Argo CD UI, pod status, pod events, node DNS, WSL DNS.
- `getent hosts ... || echo FAILED` in WSL and on the nodes separated the layers quickly.
- A wrong hypothesis was checked and dropped instead of acted on.

## Lessons learned
- "Unknown" in Argo CD means it could not compare; read App Conditions first.
- `i/o timeout` to a Service IP: check whether the pods behind it are Ready.
- `server misbehaving` in an image pull is a DNS problem, not a wrong image name
  (that would be `not found`, as in game day 004).
- On a system with `systemd-resolved`, configure DNS through it, not by editing
  `/etc/resolv.conf`.

## Action items
- [x] Public DNS for `systemd-resolved` in `/etc/systemd/resolved.conf.d/dns.conf`.
- [x] `generateResolvConf = false` in `/etc/wsl.conf`.
- [ ] Add `getent hosts quay.io` to the start-of-day checks.
- [ ] Consider `imagePullPolicy: IfNotPresent` for the Argo CD components in the lab.
- [ ] If the machine moves to Windows 11, switch to DNS tunneling.

## How to revert
On a network that blocks public DNS: delete `/etc/systemd/resolved.conf.d/dns.conf`,
remove the `[network]` block from `/etc/wsl.conf`, and run `wsl --shutdown`.
