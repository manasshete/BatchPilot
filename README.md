# BatchPilot

BatchPilot is an operations scheduling PWA for bakeries, kirana stores, clinics, and other businesses. Set up your workspace, confirm work against available capacity, and review recovery plans when a resource becomes unavailable.

## Run locally

Use Python 3.13 and Node.js 20.9 or newer. From this directory, run these commands in two PowerShell terminals.

```powershell
uv venv --python 3.13
uv pip install -r backend/requirements.txt
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

```powershell
npm.cmd install
npm.cmd run dev
```

Open [the local workspace](http://localhost:3000). Add a customer, choose a product, and check a requested pickup. A large order is split by recipe capacity. Confirmation reserves the proposed batches without moving existing bookings. A changed kitchen revision requires another check.

To demo recovery, report Oven 2 unavailable until 2 PM, compare the proposed and active plans, and apply the proposal. **Reset demo** restores the seed. The default local database is `backend/local.sqlite3`. Set `BATCHPILOT_DB` before starting the API to use an isolated database.

The service worker runs in production builds. Use `npm.cmd run build` and `python -m http.server 3000 --bind 127.0.0.1 --directory out` in place of the dev server. Open the site online once to install the app shell. Kitchen data and writes require a connection.

## Enable Strands and Bedrock locally

Set an AWS credential profile with permission to invoke a tool-capable Bedrock model, then select the model available to that profile and region. Run these in the API terminal before starting Uvicorn.

```powershell
$env:AWS_PROFILE = 'your-profile'
$env:BATCHPILOT_BEDROCK_REGION = 'us-east-1'
$env:BATCHPILOT_BEDROCK_MODEL_ID = 'your-model-or-inference-profile-id'
```

The Strands agent can inspect outage windows and call OR-Tools. Bedrock receives outage and impact information. Customer names and order notes are excluded from the model request. The server stores the solver's plan and metrics and records the tools that ran. An unavailable model or missing tool call produces a labeled solver fallback. With no model configured, the local solver handles recovery directly.

## Deploy the public PWA on AWS

The AWS production stack uses Amplify Hosting for the PWA, API Gateway and Lambda for the API, DynamoDB for workspace and team data, Cognito for signup, email verification and password reset, SES for transactional mail, and Bedrock for the recovery agent. An outage writes a pending job to the workspace. DynamoDB Streams invokes the recovery Lambda, which writes the proposal back to the same workspace for approval.

Before deploying, authenticate an AWS profile with permission to provision the stack. By default, Cognito sends verification and password-reset emails, and workspace owners share team invitation links. To enable automatic invitation emails, verify an SES sending address or domain in the deployment region, obtain SES production access, and pass `--ses-sender 'batchpilot@your-domain.example'`.

```powershell
aws login --profile batchpilot --region ap-southeast-2
aws sts get-caller-identity --profile batchpilot --region ap-southeast-2
.venv\Scripts\python.exe -m scripts.package_lambda
.venv\Scripts\python.exe -m scripts.deploy_aws --profile batchpilot --region ap-southeast-2
```

The script uploads the Lambda artifact to private S3, deploys the CloudFormation stack, and publishes the frontend at the Amplify URL it prints. The inference region defaults to the deployment region. The packaging script builds x86_64 Amazon Linux wheels on Windows with `uv`. You can also run both scripts in AWS CloudShell with Python, Node.js, and uv installed. If deploying separately with SAM, supply `FrontendOrigin`, `CognitoDomainPrefix`, `BedrockModelId`, `BedrockResourceArns`, and `SeedDemo=false`. Provide `SesSender` and `SesIdentityArn` together for automatic invitation email. Use the API and Cognito stack outputs for the corresponding `NEXT_PUBLIC_*` variables used by `scripts/deploy_aws.py`.

Use **Create account** on the published site and confirm the Cognito email code. Configure a personal workspace or accept an invitation sent to your verified address. Owners can invite a teammate from the workspace screen. Teammates can switch between their personal workspace and joined teams. Invitations expire after seven days. Use **Forgot your password?** on the AWS sign-in page to request a reset code.

Run `.venv\Scripts\python.exe -m scripts.smoke_aws_workspaces` for a local check of workspace separation, invitation acceptance, member permissions, and recovery stream routing. After publishing, use real inboxes to verify signup, reset, and invite delivery, then report an outage and check for **Strands + Bedrock** in the recovery details.

The AWS deployment provisions a new Cognito user pool and DynamoDB table. Any accounts or workspaces from another host need an explicit migration before cutover. Use the AWS Amplify URL or a custom domain you control.

## Local Strands demo without an AWS account

The local backend uses Strands with a Qwen3-1.7B model served by llama.cpp. It uses the OpenAI-compatible API format at a loopback address. No OpenAI or AWS account is used in this mode. The same recovery tools and OR-Tools planner are used by the Bedrock configuration.

The demo workstation has the [llama.cpp Vulkan runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13435) and [Qwen3-1.7B Q4_K_M weights](https://huggingface.co/bartowski/Qwen_Qwen3-1.7B-GGUF) under `%LOCALAPPDATA%\BatchPilot`. On another machine, extract the runtime into `llama-b13435` and put the GGUF file in `model`, or adjust the two paths below. Restart the model server and the API in separate PowerShell terminals.

```powershell
$runtime = Join-Path $env:LOCALAPPDATA 'BatchPilot'
$server = Join-Path $runtime 'llama-b13435\llama-server.exe'
$model = Join-Path $runtime 'model\Qwen_Qwen3-1.7B-Q4_K_M.gguf'
& $server --model $model --alias qwen3-1.7b --host 127.0.0.1 --port 8081 --ctx-size 4096 --parallel 1 --gpu-layers auto --jinja --reasoning off
```

```powershell
uv pip install -r backend/requirements-local.txt
$env:BATCHPILOT_LOCAL_MODEL_ID = 'qwen3-1.7b'
$env:BATCHPILOT_LOCAL_MODEL_URL = 'http://127.0.0.1:8081/v1'
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [the local demo](http://localhost:3000). Report **Oven 2 unavailable until 2 PM**. Open **Run details** and look for **Strands + local model** plus the two tool actions. Review the plan and then apply it. A local model error or a missed tool call is shown as **Solver fallback**.

Run `.venv\Scripts\python.exe -m scripts.smoke_local` while the model server is running. The test opens an isolated database, requires the model to call the scheduler, verifies that approval is required, and checks the stored plan for oven conflicts.

## Claude as the primary recovery model

When `ANTHROPIC_API_KEY` is configured, BatchPilot uses the Claude Messages API through Strands. The default is `claude-haiku-5-5`. Claude receives the outage window, counts, and scheduling metrics. Customer names and order records stay in BatchPilot. The scheduler computes the plan and the owner approves it. API errors are shown as **Solver fallback**.

On Windows, set the key in the current environment securely or save it as an encrypted SecureString for your Windows account. Create a [Claude Developer API key](https://platform.claude.com/keys/api-keys) if needed.

```powershell
uv pip install -r backend/requirements-local.txt
$keyDirectory = Join-Path $env:LOCALAPPDATA 'BatchPilot'
New-Item -ItemType Directory -Path $keyDirectory -Force | Out-Null
$secret = Read-Host 'Claude API key' -AsSecureString
$secret | Export-Clixml -LiteralPath (Join-Path $keyDirectory 'claude-key.xml')
.\scripts\start_claude.ps1 -Verify
```

After the test passes, replace the running API process with `.\scripts\start_claude.ps1`. The launcher also accepts `-Model` to use a different Claude model. For an organization-scoped API key, set `ANTHROPIC_WORKSPACE_ID` as required by your Claude account. Open **Run details** after the next outage to verify **Strands + Claude**.

## Hosted MVP on Vercel

Open [BatchPilot](https://batchpilot-mvp-53196d.vercel.app/) and choose **Create account**. Register with an email and password, then choose Bakery, Kirana store, Clinic operations, or Start from scratch. Each account starts with an empty workspace where you configure working hours, resources, and job types. The clinic template is for administrative scheduling only.

The hosted version uses secure account cookies and private Vercel Blob storage. Signup and sign-in are rate limited. Email verification, password reset, and team invitations are pending.

To rebuild deployment files, run `.venv\Scripts\python.exe -m scripts.package_hosted`. The staging directory is `%LOCALAPPDATA%\BatchPilot\vercel-mvp`. Deploy from that linked Vercel directory with `vercel deploy --prod`. Keep the Blob and Anthropic credentials in the project environment. A configured `ANTHROPIC_API_KEY` selects Claude. The hosted app uses the deterministic scheduler while the key is absent.

Run `.venv\Scripts\python.exe -m scripts.smoke_hosted https://batchpilot-mvp-53196d.vercel.app --provider claude` to check signup, the retired shared-login route, order intake, recovery, approval, sign-out, and returning sign-in. This test creates two isolated verification workspaces.

## Self-serve workspace preview

On the development machine the isolated preview is served at `http://127.0.0.1:8765/`. The preview stores its frontend and SQLite data in `%LOCALAPPDATA%\BatchPilot\workspace-preview`. From the project directory, restart it in PowerShell:

```powershell
$preview = Join-Path $env:LOCALAPPDATA 'BatchPilot\workspace-preview'
$env:BATCHPILOT_STATIC_DIR = Join-Path $preview 'web'
$env:BATCHPILOT_DB = Join-Path $preview 'workspaces.sqlite3'
$env:BATCHPILOT_LOOPBACK_HTTP = 'true'
.venv\Scripts\python.exe -m uvicorn backend.hosted:app --host 127.0.0.1 --port 8765
```

Use `.venv\Scripts\python.exe -m scripts.smoke_workspaces` to test registration, two separate workspaces, recovery, session revocation, rate limits, and the retired shared login with an isolated database.
