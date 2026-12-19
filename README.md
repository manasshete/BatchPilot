<h1 align="center">
  <img src="docs/media/banner.svg" width="100%" alt="BatchPilot — Plan the work. Handle the unexpected.">
</h1>

<p align="center">
  <strong>When a room, oven, or packing station goes offline, see which jobs are at risk and approve a revised schedule.</strong>
</p>

<p align="center">
  <a href="https://main.d1nt6u63vh4zft.amplifyapp.com/#demo"><strong>Try the interactive demo</strong></a> &nbsp; · &nbsp;
  <a href="https://raw.githubusercontent.com/manasshete/BatchPilot/main/BatchPilot.mp4"><strong>Get the full video</strong></a> &nbsp; · &nbsp;
  <a href="https://main.d1nt6u63vh4zft.amplifyapp.com/signup/">Create a workspace</a> &nbsp; · &nbsp;
  <a href="https://main.d1nt6u63vh4zft.amplifyapp.com/login/">Sign in</a>
</p>

<p align="center">
  <a href="https://raw.githubusercontent.com/manasshete/BatchPilot/main/BatchPilot.mp4">
    <img src="docs/media/tour.gif" width="900" alt="Video preview of BatchPilot identifying a blocked job, comparing two rooms and applying the approved schedule. Select to open the full MP4.">
  </a>
  <br>
  <sub>Animated preview &nbsp; · &nbsp; <a href="BatchPilot.mp4">Full narrated walkthrough</a> &nbsp; · &nbsp; 2 min 02 sec &nbsp; · &nbsp; 1080p &nbsp; · &nbsp; <a href="docs/media/BatchPilot.srt">English captions</a></sub>
</p>

> [!IMPORTANT]
> The winter-camp cut is available in this repository. Upload this revised video to YouTube as public or unlisted and use that link in the submission form. An older YouTube upload does not include the updated scenario.

<details>
<summary><strong>Video chapters</strong></summary>

| Time | What to look for |
| --- | --- |
| 00:00 | Winter camp context, heater repair and the 10:00 opening deadline. |
| 00:09 | A diagnostic centre loses a room during preparation. |
| 00:27 | The workspace shows the day's commitments and the job at risk. |
| 00:39 | Report the outage, inspect the conflict, compare schedules and approve the change. |
| 01:05 | Create an account, configure a workspace, check capacity and invite a teammate. |
| 01:18 | Follow the recovery worker through Strands Agents and OR-Tools. |
| 01:30 | See how the AWS services fit together. |
| 01:37 | Verified AWS Amplify deployment and live website. |
| 01:45 | Review the outcome and scan the QR code to try it yourself. |

</details>

