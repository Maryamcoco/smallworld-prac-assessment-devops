# smallworld-prac-assessment-devops

Containerized Django REST Framework API with asynchronous Celery and Redis processing, automated tests, a GitHub Actions CI/CD pipeline, and a 3-tier AWS Terraform baseline built for SmallClosedWorld International Limited DevOps & Cybersecurity Engineer practical assessment.

## Folder Structure

```text
smallworld-prac-assessment-devops/
├── .github/
│   └── workflows/
│       └── ci.yml                 # CI tests, Docker build, and production approval gate
├── api/
│   ├── core/
│   │   ├── __init__.py            # Django core package marker
│   │   ├── celery.py              # Celery app configuration
│   │   ├── settings.py            # Django & DRF settings (env-driven)
│   │   ├── urls.py                # Root URL routing
│   │   └── wsgi.py                # Gunicorn WSGI entry point
│   ├── processor/
│   │   ├── migrations/
│   │   │   ├── __init__.py        # Migrations package marker
│   │   │   └── 0001_initial.py    # Initial ProcessingTask migration
│   │   ├── __init__.py            # Processor app package marker
│   │   ├── models.py              # ProcessingTask model (owner + status)
│   │   ├── serializers.py         # Request/response validation
│   │   ├── tasks.py               # Celery task for simulated processing
│   │   ├── tests.py               # Automated tests using mary and tope
│   │   ├── urls.py                # /api/process/ and /api/status/<task_id>/
│   │   └── views.py               # Auth-protected API views with ownership checks
│   ├── tests/
│   │   └── __init__.py            # Tests package marker
│   ├── __init__.py                # API package marker
│   ├── Dockerfile                 # Python 3.12 slim image running as non-root user
│   ├── manage.py                  # Django management entry point
│   └── requirements.txt           # Python dependencies
├── infra/
│   └── terraform/
│       ├── main.tf                # 3-tier VPC, subnets, SGs, Secrets Manager, IAM
│       ├── outputs.tf             # Key resource IDs and ARNs
│       └── variables.tf           # Region, CIDR, AZs, and optional NAT toggle
├── .env.example                   # Placeholder environment variables
├── .gitignore                     # Git ignore rules (.env, SQLite, caches, .terraform)
├── docker-compose.yml             # Runs web, worker, and redis as separate services
└── README.md                      # Project documentation
```

## Architecture Overview

This service separates synchronous API requests from background processing so the API responds immediately:

