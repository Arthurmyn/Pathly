# ADR-0004: Authentication and role-based access control

Status: **Accepted and implemented. To confirm with the supervisor (Altynbek Seitenov).**

## Context
Pathly has two signed-in roles. An **applicant** manages their own profile, applications and plan. An **administrator** manages programmes, requirements and their verification. The Next.js frontend and the FastAPI backend are separate applications on different addresses.

## Problem
Profiles contain personal data that other people must not see. Administrators change the records that decide eligibility (see [ADR-0002](ADR-0002-eligibility-engine.md)), so an applicant must not reach administrative functions, even by calling the API directly.

## Alternatives considered
| Option | For | Against |
|---|---|---|
| Session-based authentication | A session can be ended at once on the server | Needs a session store; cookies between two addresses need CSRF protection |
| **JWT authentication** | The server stores no session; works simply with a separate frontend | A token cannot be revoked before it expires |
| OAuth 2.0 (sign-in through an external provider) | Pathly stores no passwords | Depends on an outside service and needs more setup; roles would still have to be managed in Pathly |

## Decision
JWT for authentication (who the user is) and role-based access control, RBAC, for authorization (what they may do).

**Authentication**
- The user signs in with an e-mail and password. Passwords are stored only as salted scrypt hashes.
- The backend returns a JWT signed with **HS256**. The token is valid for **30 minutes**; then the user signs in again.
- The signing key comes from the `JWT_SECRET` environment variable, never from the repository. The backend does not accept a key shorter than 32 characters.
- The client sends the token in the `Authorization: Bearer` header.

**Authorization**
- Every route is either on a short public list (health checks, registration, sign-in, public catalogue) or protected by a role check on the server.
- The role is read from the database on each request, not from the token, so a changed role applies at once.
- Registration always creates an applicant; the role cannot be chosen in the request.

| Request to a protected route | Response |
|---|---|
| No token, or an invalid or expired one | HTTP **401** Unauthorized |
| Valid token, but the role is not allowed | HTTP **403** Forbidden |
| Valid token and an allowed role | The request is processed |

## Consequences
**Advantages**
- Stateless authentication: no session store to run.
- Applicant and administrator rights are clearly separated.
- Every request is checked the same way, and an automated test fails if a new route has neither a role check nor a place on the public list.

**Disadvantages**
- Token lifetime is a compromise: a stolen token works until it expires, and a short lifetime means signing in more often. There are no refresh tokens.
- The signing key must be protected: whoever has it can create valid tokens. Changing it signs everybody out.
- Each new route needs the right role check, and the role lookup costs one database query per request.

## Related
- Code: [`security.py`](../../src/backend/app/security.py), [`routers/auth.py`](../../src/backend/app/routers/auth.py)
- Tests: [`test_auth.py`](../../tests/backend/test_auth.py), [`test_access_control.py`](../../tests/backend/test_access_control.py)
- [ADR-0001: technology stack](ADR-0001-tech-stack.md)