**Explore** &nbsp; [Winter health camp](#winter-health-camp-recovery) · [Workspace guide](#inside-a-workspace) · [Recovery agent](#recovery-agent) · [AWS architecture](#aws-architecture) · [Stack](#technology-stack)

**Build** &nbsp; [Quickstart](#getting-started) · [Deployment](#aws-deployment) · [Configuration](#configuration) · [API](#api-overview) · [Testing](#testing) · [Source map](#project-structure) · [Limits](#current-scope) · [AI assistance and credits](#ai-assistance-and-credits)

## Winter health camp recovery

A diagnostic centre is preparing a **winter health camp that opens at 10:00**. Room 1's heater needs repair, making the room unavailable until 10:15. A 30-minute equipment setup is already booked there at 09:15. Room 2 is busy with a supply check until 09:25, and Room 1 has another booking at 10:30.

The camp coordinator needs to finish preparation before opening while respecting the room outage and existing bookings. BatchPilot proposes moving equipment setup to Room 2 at 09:25, finishing at **09:55**. This is an illustrative winter scenario, with synthetic jobs and no patient records.

| Choice | Start | Finish | Result |
| --- | --- | --- | --- |
| Keep the original booking | 09:15 | 09:45 | Blocked by heater repair |
| Wait for Room 1 and its next booking to clear | 10:55 | 11:25 | 85 minutes late |
| **Use Room 2 after the supply check** | **09:25** | **09:55** | **5 minutes early** |

The manager can move one job and leave both other bookings in place. The original schedule stays active until someone approves the proposal.

**[Try this example without an account](https://main.d1nt6u63vh4zft.amplifyapp.com/#demo)** → Choose **Winter Clinic** (selected by default) → **Simulate outage** → **Find replacement slots** → **Review proposal** → **Show original** to compare → **Approve and apply**.

| Try another scenario | What goes offline | What the team needs to schedule |
| --- | --- | --- |
| Bakery | Oven | Cupcake batches, cookies and a celebration cake |
| Kirana store | Packing station | Grocery orders, a bulk order and restocking |

> [!NOTE]
> The [public demo](app/landing-demo.tsx) runs [sample scenarios](app/demo-scenarios.ts) in your browser. It makes no model calls and changes no workspace data. The signed-in workspace uses the backend recovery workflow. Clinic examples cover administrative work only. Keep patient information out of the app.

## Inside a workspace

| Area | What you can do |
| --- | --- |
| **Account and setup** | Verify your email through Amazon Cognito. Choose a bakery, kirana store, clinic or custom template. Set working hours, resource names, job durations and capacity per slot. |
| **Overview and schedule** | See upcoming work, resources in use and jobs at risk. Compare the active and proposed timelines. |
| **Orders** | Enter a reference, job type, quantity and deadline. Preview availability before confirming. Large quantities split into batches. If the schedule changes, check again before booking. |
| **Recovery** | Report a resource and its return time. Review affected jobs, moved batches, late orders and total minutes late before applying a proposal. |
| **Team** | Invite teammates and switch between personal and shared workspaces. The API checks membership on each workspace request. |

<details>
<summary><strong>Invitations, account access and offline use</strong></summary>

- Owners can invite a teammate by email. An invitation expires after seven days and requires a verified account with that address.
- With a configured Amazon SES sender, BatchPilot emails the invitation. Without a sender, the owner gets a link to share.
- Cognito handles verification and password resets. [Reset your password](https://main.d1nt6u63vh4zft.amplifyapp.com/forgot-password/).
- BatchPilot is an installable progressive web app. The service worker can load a previously cached app shell. Reading or changing workspace data requires a connection.

</details>

## Recovery agent

The [Strands agent](backend/recovery.py) coordinates the recovery. The [OR-Tools CP-SAT scheduler](backend/planner.py) assigns resources and times. **A workspace member makes the final decision.**

| Step | Responsibility |
| --- | --- |
| 1. Inspect | `inspect_outage` returns outage end times, resource count and the number of affected orders. Customer names and full order records stay out of the tool responses. |
| 2. Calculate | `solve_schedule` runs the constraint solver against the bookings, outage windows, durations and available resources. It returns the solver status and impact metrics to the agent. |
| 3. Compare | The scheduler prioritizes fewer late orders, then fewer minutes late, then fewer changes to start times and resource assignments. |
| 4. Approve | The worker saves a proposal. The API checks the job ID, status and schedule revision before applying it. A stale proposal cannot replace a newer plan. |

> [!IMPORTANT]
> **Check Recovery → Run details to see what ran.** The AWS configuration uses Amazon Nova Lite through Bedrock. If the model is unavailable or skips the scheduling tool, BatchPilot records **Solver fallback**. The last documented AWS test verified that fallback. Live Bedrock invocation remains unverified.

## AWS architecture

[Open the deployed app](https://main.d1nt6u63vh4zft.amplifyapp.com/) · Sydney region (`ap-southeast-2`) · [Infrastructure template](template.yaml) · [Lambda handlers](backend/aws_entry.py)

```mermaid
flowchart TB
    UI["Next.js PWA on AWS Amplify"] <-->|Sign in| Auth["Amazon Cognito"]
    UI -->|Request with token| Gateway["API Gateway"]
    Gateway --> API["Lambda · FastAPI"]
    API <-->|Workspace and approvals| DB[("DynamoDB")]
    DB -->|DynamoDB Streams| Worker["Recovery Lambda"]
    Worker -->|When available| Agent["Strands Agents + Amazon Bedrock"]
    Agent -->|solve_schedule| Solver["OR-Tools CP-SAT"]
    Worker -.->|Fallback| Solver
    Solver -->|Plan and metrics| Worker
    Worker -->|Save proposal| DB
    API -.->|Optional invitations| Mail["Amazon SES"]
    classDef accent fill:#cafa72,stroke:#61823a,color:#101922
    classDef secondary fill:#d9ceff,stroke:#73679b,color:#101922
    class Worker,UI accent
    class Solver secondary
```

The API records the outage and returns a pending job. DynamoDB Streams starts the worker asynchronously. The workspace reads the result through the API, so a manager can compare both schedules before applying changes.

<details>
<summary><strong>AWS service responsibilities</strong></summary>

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

</details>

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

For a local run, you only need the frontend, Python API and SQLite. Leave the model and Cognito environment variables unset to use the sample workspace and direct solver.

Clone the repository, then open two PowerShell terminals in the project directory.

```powershell
git clone https://github.com/manasshete/BatchPilot.git
cd BatchPilot
```

**Terminal 1 · Start the API**

```powershell
uv venv --python 3.13
uv pip install -r backend/requirements.txt
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 · Start the PWA**

```powershell
npm.cmd ci
npm.cmd run dev
```

Open the [local workspace](http://localhost:3000/workspace/) or [API docs](http://127.0.0.1:8000/docs). The local API uses SQLite and starts with sample bakery data by default. Set `BATCHPILOT_DB` before starting the API to select a different SQLite file.

To try recovery locally, open the workspace, report an oven unavailable, inspect the proposed plan, and apply it. The local sample workspace has a reset control.

### Verify Bedrock locally

Use a profile with access to a tool-capable model. Start the API with the following settings. Leave `ANTHROPIC_API_KEY` and `BATCHPILOT_LOCAL_MODEL_ID` unset because those providers take precedence over Bedrock.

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

> [!CAUTION]
> Deployment provisions AWS resources in the selected account and can incur charges. Check the target account, region and model access first. Local development does not require an AWS deployment.

### Prepare AWS access

Authenticate an AWS CLI profile with permissions to provision and update the application resources. Confirm the intended account and Region before deployment.

```powershell
aws login --profile batchpilot --region ap-southeast-2
aws sts get-caller-identity --profile batchpilot --region ap-southeast-2
```

Choose a Region and Bedrock model available to the account. Cognito uses its managed email configuration by default. Automatic team invitation emails require an SES sender verified in the deployment Region and SES production access.

### Package and deploy

The [packaging script](scripts/package_lambda.py) uses PyYAML to generate a ZIP-compatible SAM template and `uv` to install Linux x86_64 dependencies for Lambda.

```powershell
uv pip install pyyaml
.venv\Scripts\python.exe -m scripts.package_lambda
.venv\Scripts\python.exe -m scripts.deploy_aws --profile batchpilot --region ap-southeast-2
```

The deployment script uploads the artifact to S3, creates or updates the CloudFormation stack, builds the frontend with the stack outputs, and publishes it to Amplify. It prints the resulting site and API details.

<details>
<summary><strong>Invite emails, frontend releases and Cognito branding</strong></summary>

To configure automatic invitation emails, supply a verified sender after SES production access is available.

```powershell
.venv\Scripts\python.exe -m scripts.deploy_aws --profile batchpilot --region ap-southeast-2 --ses-sender 'batchpilot@example.com'
```

Publish only the frontend to the existing deployment with this command.

```powershell
.venv\Scripts\python.exe -m scripts.deploy_aws --profile batchpilot --region ap-southeast-2 --frontend-only
```

Apply the Cognito managed login theme to the deployed stack.

```powershell
.venv\Scripts\python.exe -m scripts.brand_cognito --profile batchpilot --region ap-southeast-2
```

</details>

The DynamoDB table and Cognito user pool have retention policies in the template. A new deployment creates its own accounts and workspace data. Moving existing data between deployments requires a separate migration.

## Configuration

Frontend values are embedded at build time. Only use public values here.

| Variable | Purpose |
| --- | --- |
| `NEXT_PUBLIC_BATCHPILOT_API` | Base URL of the FastAPI or API Gateway backend. |
| `NEXT_PUBLIC_COGNITO_DOMAIN` | Cognito managed-login domain. |
| `NEXT_PUBLIC_COGNITO_CLIENT_ID` | Cognito application client ID. |

The AWS deployment script obtains these frontend values from CloudFormation outputs. [The example environment file](.env.example) contains local placeholders.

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

The AWS API requires a Cognito token in the `Authorization: Bearer <token>` header. The [client](app/api.ts) sends `X-BatchPilot-Workspace` when a workspace is selected. Workspace selection is checked against the user's personal workspace and accepted memberships.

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
BatchPilot.mp4               Full narrated product walkthrough
docs/media/                  Animated banner, preview and English captions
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


## AI assistance and credits

**OpenAI Codex** assisted with implementation, debugging, UI refinement, test execution, AWS deployment, documentation and demo-video editing. The video reuses the team's supplied voice recordings and adds an on-screen winter-camp introduction, a verified AWS deployment record, captions, diagrams and programmatically generated background music. No voice cloning was used.

The main open-source components include Next.js and React (MIT), TypeScript and Strands Agents (Apache-2.0), Lucide (ISC, with MIT notices for Feather-derived icons), FastAPI and Mangum (MIT), OR-Tools (Apache-2.0), and Uvicorn (BSD-3-Clause). [Read the detailed credits and preserved licence texts](docs/CREDITS.md).

The AWS runtime is configured for Bedrock. The last documented live test used the solver fallback. The public winter-camp demonstration is a browser simulation, while the account and workspace screenshots use sample data.

[Submission writeup and release notes](docs/SUBMISSION.md)

---

<p align="center"><a href="https://main.d1nt6u63vh4zft.amplifyapp.com/#demo"><strong>Try a recovery scenario</strong></a> &nbsp; · &nbsp; <a href="https://github.com/manasshete/BatchPilot/issues">Report an issue</a> &nbsp; · &nbsp; <a href="#readme">Back to top ↑</a></p>