`web`: Django + Django REST Framework served by Gunicorn on port 8000. Uses DRF Token authentication and enforces task ownership (`403 Forbidden` if a user requests another user's task).

`redis`: Redis 7 Alpine acting as the Celery message broker and result backend.

`worker`: Celery worker that consumes queued tasks and updates task status from PENDING to COMPLETED.

Database: SQLite for local verification only. In AWS production, replace SQLite with Amazon RDS (PostgreSQL) in the isolated data tier so `web` and `worker` share durable state across tasks.

## How to Run Locally

### 1. Configure Environment Variables

Copy the example file and set local placeholder values. Do not commit .env.

```bash
cp .env.example .env
```

### 2. Start the Stack

Build and start redis, web, and worker using Docker Compose:

```bash
docker compose up -d --build
```

Apply database migrations inside the running web container:

```bash
docker compose exec web python manage.py migrate --noinput
```

### 3. Confirm Services Are Running

```bash
docker compose ps
docker compose logs --tail=10 web
docker compose logs --tail=10 worker
```

## How to Test the Service

### 1. Run Automated Tests

Execute the tests for Django which include testing invalid data, submitting tasks and restricting access between users (for both ‘mary’ and ‘tope’):

```bash
docker compose exec web python manage.py test
```

### 2. Run a Live Smoke Test

Create tokens for mary and tope:

```bash
docker compose exec -T web python manage.py shell -c "
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
U = get_user_model()
m, _ = U.objects.get_or_create(username='mary'); m.set_password('StrongPass123!'); m.save()
to, _ = U.objects.get_or_create(username='tope'); to.set_password('StrongPass123!'); to.save()
print('MARY_TOKEN=' + Token.objects.get_or_create(user=m)[0].key)
print('TOPE_TOKEN=' + Token.objects.get_or_create(user=to)[0].key)
"
```

Submit a task as mary (returns 202 Accepted and a task_id):

```bash
curl -i -X POST [http://127.0.0.1:8000/api/process/](http://127.0.0.1:8000/api/process/) \
  -H "Authorization: Token <MARY_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"email":"synthetic@example.com","message":"Hello queue"}'
```

Check task status as mary (returns 200 OK with "status": "COMPLETED" after the worker finishes):

```bash
sleep 2
curl -s -H "Authorization: Token <MARY_TOKEN>" \
  "[http://127.0.0.1:8000/api/status/](http://127.0.0.1:8000/api/status/)<TASK_ID>/"
```

Verify ownership isolation as tope (returns 403 Forbidden):

```bash
curl -i -s -H "Authorization: Token <TOPE_TOKEN>" \
  "[http://127.0.0.1:8000/api/status/](http://127.0.0.1:8000/api/status/)<TASK_ID>/" | head -n 5
```

> **Note**: If curl blocks or does not return any data because of IPv6 then replace ‘localhost:8000’ with ‘127.0.0.1:8000’ when using Git Bash on Windows.

## AWS IaC Baseline

I have created a 3-layered AWS networking and security ‘baseline’ using Terraform. This is not used to deploy to AWS (to avoid incurring costs) but offers a pre-validated baseline template for use.

### AWS Services Chosen and Why

* **VPC + 3-Tier Subnets (2 AZs):** Separates internet-facing traffic from application workloads and data stores across two Availability Zones.
  * **Public subnets:** Host the Application Load Balancer (ALB) and Internet Gateway (`443` ingress only). Optional NAT Gateway (`enable_nat_gateway`, default `false`) provides outbound egress for private app subnets without exposing them.
  * **Private app subnets:** Host the Django API (`web`) and Celery worker (e.g., on Amazon ECS/Fargate). No public IP addresses.
  * **Isolated data subnets:** Host Redis (Amazon ElastiCache) and relational storage (Amazon RDS PostgreSQL in production). No route to the internet.
* **Security Groups (Least Privilege):**
  * `alb_sg`: Allows inbound HTTPS (`443`) from the internet.
  * `app_sg`: Allows inbound traffic on port `8000` strictly from `alb_sg`.
  * `redis_sg`: Allows inbound traffic on port `6379` strictly from `app_sg`. Redis is never exposed to the public internet.
* **AWS Secrets Manager:** Stores `DJANGO_SECRET_KEY` (and production DB/broker credentials) outside source control and container images.
* **IAM Task Role:** Grants ECS tasks read-only `secretsmanager:GetSecretValue` access strictly on the single `django-secret-key` ARN.

### Validate Terraform Locally

Run validation after providers are initialized. On a fresh clone, run `terraform -chdir=infra/terraform init -backend=false` first):

```bash
terraform -chdir=infra/terraform validate
```

For a real AWS environment (with credentials and a remote state backend configured), you would follow this with:

```bash
terraform -chdir=infra/terraform plan
terraform -chdir=infra/terraform apply
```

## CI/CD, Deployment, Verification & Rollback

### CI/CD Pipeline (`.github/workflows/ci.yml`)

On every push or pull request to `main`, GitHub Actions:

1.  Starts a Redis 7 service container with health checks.
2.  Installs Python 3.12 dependencies, runs migrations, and executes `python api/manage.py test`.
3.  Builds the Docker image tagged with the commit SHA (`smallworld-api:${{ github.sha }}`).
4.  On pushes to `main`, stops at the `deploy-approval` job tied to the `production` GitHub Environment.

