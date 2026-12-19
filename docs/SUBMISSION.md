# BatchPilot - Winter Health Camp Recovery

## Submission writeup

A winter health camp opens at 10:00, but a heater repair closes one preparation room until 10:15. The coordinator must finish equipment setup before opening while keeping other administrative jobs on schedule.

BatchPilot identifies the affected job, compares waiting with using another room, and proposes moving the 30-minute setup to Room 2 at 09:25. It finishes at 09:55, five minutes before opening. The coordinator compares the original and proposed schedules and approves the change. Other bookings retain their slots in the public simulation.

The Next.js PWA runs on AWS Amplify. Cognito handles accounts, API Gateway and Lambda serve the application, and DynamoDB stores workspace state. DynamoDB Streams starts a separate recovery worker. Strands Agents can inspect an outage and call an OR-Tools scheduling tool through a Bedrock-configured workflow. If model access fails, the worker records a solver fallback. Live Bedrock invocation remains unverified.

OpenAI Codex assisted with implementation, debugging, testing, deployment, documentation and video editing. Dependency licences and media credits are documented in CREDITS.md.

## Links and evidence

- [Live application](https://main.d1nt6u63vh4zft.amplifyapp.com/)
- [Winter camp walkthrough](https://main.d1nt6u63vh4zft.amplifyapp.com/#demo)
- [Public source code](https://github.com/manasshete/BatchPilot)
- [Download the full video](../BatchPilot.mp4)
- [English captions](media/BatchPilot.srt)
- [AI assistance and third-party notices](CREDITS.md)
- [AWS deployment record](media/aws-deployment.json)

The demonstration uses synthetic administrative data. Its winter scenario was adapted during the event. Git history is preserved.

## YouTube upload

The revised cut is 2 minutes 2 seconds. Upload the current BatchPilot.mp4 as an unlisted or public YouTube video and check the link while signed out before submitting. The earlier 1 minute 45 second upload does not include the winter-camp update.

Suggested title

BatchPilot | Winter Health Camp Recovery | AWS Winter Hacks 2026

Suggested description

A winter health camp opens at 10:00, but a heater repair closes one preparation room. BatchPilot identifies a blocked equipment setup and proposes another room so preparation finishes at 09:55. The coordinator reviews the change before applying it.

Live demo - https://main.d1nt6u63vh4zft.amplifyapp.com/#demo
Code - https://github.com/manasshete/BatchPilot

Built with AWS Amplify, Cognito, API Gateway, Lambda and DynamoDB. Recovery uses Strands Agents with OR-Tools and a Bedrock-configured workflow. Live Bedrock remains unverified and a deterministic solver fallback is available. The public walkthrough is simulated with sample administrative data. OpenAI Codex assisted with development and editing, using the team's original voice recordings.

00:00 Winter camp and heater outage
00:09 The preparation schedule
00:27 Product overview
00:39 Report, inspect and compare
01:05 Workspace setup and team access
01:18 Agent workflow
01:30 AWS architecture
01:37 Verified AWS deployment
01:45 Outcome and live demo

## Account-specific checks

The project files do not prove registration, check-in or student verification. Each member must have their own eligible registration. Check the event form's saved team details and submit one entry for the team before the stated deadline. Account eligibility and the final submission receipt must be checked separately from the application.
