# Vitrine

A small e-commerce lab for practicing DevOps end to end: Docker, Kubernetes, CI/CD,
observability, resilience and incident response.

## Services

| Service | Description |
| --- | --- |
| `checkout` | Store page; places orders by calling `payments` |
| `payments` | Simulated payment gateway, with configurable latency and failure rate |

## Run locally with Docker Compose

    docker compose up -d --build
    # open http://localhost:8002

## Run on Kubernetes (kind)

    kind load docker-image vitrine/checkout:0.1.0 vitrine/payments:0.1.0 --name estudo
    kubectl apply -f k8s/
    kubectl port-forward -n loja service/checkout 8080:80
    # open http://localhost:8080

## Repository layout

- `app/`: service code and Dockerfiles
- `k8s/`: Kubernetes manifests (namespace `loja`)
- `incidentes/`: incident reports and game days
- `compose.yaml`: local environment

## History

Moved from the `loja/` folder of
[softhubco-academy](https://github.com/Halina23/softhubco-academy), keeping the full history.
