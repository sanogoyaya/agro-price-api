# Agro-Price API — DevOps Project (Group 1)

A small REST API (Python/Flask) that gives agricultural product prices across Cameroonian markets, delivered through an automated DevOps pipeline: unit tests in CI, automatic Docker image versioning in CD, and deployment on Kubernetes with scaling.

## The problem

Prices for maize, cassava, plantain or tomato vary a lot between markets (Douala, Yaoundé, Bafoussam). Farmers and traders have no simple place to check or calculate them. The Agro-Price API lets them look up prices per market and calculate the cost of a purchase (quantity, transport, margin).

Prices in `app/data.py` are sample values for the demo, not real market data.

## Pipeline

```
git push ──► CI (GitHub Actions)          ──► CD (GitHub Actions)              ──► Kubernetes (Minikube)
             pytest: 15 unit tests             docker build + push                  Deployment (2+ replicas)
             fail = stop, no image             tags: 1.0.N, sha-xxxxxxx, latest     NodePort Service, scaling
```

- **CI** (`.github/workflows/ci.yml`): runs the unit tests on every push and pull request.
- **CD** (`.github/workflows/cd.yml`): starts only when CI succeeds on a push to `main`. Builds the Docker image and pushes it to Docker Hub with automatic tags:
  - `1.0.N` — N = CD run number (increases by 1 at each build)
  - `sha-xxxxxxx` — first 7 characters of the commit
  - `latest`
- **Kubernetes** (`k8s/`): Deployment with 2 replicas, health probes on `/health`, NodePort Service on port 30080, optional HorizontalPodAutoscaler.

Docker Hub image: `sanogoceo/agro-price-api`

## API endpoints

| Endpoint | Method | Description |
| --- | --- | --- |
| `/health` | GET | Health check: `{"status": "ok"}` |
| `/info` | GET | Running version and pod name |
| `/products` | GET | List of products |
| `/prices/<product>` | GET | Prices per market + average (FCFA/kg) |
| `/calculate` | POST | Total cost from product, market, quantity_kg, transport_cost, margin_percent |

Example:

```bash
curl -X POST http://localhost:5000/calculate -H "Content-Type: application/json" \
  -d '{"product":"maize","market":"Douala","quantity_kg":10,"transport_cost":500,"margin_percent":10}'
# {"market":"Douala","product":"maize","total_fcfa":4400}
```

## Run locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -v            # 15 passed
python -m app.main             # http://localhost:5000
```

With Docker:

```bash
docker build --build-arg APP_VERSION=local -t agro-price-api:local .
docker run --rm -p 5000:5000 agro-price-api:local
```

## Deploy on Kubernetes (Minikube)

```bash
minikube start --driver=docker
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl get pods                                   # 2 pods Running
minikube service agro-price-api --url

# scaling
kubectl scale deployment agro-price-api --replicas=4

# deploy a new version built by CD
kubectl set image deployment/agro-price-api agro-price-api=sanogoceo/agro-price-api:<tag>
kubectl rollout status deployment/agro-price-api

# roll back
kubectl rollout undo deployment/agro-price-api
```

## Project structure

```
app/            Flask app (main.py), price logic (pricing.py), sample data (data.py)
tests/          Unit tests (pricing + API)
k8s/            Deployment, Service, optional HPA
.github/        CI and CD workflows
Dockerfile      Container image (gunicorn, non-root user)
```

## Team

| Member | Role | Responsibilities |
| --- | --- | --- |
| Member A | App + CI | Flask API, price logic, unit tests, CI workflow |
| Member B — Sanogo Yaya | Docker + CD + Kubernetes | Dockerfile, CD with automatic tags, Kubernetes manifests, deployment and scaling |

Note: because Member A's laptop broke during the project, Member A's code was committed by Sanogo Yaya with `<her full name>` as co-author (see `Co-authored-by` on those commits). She reviewed and approved every pull request.
