# Node agent project allowlist

The agent only operates on directories containing a pre-provisioned `compose.yaml`
under `AVC_AGENT_PROJECTS_DIR`. It does not accept arbitrary shell commands or
Compose content over the API. Review and pin every image before provisioning.
The `example` project is a harmless placeholder and is not a proxy workload.
