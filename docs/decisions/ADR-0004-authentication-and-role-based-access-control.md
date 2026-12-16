# ADR-0004: Authentication and role-based access control

Status: **Accepted by the team and implemented** (PR #28, #29; tag `pa2`). **Supervisor confirmation: pending** (PA2 design review).

## Context
Two roles with different rights; administrators change data that decide eligibility (FR-01, NFR-01).

## Decision
Salted scrypt password hashes (cost parameters stored with each hash), HS256 JWT access tokens valid 30 minutes carrying subject and role, and a require_roles dependency on every non-public route (401 without a valid token, 403 for the wrong role). An audit test checks that every route in the OpenAPI schema is either public or guarded.

## Alternatives considered
(a) Server-side sessions; (b) external identity provider (OAuth); (c) API keys per user.

## Rationale
Administrators change the data that decide eligibility, so every write route must be guarded and the guard must be checked automatically, not by review only. Stateless tokens fit the separate Next.js frontend and are easy to test; a short lifetime limits the damage of a leaked token because tokens cannot be revoked.

## Trade-offs (advantages and disadvantages)
Chosen: stateless, simple to test, works with the separate Next.js frontend; tokens cannot be revoked before expiry, so the lifetime is short. (a) Needs a session store and CSRF handling. (b) Extra dependency and accounts outside the course scope. (c) Weak for browser users.

## Consequences
New routes fail the audit test unless guarded or declared public; refresh tokens are out of scope for the MVP.

Related: [ADR-0001](ADR-0001-tech-stack.md), [../architecture.md](../architecture.md); tests `tests/backend/test_auth.py`, `tests/backend/test_access_control.py`.
