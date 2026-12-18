# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `0.1.x` (current `main`) | Yes |

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities, credential leaks, SQL sandbox bypasses, or tenant-isolation issues.

Instead, report vulnerabilities privately using **GitHub Security Advisories** on the affected repository:

- `esv-stack`: use the repository's **Security -> Report a vulnerability** tab
- `EvalGrid`: https://github.com/Kennny7/evalgrid/security/advisories
- `SchemaPulse`: https://github.com/Kennny7/schemapulse/security/advisories
- `VeriLoop`: https://github.com/Kennny7/veriloop/security/advisories

Include reproduction steps, affected component/endpoint, expected vs actual behavior, and suggested mitigation if known.

## Security Hygiene for Contributors and Operators

- Never commit `.env` files, API keys, JWT secrets, database passwords, or internal LAN IP addresses.
- Rotate all default local demo credentials (`JWT_SECRET_KEY`, `ADMIN_PASSWORD`, `VIEWER_PASSWORD`, database passwords) before any shared or internet-facing deployment.
- Keep `LLM_API_KEY` scoped exclusively to `LLM_BASE_URL`. All three services intentionally avoid forwarding primary API keys to secondary fallback endpoints.
- In production Postgres deployments, run `SchemaPulse` read-only sandbox queries under a dedicated least-privilege database role with Row-Level Security (RLS) enforced.