### Where Deployment Is Approved

Configure **Required reviewers** under `Settings` -> `Environments` -> `production` in GitHub. A reviewer must approve the `deploy-approval` job before production deployment proceeds.

### Deploy, Verify & Roll Back

* **Deploy:** After approval, pull the immutable image digest/SHA tag, apply backward-compatible database migrations, and perform a rolling update of `web` and `worker`.
* **Verify:** Confirm container health checks pass, run the authenticated `POST /api/process/` and `GET /api/status/<task_id>/` smoke check, confirm a second user receives `403 Forbidden`, and monitor error rates and Celery worker logs.
* **Roll Back:** Re-deploy the previous known-good immutable image digest and restart `web` and `worker`. Keep schema changes backward-compatible so rolling back application code does not require destructive database rollbacks.

## Security and Incident Response

### APIs

- **API Authentication:** Both endpoints require DRF Token authentication (`Authorization: Token <token>`).
- **Task Ownership:** `GET /api/status/<task_id>/` checks that the authenticated user owns the task and returns `403 Forbidden` otherwise. Automated tests in `api/processor/tests.py` verify this behavior for `mary` and `tope`.

### Redis and AWS

- **Private Redis:** In the Terraform baseline, Redis accepts traffic on port `6379` only from `app_sg` inside isolated subnets.
- **Secrets and IAM:** `DJANGO_SECRET_KEY` belongs in AWS Secrets Manager and is read by an IAM task role scoped to that secret ARN.

### Response to Credential Incidents

- Pause all deployments and revoke or rotate the exposed deployment credential plus any secrets it could reach.
- Check AWS CloudTrail, IAM, and CI/CD run logs to map impact, then block suspicious IPs or revoke active sessions without deleting evidence.
- Preserve CloudTrail events, ALB/API access logs, Gunicorn logs, and Celery/Redis logs in read-only storage for investigation.

## SmallWorld App Observation

* **Features used:** Email OTP was used for set-up and to choose interests. Set-up went well and the email arrived quickly. Messaging also worked. Both the feed and my profile appeared simple. Posts relating to both music and football were returned - despite me not having chosen these as my interests. This appears to be a default behaviour where there is limited data (posts and users) - or perhaps a less-strict match on interests.
* **Critical areas of concern:** Email OTP and misuse. While fast email OTP provides an easy set-up process, without appropriate mechanisms to limit requests, and time-based and one-off "use once" checks, the email OTP can be exploited to carry out "dictionary attacks" to find valid OTPs and to abuse email services (potentially leading to the sender's email being blocked and preventing genuine users registering).
* **What I would check:**
  * **Authentication and OTP:** Number of OTP requests by IP and email address, and the proportion of failed/expired OTPs. Also, numbers of `429` (rate-limited) responses and re-attempts to authenticate (from both API and authentication logs).
  * **Email and processing:** Email service response times (`p95`/`p99`) and hard/soft bounce and rate-limit responses. OTP requests are put into a separate high-priority processing queue to ensure that they do not get blocked by lower priority feed and notification processing requests.
  * **Feed filtering:** Proportion of posts that match selected interests, and those returned as defaults, together with feed query response times. This will help to recognise whether a lack of posts represents a "true" initial phase (cold start) situation or if there is a problem with the feed filtering query.


## AI Usage Disclosure

I used AI (Claude and Gemini) to help draft parts of the Django code, troubleshoot and debug Docker and Windows `curl` issues, and review and format this README. I authored the overall setup, ran all migrations and automated tests, verified `mary`/`tope` task ownership, and validated the Terraform configuration locally.


### Author

Maryam Temitope Abdulrauf  
DevOps and Cloud Engineer  
GitHub: `Maryamcoco`  
Email: [abdulraufmaryam15@gmail.com](mailto:abdulraufmaryam15@gmail.com)


