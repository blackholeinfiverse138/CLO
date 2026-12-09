# Security Policy — `CLO`

## 1. Security & Credential Hygiene Rules

1. **Zero Secret Retention:** Never commit `.env` files, API keys, Bearer tokens, private keys (`*.pem`, `*.key`), cookies, or production credentials. Only `.env.example` may be tracked.
2. **Local Development Placeholders:** Default caller identities and development strings (`ansh_clo_build_owner`, `ANSH_CLO_GOVERNED_SESSION`, `DEMO_INSIGHTFLOW_KEY`) exist solely for local/in-process testing and are **not** production credentials.
3. **Fail-Closed Auth & Isolation:** Revoked/suspended VAJRA subjects must remain fail-closed (`403 Forbidden`), and unauthorized TANTRA bridge signatures must fail closed (`401 Unauthorized`).
4. **No Unapproved Live Writes:** External adapters (`INSIGHTFLOW_ENABLED=false` by default) remain passive/unactivated in local testing and CI. Any pilot test write against MDU (`https://parakosha.blackholeinfiverse.com`) requires explicit supervisory presence and short-lived key revocation per `docs/clo/MDU_PILOT_TEST_WRITE_PLAN.md`.

---

## 2. Known Security Hardening Roadmap

Tracked for subsequent hardening releases:
- Replace development caller/token fallbacks in `clo/runtime/api.py` and adapters with cryptographic JWT/JWKS validation + replay store (`JtiReplayStore`).
- Enforce explicit `legal:read` scope checks across `/api/v1/clo/documents*` and `/api/v1/clo/mdu-lineage`.
- Add `/health/ready` while maintaining backward compatibility on `/health`.

---

## 3. Reporting a Vulnerability

- Do **not** open public GitHub issues for suspected vulnerabilities or credential exposures.
- Coordinate privately with the repository owner (`@blackholeinfiverse138`) and security maintainers without probing live production environments.
