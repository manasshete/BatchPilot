# Third-party credits

BatchPilot uses the following open-source libraries. Versions below reflect the local environment used for this release. The lockfile and requirements files govern installation.

| Component | Version inspected | Licence | Preserved notice |
| --- | --- | --- | --- |
| next | 16.5.3 | MIT | [Licence text](licenses/next-LICENSE.txt) |
| react | 19.3.1 | MIT | [Licence text](licenses/react-LICENSE.txt) |
| typescript | 5.9.3 | Apache-2.0 | [Licence text](licenses/typescript-LICENSE.txt) |
| lucide-react | 1.94.0 | ISC | [Licence text](licenses/lucide-react-LICENSE.txt) |
| fastapi | 0.168.3 | MIT | [Licence text](licenses/fastapi-LICENSE.txt) |
| ortools | 9.15.6755 | Apache-2.0 | [Licence text](licenses/ortools-LICENSE.txt) |
| strands-agents | 1.70.0 | Apache-2.0 | [Licence text](licenses/strands-agents-LICENSE.txt) |
| mangum | 0.22.0 | MIT | [Licence text](licenses/mangum-LICENSE.txt) |
| uvicorn | 0.58.0 | BSD-3-Clause | [Licence text](licenses/uvicorn-LICENSE.txt) |
| pydantic | 2.14.4 | MIT | [Licence text](licenses/pydantic-LICENSE.txt) |
| boto3 | 1.45.3 | Apache-2.0 | [Licence text](licenses/boto3-LICENSE.txt) |
| botocore | 1.45.3 | Apache-2.0 | [Licence text](licenses/botocore-LICENSE.txt) |

Lucide's notice also includes the MIT-licensed Feather-derived icons. Both notices are preserved in the same file. React's MIT notice covers the React library family used here, including React DOM.

Python and npm packages may install additional dependencies. Their own distributions retain their upstream notices. This document credits the main application components and does not replace those notices.

## Demo media

- Voice narration comes from the recordings supplied by Manas Shete.
- Website footage shows BatchPilot's own interface. The winter-camp walkthrough uses synthetic administrative jobs. Workspace screens use sample data.
- Architecture diagrams, title cards, the animated banner and transitions were created for this project with AI assistance.
- The background music was generated programmatically for the demonstration. No stock music or third-party footage was added.
- FFmpeg, OpenCV, NumPy and Pillow were used to produce the media. Their binaries are not distributed in this repository.
- Text in the video uses Segoe fonts supplied by Windows. Font files are not distributed in the repository.
- AWS product and service names identify the services used. They do not imply endorsement by AWS.

## AI coding assistance

OpenAI Codex was used for implementation, debugging, UI refinement, test execution, AWS deployment assistance, documentation and video editing. Coding assistance and demo visuals were generated during the development process. The provided voice recordings were reused without voice cloning.

BatchPilot's runtime agent is separate from coding assistance. It uses Strands Agents with a configured Bedrock model and a deterministic OR-Tools fallback. The public landing-page walkthrough is a simulation. Live Bedrock invocation remains unverified, as described in the README.

No project-wide licence grant is introduced by this credits document. Each third-party component remains subject to its own licence.
