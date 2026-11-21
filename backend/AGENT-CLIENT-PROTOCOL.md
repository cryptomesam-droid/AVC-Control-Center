# Central-to-agent request signing protocol

For a request body encoded as exact UTF-8 JSON bytes, the central service must
send these headers:

- `X-AVC-Timestamp`: Unix time in seconds.
- `X-AVC-Nonce`: fresh random URL-safe value (at least 16 characters).
- `X-AVC-Signature`: lowercase hex HMAC-SHA256 of
  `timestamp + "." + nonce + "." + raw_body`, keyed by the agent's unique
  `AVC_AGENT_SHARED_SECRET`.

The body is `{"project":"<pre-provisioned-project>","action":"status"}`.
Allowed actions are `start`, `stop`, `restart`, and `status`. The JSON bytes used
for signing must be identical to the bytes sent. The central client, per-agent
secret vault, registration, revocation, TLS identity and audit trail are not yet
implemented; do not connect this prototype to a public network.

## Central AVC integration (Phase 9)

The central API now supports the following authenticated endpoints (all require an AVC admin session):

- `PUT /api/nodes/{node_id}/agent` — configure the agent origin and shared HMAC secret. The secret is encrypted using AVC's Fernet key and is never returned by the API.
- `POST /api/nodes/{node_id}/agent/operations` — send an allow-listed `start`, `stop`, `restart`, or `status` operation for a pre-provisioned Compose project.
- `GET /api/nodes/{node_id}/agent/operations` — view recent operation history (maximum 100).

Production agent origins must use HTTPS. HTTP is accepted only for localhost during development. AVC signs the exact JSON request body using HMAC-SHA256 and sends timestamp and random nonce headers. The agent must be provisioned separately with the matching secret and the approved project directory. Never reuse one shared secret across unrelated nodes; provision a unique secret per agent and rotate it if exposed.

The central operation endpoint records success/failure and a bounded response/error summary. This is synchronous in this release; queueing, cancellation, durable agent-side replay protection, mTLS, and live remote-host verification remain future hardening tasks.
