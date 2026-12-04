# ☁️ Cloud Music Subscription App

[![CI](https://github.com/TaniyaD2002/cloud-music-subscription-app/actions/workflows/ci.yml/badge.svg)](https://github.com/TaniyaD2002/cloud-music-subscription-app/actions/workflows/ci.yml)

A serverless-meets-containerised music subscription platform built on AWS, demonstrating three parallel backend deployment strategies (EC2, ECS/Fargate, and Lambda) hitting a shared DynamoDB data layer.

## 🏗️ Architecture

The same Flask application logic is deployed **three different ways** to compare deployment models:

| Backend | Compute Model | Notes |
|---|---|---|
| **EC2** | Traditional VM | `t2.micro`, Amazon Linux 2023, Flask served directly |
| **ECS (Fargate)** | Serverless containers | Docker image via ECR, 0.25 vCPU / 0.5 GB RAM |
| **Lambda** | Function-as-a-Service | Python 3.12, API Gateway (REST, proxy integration) |

All three share:
- **Amazon S3** — static frontend hosting + album art storage
- **Amazon DynamoDB** — `login`, `music`, and `subscriptions` tables
- **IAM** — least-privilege execution roles

```
┌─────────────┐      ┌──────────────────────────────┐      ┌──────────────┐
│   S3        │─────▶│  Flask API (3 deployments)    │─────▶│  DynamoDB    │
│  (frontend) │      │  EC2 │ ECS Fargate │ Lambda    │      │  3 tables    │
└─────────────┘      └──────────────────────────────┘      └──────────────┘
```

## 📸 Screenshots

**DynamoDB Tables**
![DynamoDB Tables](screenshots/dynamodb-tables.png)

**EC2 Instance Running**
![EC2 Instance](screenshots/ec2-instance.png)

**ECS Fargate Cluster**
![ECS Cluster](screenshots/ecs-cluster.png)

**Lambda Function**
![Lambda Function](screenshots/lambda-function.png)

**API Gateway**
![API Gateway](screenshots/api-gateway.png)

## 🔁 DevOps Upgrade: IaC, CI/CD, Tests, Security

After the assignment, I rebuilt the delivery side of the project the way a production team would:

| Area | What I added |
|---|---|
| **Infrastructure as Code** | `infra/`: an **AWS CDK (TypeScript)** stack that defines the 3 DynamoDB tables (with GSI + LSI), a private encrypted S3 bucket, the Python Lambda, and the API Gateway routes. The setup that scripts 01–05 did by hand is now one command: `cdk deploy`. |
| **CI pipeline** | `.github/workflows/ci.yml`: on every push it runs Ruff (lint + security rules), **pytest with DynamoDB/S3 mocked by moto**, a **Docker build + smoke test** of the container app, and **CDK unit tests + `cdk synth`**. |
| **CD pipeline** | `.github/workflows/deploy.yml`: a manual deploy/destroy workflow using **GitHub OIDC → IAM role**, so no long-lived AWS keys are stored in GitHub. |
| **Automated tests** | 21 Python tests (routing, auth, GSI queries, subscriptions, error handling) + 6 infrastructure tests, including one that **fails the build if any IAM policy uses a `*` wildcard**. |
| **Security fixes** | Passwords are now **salted PBKDF2-SHA256 hashes** instead of plain text; the container runs as a **non-root user**; table names come from environment variables; the S3 bucket blocks public access and enforces TLS. |
| **Bugs fixed** | `flask-cors` was missing from `requirements.txt` (the container would crash on start); bare `except:` blocks hid errors; malformed JSON and missing fields now return `400` instead of crashing. |

**Run the checks locally**

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
ruff check . && pytest -q

cd infra && npm ci && npm test && npx cdk synth
```

**Deploy to your own AWS account** (creates small, pay-per-use resources; run `npm run destroy` afterwards)

```bash
cd infra
npx cdk bootstrap      # once per account/region
npm run deploy         # prints ApiUrl - paste it into API_BASE in frontend/index.html
```

> The container now listens on port **8080** (non-root users can't bind to port 80). Map it in your ECS task definition or `docker run -p 80:8080`.

## 🗄️ Data Model

**`music`** — partition key `title`, sort key `artist_album` (composite `artist#album`)
- GSI `artist-year-index` (PK: `artist`, SK: `year`) — query an artist's catalogue by year
- LSI `title-year-index` — query a title's releases by year
- 137 songs loaded, including 5 handled title-collision edge cases

**`login`** — partition key `email`, seeded demo accounts

**`subscriptions`** — partition key `email`, sort key `title_artist_album`

## ⚙️ Tech Stack

- **Backend:** Python, Flask, Flask-CORS
- **Compute:** EC2, ECS Fargate (Docker/ECR), Lambda
- **API:** Amazon API Gateway (REST, Lambda proxy integration)
- **Storage:** Amazon S3, DynamoDB
- **IaC:** AWS CDK (TypeScript); original Python seed scripts kept for reference
- **CI/CD:** GitHub Actions (lint, tests, Docker build, CDK synth; OIDC deploy)
- **Testing:** pytest + moto, Jest + CDK assertions

## 🧩 Key Engineering Challenges Solved

- **CORS with custom headers** — a custom `x-user-email` header was blocked by CORS preflight; resolved by moving identity into the request body/params instead.
- **Special characters breaking client state** — song titles with special characters broke a naive DOM-lookup pattern for the subscribe button; solved with a JS object (`songStore`) keyed by song ID instead of raw title strings.
- **Composite sort keys for collision handling** — 5 songs shared titles across different artists/albums; the `artist_album` composite sort key resolved the collisions without denormalising the table.
- **Lambda proxy integration misconfiguration** — a disabled proxy integration silently broke authentication; re-enabling it fixed login.
- **Container build/runtime debugging** — resolved Dockerfile `COPY` path issues and a missing ECS service-linked role (`aws iam create-service-linked-role`).

## 📁 Repository Structure

```
.
├── 01_create_login_table.py … 05_create_subscriptions_table.py   # original setup scripts
├── 2026a2_songs.json
├── ec2_app/
│   ├── app.py            # Flask backend (shared by EC2 & ECS)
│   ├── security.py       # password hashing
│   ├── Dockerfile
│   └── requirements.txt
├── lambda/
│   ├── handler.py        # Lambda entry point
│   └── security.py
├── frontend/             # index.html (Lambda), index_ec2.html, index_ecs.html
├── infra/                # AWS CDK app (TypeScript) + infrastructure tests
├── tests/                # pytest suite (moto-mocked AWS)
└── .github/workflows/    # ci.yml, deploy.yml
```

## 🚀 Running It Yourself

This was built against an AWS Academy Learner Lab sandbox, so live endpoints aren't published here. To stand it up in your own AWS account:

**Recommended:** use the CDK stack, see *DevOps Upgrade* above. The manual route from the original assignment:

1. Create the DynamoDB tables using the `01`–`05` scripts in the repo root.
2. Deploy `ec2_app/app.py` to an EC2 instance (or build the Docker image from `ec2_app/Dockerfile` and push to ECR for ECS/Fargate).
3. Deploy `lambda/handler.py` behind an API Gateway REST API with Lambda proxy integration enabled.
4. Update the API base URL in the relevant `frontend/index*.html` file and host it on S3 (static website hosting).

Set your own AWS credentials via the AWS CLI (`aws configure`) — never commit credentials to this repo.


## 📄 License

MIT — feel free to reference for learning purposes.
