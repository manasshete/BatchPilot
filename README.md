# BatchPilot

**An operations scheduling workspace that helps teams recover when a resource becomes unavailable.**

[Open BatchPilot](https://main.d1nt6u63vh4zft.amplifyapp.com/) · [Try the interactive demo](https://main.d1nt6u63vh4zft.amplifyapp.com/#demo) · [Sign in](https://main.d1nt6u63vh4zft.amplifyapp.com/login/)

BatchPilot is an installable web application for teams that schedule work around shared resources. A bakery can plan batches across ovens, a kirana store can schedule packing stations, and a clinic can coordinate rooms and administrative tasks. When a resource goes offline, BatchPilot identifies affected work and produces a replacement schedule for a person to review and approve.

## Contents

- [The problem](#the-problem)
- [How BatchPilot helps](#how-batchpilot-helps)
- [Interactive demo](#interactive-demo)
- [Product features](#product-features)
- [Recovery agent](#recovery-agent)
- [AWS architecture](#aws-architecture)
- [Technology stack](#technology-stack)
- [Getting started](#getting-started)
- [AWS deployment](#aws-deployment)
- [Configuration](#configuration)
- [API overview](#api-overview)
- [Testing](#testing)
- [Project structure](#project-structure)
- [Current scope](#current-scope)

## The problem

Small teams often manage orders, equipment, deadlines, and staff coordination using separate spreadsheets, messages, and memory. When an oven fails, a packing station becomes unavailable, or a room closes for maintenance, someone must work out which commitments are affected and where the work can move.

That decision requires more than a list of orders. The team needs to account for resource availability, duration, capacity, deadlines, and existing bookings. Manual replanning can take time and can lead to overlapping assignments or missed commitments.

## How BatchPilot helps

BatchPilot brings scheduling and disruption recovery into one workspace.

1. **Configure the workspace.** Choose a bakery, kirana store, clinic operations, or custom starting point. Set working hours, resource names, job types, durations, and units per slot.
2. **Check and confirm work.** Enter a reference, job type, quantity, and deadline. BatchPilot checks availability before confirming the booking.
3. **Report an outage.** Choose the unavailable resource and the time it is expected to return.
4. **Review recovery.** A recovery workflow inspects the affected bookings and calculates a replacement plan, together with impact metrics.
5. **Apply the plan.** A workspace user reviews the proposal and explicitly applies it.

The clinic example covers operations such as room preparation, supply checks, and equipment setup. It is intended for administrative scheduling.

## Interactive demo

The landing page includes three sample scenarios that can be explored without creating an account.

| Scenario | Disruption | Example work |
| --- | --- | --- |
| Bakery | An oven becomes unavailable | Cupcake, cookie, and cake batches |
| Kirana store | A packing station goes offline | Grocery orders, bulk orders, and restocking |
| Clinic | An operations room closes for maintenance | Equipment setup, supply checks, and room preparation |

The walkthrough moves through outage reporting, impact inspection, slot comparison, proposal review, and approval. It is a client-side simulation using sample data and a simplified scheduling routine. It illustrates the recovery workflow without invoking the live agent or modifying a workspace.

[Open the demo](https://main.d1nt6u63vh4zft.amplifyapp.com/#demo)

## Product features

### Workspaces and accounts

- Email-based signup and sign-in through Amazon Cognito managed login.
- Email verification and password reset through Cognito.
- A personal workspace with configurable hours, resources, and job types.
- Bakery, kirana store, clinic operations, and custom workspace templates.
- Separate workspace data and membership checks on authenticated API requests.

### Scheduling and orders

- Preview whether a job can fit before confirming it.
- Divide a larger quantity into batches according to configured capacity.
- Keep confirmed bookings in place when checking a new order.
- Require a fresh availability check if the schedule changes.
- View confirmed work in an order table and resource timeline.

### Recovery and team collaboration

- Report a resource outage and create an asynchronous recovery job.
- View affected work, proposed bookings, lateness, and moved batches.
- Compare the proposal with the active schedule and apply it after review.
- Invite teammates to a workspace using an email-bound invitation.
- Switch between a personal workspace and joined team workspaces.

Workspace owners create invitations. When an SES sender is configured, BatchPilot can send invitation emails. Otherwise, the owner receives a shareable invitation link. Invitations expire after seven days and must be accepted by a verified account matching the invited email.

### Progressive web app

BatchPilot uses a web app manifest, icons, and a service worker so users can install the application. The cached app shell can load after a previous visit. Workspace data and changes require a network connection.

## Recovery agent

The recovery workflow combines a Strands agent with a constraint solver.

```mermaid
sequenceDiagram
    actor User
    participant API as API Gateway and API Lambda
    participant DB as DynamoDB
    participant Worker as Recovery Lambda
    participant Agent as Strands agent and Bedrock
    participant Solver as OR-Tools scheduler

    User->>API: Report unavailable resource
    API->>DB: Save outage and pending recovery job
    DB->>Worker: DynamoDB Streams event
    Worker->>Agent: Start recovery workflow
    Agent->>Solver: Inspect impact and calculate schedule
    Solver-->>Agent: Plan and impact metrics
    Worker->>DB: Save proposal
    User->>API: Review and approve proposal
    API->>DB: Apply plan if still current
```

The agent has two tools.

- `inspect_outage` returns outage timing, resource count, and the number of affected orders.
- `solve_schedule` invokes the scheduling logic and returns solver status and impact metrics.

OR-Tools CP-SAT constructs the schedule using workspace resources, job durations, capacities, outages, and deadlines. The recovery result includes a proposed plan, affected orders, late counts, total minutes late, moved batches, and a run trace. The application checks the workspace revision before saving or applying a proposal so an outdated proposal cannot overwrite a newer schedule.

The live AWS configuration is designed to use Amazon Bedrock through Strands. If model access fails or the agent does not complete its required scheduling call, BatchPilot records a **Solver fallback** and uses the deterministic scheduler. Check **Run details** in the Recovery page to see which path ran. Bedrock model invocation was unavailable during the most recent live verification, so live recovery was verified using this fallback.

Customer names and full order records are not sent in the agent's tool responses. The solver processes the workspace schedule in the application.

## AWS architecture

The deployed application uses AWS services across the request, storage, authentication, and recovery paths.

| AWS service | Role in BatchPilot |
| --- | --- |
| **AWS Amplify Hosting** | Hosts the statically exported Next.js PWA and serves the public website. |
| **Amazon Cognito** | Manages user signup, email verification, sign-in, password reset, and the hosted authentication pages. |
| **Amazon API Gateway HTTP API** | Exposes the application API, validates Cognito tokens, and handles cross-origin requests. |
| **AWS Lambda** | Runs the FastAPI application and a separate recovery worker. |
| **Amazon DynamoDB** | Stores workspace state, invitations, memberships, and recovery job state. Conditional writes protect against conflicting updates. |
| **DynamoDB Streams** | Triggers the recovery worker when a workspace receives a pending recovery job. |
| **Amazon Bedrock** | Provides the configured model for the Strands recovery agent when access is available. |
| **Amazon SES** | Optionally sends team invitations from a verified sender after SES production access is configured. |
| **Amazon S3** | Stores the Lambda deployment artifact in a private bucket. |
| **AWS CloudFormation and AWS SAM** | Define the API, functions, user pool, table, stream integration, and permissions. |
| **Amazon CloudWatch** | Receives Lambda execution logs for troubleshooting. |

The current deployment is in **Asia Pacific (Sydney), `ap-southeast-2`**. The website is published at [BatchPilot](https://main.d1nt6u63vh4zft.amplifyapp.com/).

The deployment script configures Amazon Nova Lite as its default Bedrock model. Model availability, permissions, and account access determine whether the agent can invoke it.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js, React, TypeScript, CSS, Lucide icons |
| Backend API | Python, FastAPI, Pydantic, Mangum |
| Agent orchestration | Strands Agents |
| Model on AWS | Amazon Bedrock, with Amazon Nova Lite configured by the deployment script |
| Scheduling | Google OR-Tools CP-SAT |
| Cloud data | Amazon DynamoDB and DynamoDB Streams |
| Local data | SQLite |
| Authentication | Amazon Cognito and OAuth authorization code flow with PKCE |
| Infrastructure | AWS SAM and CloudFormation |
| Hosting | AWS Amplify Hosting |
| Packaging and tooling | Node.js, npm, Python, uv, AWS CLI |

The repository also contains optional local-model and direct Claude integrations, plus an earlier hosted implementation. The AWS deployment path uses Cognito, DynamoDB, Lambda, and Bedrock as described above.

## Getting started

### Prerequisites

- Node.js 20.9 or newer and npm.
- Python 3.13.
- `uv` for the Python environment and Lambda packaging.
- AWS CLI credentials with appropriate permissions for AWS deployment or a live Bedrock test.

### Run the local application

The following commands use PowerShell. Run the backend and frontend in separate terminals from the repository root.

**Backend**

```powershell
uv venv --python 3.13
uv pip install -r backend/requirements.txt
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**Frontend**

```powershell
npm.cmd ci
npm.cmd run dev
```

Open [http://localhost:3000](http://localhost:3000). The local API uses SQLite and starts with sample bakery data by default. Set `BATCHPILOT_DB` before starting the API to select a different SQLite file.

To try recovery locally, open the workspace, report an oven unavailable, inspect the proposed plan, and apply it. The local sample workspace has a reset control.

### Use Bedrock locally

Set a profile with permission to invoke an available tool-capable model.

```powershell
$env:AWS_PROFILE = 'batchpilot'
$env:BATCHPILOT_BEDROCK_REGION = 'ap-southeast-2'
$env:BATCHPILOT_BEDROCK_MODEL_ID = 'amazon.nova-lite-v1:0'
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Run the Bedrock smoke check with the corresponding profile and Region.

```powershell
.venv\Scripts\python.exe -m scripts.smoke_bedrock --profile batchpilot --region ap-southeast-2
```

This check requires the live model to run the scheduling tool and fails when recovery falls back to the solver.

## AWS deployment

### Prepare AWS access

Authenticate an AWS CLI profile with permissions to provision and update the application resources. Confirm the intended account and Region before deployment.

```powershell
aws login --profile batchpilot --region ap-southeast-2
aws sts get-caller-identity --profile batchpilot --region ap-southeast-2
```

Choose a Region and Bedrock model available to the account. Cognito uses its managed email configuration by default. Automatic team invitation emails require an SES sender verified in the deployment Region and SES production access.

### Package and deploy

The included packaging script builds a Lambda ZIP with Linux x86_64 dependencies and creates a ZIP-compatible SAM template.

```powershell
.venv\Scripts\python.exe -m scripts.package_lambda
.venv\Scripts\python.exe -m scripts.deploy_aws --profile batchpilot --region ap-southeast-2
```

The deployment script uploads the artifact to S3, creates or updates the CloudFormation stack, builds the frontend with the stack outputs, and publishes it to Amplify. It prints the resulting site and API details.

To configure automatic invitation emails, supply a verified sender after SES production access is available.

```powershell
.venv\Scripts\python.exe -m scripts.deploy_aws --profile batchpilot --region ap-southeast-2 --ses-sender 'batchpilot@example.com'
```

For a frontend-only release to the existing deployment:

```powershell
.venv\Scripts\python.exe -m scripts.deploy_aws --profile batchpilot --region ap-southeast-2 --frontend-only
```

The Cognito managed-login theme can be applied to the deployed stack with:

```powershell
.venv\Scripts\python.exe -m scripts.brand_cognito --profile batchpilot --region ap-southeast-2
```

The DynamoDB table and Cognito user pool have retention policies in the template. A new deployment creates its own accounts and workspace data. Moving existing data between deployments requires a separate migration.

## Configuration

Frontend values are embedded at build time.

| Variable | Purpose |
| --- | --- |
| `NEXT_PUBLIC_BATCHPILOT_API` | Base URL of the FastAPI or API Gateway backend. |
| `NEXT_PUBLIC_COGNITO_DOMAIN` | Cognito managed-login domain. |
| `NEXT_PUBLIC_COGNITO_CLIENT_ID` | Cognito application client ID. |

The AWS deployment script obtains these frontend values from CloudFormation outputs. `.env.example` contains local placeholders.

| Backend variable | Purpose |
| --- | --- |
| `BATCHPILOT_TABLE` | DynamoDB table name used by the AWS functions. |
| `BATCHPILOT_DB` | Path to the local SQLite database. |
| `BATCHPILOT_SEED_DEMO` | Controls local or legacy seed data. The AWS deployment sets this to `false`. |
| `BATCHPILOT_ORIGINS` | Allowed frontend origins for the API. |
| `BATCHPILOT_BEDROCK_MODEL_ID` | Bedrock model or inference profile used by recovery. |
| `BATCHPILOT_BEDROCK_REGION` | Region for Bedrock inference. |
| `BATCHPILOT_FRONTEND_ORIGIN` | Website origin used in team invitation links. |
| `BATCHPILOT_SES_SENDER` | Optional verified sender address for invitation emails. |

Keep credentials and API keys in the deployment environment or an appropriate secret store. Do not commit them to Git.

## API overview

The AWS API requires a Cognito-authenticated request. Workspace selection is checked against the user's personal workspace and accepted memberships.

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/workspace/access` | Read workspace access and onboarding status. |
| `GET` | `/workspace/templates` | List available workspace presets. |
| `POST` | `/workspace/setup` | Configure a personal workspace. |
| `GET` | `/today` | Read the active schedule, outages, and recovery job. |
| `POST` | `/orders/preview` | Check availability for a proposed job. |
| `POST` | `/orders` | Confirm a feasible job against the current revision. |
| `POST` | `/events` | Report an outage and create a recovery job. |
| `POST` | `/proposals/{job_id}/apply` | Apply a current recovery proposal. |
| `POST` | `/team/invitations` | Create an owner-issued invitation. |
| `POST` | `/team/accept` | Accept an invitation for the verified account. |

## Testing

Run these from the repository root after installing dependencies.

```powershell
npm.cmd run typecheck
.venv\Scripts\python.exe -m scripts.smoke_aws_workspaces
```

The workspace smoke check exercises verified identity claims, workspace isolation, invitations, member permissions, and recovery stream routing with a DynamoDB test double. The Bedrock smoke check described above requires real AWS model access.

For a deployment, also verify signup and password-reset delivery with a real inbox, invitation delivery or link sharing, order confirmation, outage reporting, proposal review, and approval. The browser demo uses its own synthetic scenarios.

## Project structure

```text
app/                         Next.js pages, workspace UI, and interactive landing demo
  workspace/                 Overview, orders, schedule, recovery, team, and settings
backend/
  aws_entry.py               Lambda handlers and stream event routing
  aws_workspaces.py          Cognito-backed workspace and invitation endpoints
  main.py                    Scheduling and recovery API routes
  planner.py                 Capacity checks and OR-Tools scheduling
  recovery.py                Strands tools, model invocation, and fallback
  store.py                   DynamoDB, SQLite, and legacy hosted storage
  workspaces.py              Workspace configuration and presets
public/                      PWA icons and service worker
scripts/                     Packaging, deployment, branding, and smoke checks
template.yaml                AWS SAM and CloudFormation resources
```

## Current scope

- Schedules operate within a single configured daily working window and support up to 24 batches per shift.
- Outages and jobs are entered by users. Live equipment feeds, inventory integrations, and multi-day scheduling are outside the current implementation.
- The Clinic template is for administrative operations. Avoid entering patient information.
- Team invitation emails depend on SES configuration. Shareable links are available when an SES sender is absent.
- A recovery proposal requires user approval. Bedrock availability can affect whether the run uses the agent or the solver fallback.
- The landing-page demo is a sample simulation. Workspace recovery uses the backend workflow.
