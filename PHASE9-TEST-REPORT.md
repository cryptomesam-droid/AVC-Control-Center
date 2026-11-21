# AVC Phase 9 Test Report

## Automated checks

- Backend tests: 17 passed.
- Python compileall: passed.
- HMAC signature construction: tested.
- Agent URL policy: tested (HTTPS required outside development; localhost HTTP allowed in development).
- Agent secret persistence: encrypted via the existing Fernet service; API response does not expose the secret.
- Authenticated operation endpoint and operation history: tested with the remote agent call mocked.

## Not yet tested

- Applying migration 005 to a live PostgreSQL database.
- End-to-end TLS connection to a real remote agent.
- Agent installation under systemd on a remote Linux host.
- Actual Docker Compose lifecycle operations on a remote host.
- Load, retry, queue, and timeout behavior under concurrent operations.

## Safety constraints

The central API can only request an allow-listed action against a pre-provisioned project name. The agent does not accept arbitrary shell commands or arbitrary Compose YAML. Configure unique secrets per agent, use HTTPS, restrict agent network ingress, and do not enable bandwidth-sharing workloads until provider authorization and user consent are verified.
