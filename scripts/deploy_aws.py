"""Deploy the prepared BatchPilot ZIP and publish its static PWA."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / ".aws-sam" / "zip"
BRANCH = "main"
MODEL = "amazon.nova-lite-v1:0"


def aws_executable():
    on_path = shutil.which("aws")
    if on_path:
        return on_path
    path = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Amazon/AWSCLIV2/aws.exe"
    if path.is_file():
        return str(path)
    raise SystemExit("AWS CLI v2 was not found.")


def publish_frontend(outputs, aws, app_id):
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        raise SystemExit("npm was not found.")
    keys = {
        "NEXT_PUBLIC_BATCHPILOT_API": "ApiUrl",
        "NEXT_PUBLIC_COGNITO_DOMAIN": "CognitoDomain",
        "NEXT_PUBLIC_COGNITO_CLIENT_ID": "CognitoClientId",
    }
    with tempfile.TemporaryDirectory(prefix="batchpilot-web-") as directory:
        work = Path(directory)
        for file in ("package.json", "package-lock.json", "tsconfig.json", "next.config.ts"):
            shutil.copy2(ROOT / file, work / file)
        for name in ("app", "public"):
            shutil.copytree(ROOT / name, work / name)
        env = dict(os.environ, **{name: outputs[key] for name, key in keys.items()})
        subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=work, env=env, check=True)
        subprocess.run([npm, "run", "build"], cwd=work, env=env, check=True)
        archive_path = work / "frontend.zip"
        export = work / "out"
        with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
            for file in export.rglob("*"):
                if file.is_file():
                    archive.write(file, file.relative_to(export).as_posix())
        deployment = aws("amplify", "create-deployment", "--app-id", app_id, "--branch-name", BRANCH)
        upload = Request(deployment["zipUploadUrl"], data=archive_path.read_bytes(), method="PUT")
        try:
            with urlopen(upload, timeout=120):
                pass
        except HTTPError as error:
            raise SystemExit(f"Amplify ZIP upload failed with HTTP {error.code}.") from None
        job = deployment["jobId"]
        aws("amplify", "start-deployment", "--app-id", app_id, "--branch-name", BRANCH, "--job-id", job)
        for _ in range(80):
            status = aws("amplify", "get-job", "--app-id", app_id, "--branch-name", BRANCH,
                         "--job-id", job)["job"]["summary"]["status"]
            if status == "SUCCEED":
                return
            if status in ("FAILED", "CANCELLED"):
                raise SystemExit(f"Amplify job {job} finished with {status}.")
            time.sleep(5)
        raise SystemExit(f"Amplify job {job} is still running. Check the Amplify console.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default=os.environ.get("AWS_PROFILE"))
    parser.add_argument("--stack", default="batchpilot")
    parser.add_argument("--region", default="ap-southeast-2", help="Region assigned to the AWS project.")
    parser.add_argument("--frontend-only", action="store_true", help="Rebuild and publish to the existing Amplify site.")
    parser.add_argument("--bedrock-region", help="Region for Nova Lite inference. Defaults to the deployment region.")
    parser.add_argument("--ses-sender", default=os.environ.get("BATCHPILOT_SES_SENDER"),
                        help="From address covered by a verified SES identity in the deployment region.")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,37}[a-z0-9]", args.stack):
        parser.error("--stack must have 2–39 lowercase letters, digits, or hyphens.")
    executable = aws_executable()
    archive = BUILD / "batchpilot-lambda.zip"
    template = BUILD / "template.yaml"
    if not args.frontend_only and (not archive.is_file() or not template.is_file()):
        raise SystemExit("Run python -m scripts.package_lambda first.")

    def aws(*arguments, show=False):
        profile = ["--profile", args.profile] if args.profile else []
        command = [executable, *profile, "--region", args.region, "--no-cli-pager", "--output", "json", *arguments]
        try:
            result = subprocess.run(command, text=True, stdout=None if show else subprocess.PIPE, check=True)
        except subprocess.CalledProcessError:
            raise SystemExit(f"AWS command failed: {' '.join(arguments[:2])}.") from None
        return json.loads(result.stdout) if result.stdout and result.stdout.strip() else None

    if args.frontend_only:
        matches = [app for app in aws("amplify", "list-apps")["apps"]
                   if app.get("tags", {}).get("BatchPilotStack") == args.stack]
        if len(matches) != 1:
            raise SystemExit("Expected exactly one existing Amplify site with this stack tag.")
        app = matches[0]
        stack = aws("cloudformation", "describe-stacks", "--stack-name", args.stack)["Stacks"][0]
        outputs = {item["OutputKey"]: item["OutputValue"] for item in stack["Outputs"]}
        publish_frontend(outputs, aws, app["appId"])
        print(f"https://{BRANCH}.{app['defaultDomain']}")
        return

    identity = aws("sts", "get-caller-identity")
    account = identity["Account"]
    partition = identity["Arn"].split(":")[1]
    sender = args.ses_sender or ""
    ses_arn = ""
    if sender:
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", sender):
            parser.error("Supply --ses-sender with the verified From address.")
        if not aws("sesv2", "get-account")["ProductionAccessEnabled"]:
            raise SystemExit(f"Amazon SES needs production access in {args.region} to email invitations.")
        candidates = aws("sesv2", "list-email-identities")["EmailIdentities"]
        sender = sender.lower()
        domain = sender.split("@", 1)[1]
        names = [entry["IdentityName"] for entry in candidates if entry["SendingEnabled"]
                 and (entry["IdentityName"].lower() == sender or (
                     entry["IdentityType"] == "DOMAIN"
                     and (domain == entry["IdentityName"].lower() or domain.endswith("." + entry["IdentityName"].lower()))
                 ))]
        if not names:
            raise SystemExit(f"Verify the sender or its domain in Amazon SES in {args.region}.")
        ses_arn = f"arn:{partition}:ses:{args.region}:{account}:identity/{max(names, key=len)}"
    else:
        print("Using Cognito-managed email and shareable team invitation links.", flush=True)
    bedrock_region = args.bedrock_region or args.region
    bucket = f"batchpilot-artifact-{account}-{args.region}"
    print("AWS identity verified. Staging the Lambda package.", flush=True)
    buckets = aws("s3api", "list-buckets", "--prefix", bucket)["Buckets"]
    if not any(entry["Name"] == bucket for entry in buckets):
        location = [] if args.region == "us-east-1" else [
            "--create-bucket-configuration", f"LocationConstraint={args.region}",
        ]
        aws("s3api", "create-bucket", "--bucket", bucket, *location)
    aws("s3api", "put-public-access-block", "--bucket", bucket,
        "--public-access-block-configuration",
        "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true")
    with archive.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    key = f"lambda/{digest}.zip"
    aws("s3", "cp", str(archive), f"s3://{bucket}/{key}", "--only-show-errors", show=True)

    print("Preparing the Amplify Hosting site.", flush=True)
    matches = [app for app in aws("amplify", "list-apps")["apps"]
               if app.get("tags", {}).get("BatchPilotStack") == args.stack]
    if len(matches) > 1:
        raise SystemExit("More than one Amplify site has this stack tag. Disambiguate the sites before deploying.")
    app = matches[0] if matches else aws(
        "amplify", "create-app", "--name", args.stack, "--platform", "WEB",
        "--tags", f"BatchPilotStack={args.stack}",
    )["app"]
    app_id = app["appId"]
    branches = aws("amplify", "list-branches", "--app-id", app_id)["branches"]
    if not any(branch["branchName"] == BRANCH for branch in branches):
        aws("amplify", "create-branch", "--app-id", app_id, "--branch-name", BRANCH, "--no-enable-auto-build")
    origin = f"https://{BRANCH}.{app['defaultDomain']}"
    print("Deploying and configuring the backend stack.", flush=True)
    aws("cloudformation", "deploy", "--stack-name", args.stack, "--template-file", str(template),
        "--capabilities", "CAPABILITY_IAM", "--no-fail-on-empty-changeset", "--parameter-overrides",
        f"FrontendOrigin={origin}", f"CognitoDomainPrefix=batchpilot-{account}-{args.region}-{args.stack.lower()}"[:63].rstrip("-"),
        f"ArtifactBucket={bucket}", f"ArtifactKey={key}", f"BedrockModelId={MODEL}",
        f"SesSender={sender}", f"SesIdentityArn={ses_arn}", "SeedDemo=false",
        f"BedrockRegion={bedrock_region}",
        f"BedrockResourceArns=arn:{partition}:bedrock:{bedrock_region}::foundation-model/{MODEL}", show=True)
    stack = aws("cloudformation", "describe-stacks", "--stack-name", args.stack)["Stacks"][0]
    outputs = {item["OutputKey"]: item["OutputValue"] for item in stack["Outputs"]}
    print("Building the hosted PWA and publishing it to Amplify.", flush=True)
    publish_frontend(outputs, aws, app_id)
    print(json.dumps({"site": origin, "appId": app_id, **outputs}, indent=2))


if __name__ == "__main__":
    main()
