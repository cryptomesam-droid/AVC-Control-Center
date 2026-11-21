# Phase 11 — Request Security Hardening Test Report

## Implemented
- State-changing browser requests (`POST`, `PUT`, `PATCH`, `DELETE`) reject `Sec-Fetch-Site: cross-site`.
- When an `Origin` header is present, its host must match the request `Host` and its scheme must be HTTP or HTTPS.
- Requests without an Origin must use JSON content type, preventing ordinary cross-site HTML form submissions from reaching mutation handlers.
- Added `Permissions-Policy`, stronger Content Security Policy directives, and HSTS when secure cookies are enabled.
- Login rate-limit identity ignores `X-Forwarded-For` unless the direct peer is inside an explicitly configured `TRUSTED_PROXY_CIDRS` network.
- Trusted proxy CIDRs are validated at application startup.

## Automated validation
- Backend test suite: 20 passed.
- Includes positive same-origin request test, cross-origin rejection, Fetch Metadata rejection, untrusted forwarded-header ignore, and trusted proxy chain parsing.
- Python compilation: passed.
- Dashboard JavaScript syntax check: passed (where Node.js is available).

## Deployment caveats
- `TRUSTED_PROXY_CIDRS` is empty by default. Do not populate it until the hosting provider's actual proxy source CIDRs are verified.
- Test the actual hosting proxy's Origin/Host behavior before production rollout.
- These checks complement, but do not replace, HTTPS, secure cookies, least-privilege credentials, and a full production security review.
- PostgreSQL and live hosting tests remain outstanding.
