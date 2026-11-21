# AVC remote node agent (prototype)

This phase adds a narrowly scoped agent API. It is **not yet integrated with the
central AVC control plane and is not production-ready**.

## Security properties

- HMAC-SHA256 signatures cover timestamp, nonce and exact request body.
- Requests outside the configured clock-skew window are rejected.
- Nonces are retained in memory to reject replay within one agent process.
- Only `start`, `stop`, `restart`, and `status` are accepted.
- Project names are validated and resolve only to pre-provisioned
  `compose.yaml` files beneath `AVC_AGENT_PROJECTS_DIR`.
- No shell is invoked and arbitrary commands/YAML are not accepted by the API.

## Required before deployment

1. Put the agent behind TLS (prefer a private network or mutually authenticated
   reverse proxy); never expose it directly to the public internet.
2. Generate a unique random `AVC_AGENT_SHARED_SECRET` of at least 32 characters
   for each agent. Central-side signing and per-agent secret storage are not yet
   implemented.
3. Run the service as a dedicated unprivileged account. Docker access is
   effectively root-equivalent; isolate this host and restrict who can reach it.
4. Provision reviewed Compose projects locally. Pin images by digest and review
   capabilities, mounts, networks and resource limits before enabling them.
5. Use a persistent replay store and central audit log before multi-worker or
   production use; this prototype's nonce cache is process-local.
6. Add central registration, signed client requests, TLS identity, revocation,
   job queueing, result polling and integration tests against a disposable node.

## Local start

```bash
cd backend
python -m pip install -r requirements.txt
export AVC_AGENT_SHARED_SECRET="<unique-random-secret-at-least-32-characters>"
export AVC_AGENT_PROJECTS_DIR="$(pwd)/agent-projects"
uvicorn app.agent:app --host 127.0.0.1 --port 8090
```

Keep the service bound to localhost for local development. Do not use the example
placeholder project as a production workload.
