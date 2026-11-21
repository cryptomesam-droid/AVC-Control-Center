# AVC Remote Node Architecture — implementation plan

## Current capability

The current AVC API can create and edit node records, run an exit-IP/latency check from the control-plane worker, and generate a Docker Compose file for a node. It does **not** currently install an agent on a remote host, authenticate remote agents, dispatch lifecycle commands, or report deployment results from a remote host. A generated Compose file is a deployment artifact, not remote deployment.

## Target architecture

- **Control plane (AVC):** dashboard, API, PostgreSQL, user/session authorization, node inventory, command queue, audit log, monitoring and reporting.
- **Node agent (Linux host):** a separately installed, least-privilege service that receives authenticated commands, validates allowed operations, manages only AVC-labelled workloads, and reports status/metrics.
- **Transport:** outbound TLS connection from each agent to AVC (prefer HTTPS polling initially; consider WebSocket only if operationally justified). Do not expose an unauthenticated Docker API or SSH endpoint to the public internet.

## Required security properties

1. Every agent has a unique identity and revocable credential; never reuse the dashboard admin password.
2. Agent credentials are stored hashed or encrypted at rest and are never returned by list APIs.
3. Enrollment uses a short-lived, single-use enrollment token, then rotates to a per-agent credential.
4. All agent traffic uses TLS. Production must reject insecure HTTP agent endpoints.
5. Commands are allow-listed (health check, start, stop, restart, deploy approved compose bundle, remove AVC-labelled resources); arbitrary shell execution is prohibited.
6. Commands include an ID, expiry, target agent, idempotency key and audit record. Agents reject expired, duplicate or wrong-target commands.
7. Docker access is a high-privilege boundary. The agent must not expose the Docker socket to app containers, and should operate on a dedicated host with explicit resource limits.
8. Workloads remain disabled until provider authorization, end-user consent, and network/provider compatibility are confirmed.

## Implementation sequence

1. Add agent and enrollment data models plus migrations.
2. Add administrator-only enrollment creation/revocation and an agent heartbeat endpoint.
3. Add a durable command queue with audit history and idempotency.
4. Implement a Linux agent with TLS verification, credential rotation, allow-listed Docker operations and status reporting.
5. Add a signed/versioned deployment bundle format and image allow-list; do not accept arbitrary images or commands from the browser.
6. Test enrollment, revocation, replay rejection, expired commands, agent restart, network loss, partial deployment and rollback.
7. Pilot with one authorized test node before scaling.

## Not yet implemented

No remote agent, enrollment API, command queue, remote Docker execution, signed bundle, or rollback mechanism is included in this release. These are explicit future deliverables, not completed features.
