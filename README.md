# Vitrine

A small e-commerce lab for practicing DevOps end to end: Docker, Kubernetes, CI/CD,
GitOps, resilience and incident response.

## Services

| Service | Description |
| --- | --- |
| `checkout` | Store page; places orders by calling `payments` |
| `payments` | Simulated payment gateway, with configurable latency and failure rate |

## How a change reaches the cluster

1. Open a pull request with a code change. CI runs lint, tests, image build and scan.
2. Merge it. The `protect-main` ruleset only allows the merge when the four required
   checks pass.
3. On `main`, CI builds the images again, scans them, and pushes them to GHCR with the
   commit SHA as the tag.
4. CI opens a `Deploy <short SHA>` pull request that updates the image tags in `k8s/`.
5. Approve the workflow runs on that pull request, wait for the checks, and merge it.
6. Argo CD sees the new `main` and rolls out the new images.

Nobody runs `kubectl apply` for a deploy: Git is the source of truth.

## CI pipeline

`.github/workflows/ci.yml`, one job per service (matrix):

| Job | Runs on | What it does |
| --- | --- | --- |
| `Test <service>` | pull requests and `main` | `ruff check` and `pytest` |
| `Build and scan <service>` | pull requests and `main` | `docker build` and Trivy scan (fails on fixable CRITICAL); pushes to GHCR only on `main` |
| `Open deploy pull request` | `main` only | Updates the image tags in `k8s/` and opens the deploy pull request |

Pushes to `main` that only change `k8s/`, `argocd/`, `incidentes/` or `*.md` do not run
the pipeline, so merging a deploy pull request does not start another one.

Images:

- `ghcr.io/halina23/vitrine-checkout:<commit SHA>`
- `ghcr.io/halina23/vitrine-payments:<commit SHA>`

## Deploy with Argo CD

`argocd/application.yaml` deploys `k8s/` from `main` to the `loja` namespace, with auto
sync and `selfHeal` (manual changes in the cluster are reverted to Git).

Bootstrap on the kind cluster (once):

    kubectl --context kind-estudo create namespace argocd
    kubectl --context kind-estudo apply -n argocd --server-side --force-conflicts \
      -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.7/manifests/install.yaml
    kubectl --context kind-estudo apply -f argocd/application.yaml

Open the UI:

    kubectl --context kind-estudo -n argocd port-forward svc/argocd-server 8443:443
    # https://localhost:8443, user admin; initial password in the
    # argocd-initial-admin-secret Secret

Open the store:

    kubectl --context kind-estudo -n loja port-forward service/checkout 8080:80
    # http://localhost:8080

## Run locally

With Docker Compose:

    docker compose up -d --build
    # http://localhost:8002

Tests and lint:

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r app/payments/requirements-dev.txt -r app/checkout/requirements-dev.txt
    (cd app/payments && ruff check . && python -m pytest -v)
    (cd app/checkout && ruff check . && python -m pytest -v)

## Repository layout

- `app/`: service code, tests and Dockerfiles
- `k8s/`: Kubernetes manifests (namespace `loja`), deployed by Argo CD
- `argocd/`: the Argo CD Application
- `.github/workflows/`: CI pipeline
- `incidentes/`: incident reports and game days
- `compose.yaml`: local environment
- `ruff.toml`: lint configuration

## History

Moved from the `loja/` folder of
[softhubco-academy](https://github.com/Halina23/softhubco-academy), keeping the full history.

## Observability

- Both services expose Prometheus metrics at `/metrics`: `http_requests_total`
  (`method`, `path`, `status`) and `http_request_duration_seconds` (histogram).
- `k8s/30-servicemonitor.yaml` makes Prometheus scrape every pod of the Services labeled
  `app.kubernetes.io/part-of: vitrine`.
- The monitoring stack (Prometheus, Grafana, Alertmanager) is installed by Argo CD from
  `argocd/monitoring.yaml` (chart `kube-prometheus-stack`). The Grafana admin password lives
  in the `grafana-admin` Secret, created by hand and never stored in Git.

### SLOs

| SLO | SLI | Objective (30 days) |
| --- | --- | --- |
| `orders-availability` | `POST /checkout` without a 5xx response | 99.9% |
| `orders-latency` | `POST /checkout` answered in 500 ms or less | 99% |

`slo/checkout.yaml` is the Sloth source. The rules in `k8s/32-checkout-slo-rules.yaml` are
generated from it; do not edit them by hand:

    docker run --rm --user "$(id -u):$(id -g)" -v "$PWD":/work -w /work \
      ghcr.io/slok/sloth:v0.16.0 generate -i slo/checkout.yaml -o k8s/32-checkout-slo-rules.yaml

Alerts: page (`severity: critical`) on fast burns (1h/5m, 6h/30m) and ticket
(`severity: warning`) on slow burns (1d/2h, 3d/6h).

### Open the UIs

    kubectl --context kind-estudo -n monitoring port-forward svc/monitoring-grafana 3000:80
    # http://localhost:3000, user admin, password in the grafana-admin Secret
    kubectl --context kind-estudo -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090
    # http://localhost:9090

The Sloth SLO dashboard (grafana.com ID 14348) was imported by hand and is lost when the
Grafana pod restarts; provisioning it from Git is a follow-up.
