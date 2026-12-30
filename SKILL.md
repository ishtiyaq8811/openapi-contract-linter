---
name: openapi-contract-linter
description: Audits REST API specifications against OpenAPI 3.0 and 3.1 standards, detects breaking schema changes between base and head revisions, enforces security/auth/error-model hygiene, and compiles interactive 60fps HTML5 Canvas contract reports and Markdown audit dossiers. Use when the user asks to lint an OpenAPI or Swagger spec, detect breaking API changes, audit REST endpoints, or review API contracts.
version: 1.0.0
author: ishtiyaq8811
license: MIT
platforms:
  - Claude / Claude Code
  - Google Antigravity
  - Google Gemini
  - ChatGPT / Custom GPTs
---

# /openapi-contract-linter

```
┌──────────────────────────────────────────────────────────────────────┐
│ [OAS 3.1] API Contract & OpenAPI Linter   [Score: 84/100] [WARN]     │
├─────────────────────────────┬────────────────────────────────────────┤
│  GATES (60fps Flow)         │  [All] [Breaking] [Errors] [Warnings]  │
│                             │                                        │
│  SYNTAX  [100%] ──●──┐      │  ● [BREAKING] OAS-BRK-002              │
│                      ▼      │    POST /v1/webhooks                   │
│  AUTH    [ 78%] ──●──┤      │    New required request field: secret  │
│                      ▼      │                                        │
│  SCHEMA  [ 85%] ──●──┤      │  ● [ERROR] OAS-SEC-002                 │
│                      ▼      │    DELETE /v1/tokens/{id}              │
│  DIFF    [ 72%] ──●──┘      │    Mutating op lacks security scheme   │
├─────────────────────────────┴────────────────────────────────────────┤
│ [▶ Play Gate Flow]  [🔊 Audio: ON]  [T] Theme  [1-4] Filter Severity │
└──────────────────────────────────────────────────────────────────────┘
```

## First Use

Verify Python 3 is installed (zero external pip dependencies and zero external AI API keys required):

```bash
python --version || python3 --version
```

This skill runs 100% offline and self-contained. It parses OpenAPI 3.0/3.1 JSON specifications directly (or consumes pre-authored `*.openapi-lint.json` specs) and compiles deterministic Markdown audit reports (`.lint.md`) and interactive HTML5 Canvas contract visualizers (`.openapi-lint.html`).

---

## Agent Execution Steps

When invoked to audit an OpenAPI specification, review REST endpoints, or check for breaking API changes:

1. **Locate API Specifications:**
   - Search the repository for `openapi.json`, `swagger.json`, `api-spec.json`, or user-specified contract files.
   - If comparing versions (e.g., PR branch vs `main`), locate both the `--base` (previous) and `--spec` (current) OpenAPI JSON documents.
2. **Run Deterministic Linting & Breaking-Change Diff:**
   - Execute `build.py` directly on the OpenAPI JSON file:
     ```bash
     python build.py --spec openapi.json --markdown
     ```
   - To compare against a baseline contract for breaking changes:
     ```bash
     python build.py --spec openapi-v2.json --base openapi-v1.json --markdown
     ```
3. **Evaluate the Four Contract Gates:**
   - **Syntax & `$ref` Integrity:** OpenAPI version (`3.0.x`/`3.1.x`), `info.title`, `info.version`, valid `$ref` targets.
   - **Security & Auth Hygiene:** Presence of `components.securitySchemes`, global or per-operation `security` on mutating endpoints (`POST`, `PUT`, `PATCH`, `DELETE`).
   - **Schema & Design Conventions:** Unique `operationId`, `summary`, kebab-case resource paths without trailing slashes, defined `4xx`/`5xx` error responses, explicit schema `type`/`properties`.
   - **Breaking Change Diff:** Removed paths or HTTP methods, newly added `required` fields in request bodies/parameters, removed response properties, or narrowed enum values.
4. **Author or Customize `<name>.openapi-lint.json` (Optional):**
   - When enriching a report with architectural context or reviewing YAML specs converted to JSON, emit a `<name>.openapi-lint.json` conforming to the schema below, then run:
     ```bash
     python build.py <name>.openapi-lint.json --validate
     python build.py <name>.openapi-lint.json --markdown
     ```
5. **Quality & Taste Check:**
   - Verify zero unresolved `$ref` pointers remain unreported.
   - Ensure every `breaking` or `error` finding cites the exact `method`, `path`, `ruleId`, and concrete `remediation`.
6. **Handover:**
   - Present the overall Contract Health Score (`0–100`), Verdict (`PASS`, `WARN`, or `BREAKING`), top prioritized findings, and paths to the compiled `.openapi-lint.html` and `.lint.md` artifacts.

---

## Deterministic Rule Catalog

| Rule ID | Severity | Gate | Check Description |
| :--- | :--- | :--- | :--- |
| `OAS-SYN-001` | `error` | Syntax | Missing or unsupported `openapi` version (must start with `3.0.` or `3.1.`) |
| `OAS-SYN-002` | `warning` | Syntax | Missing `info.title`, `info.version`, or empty `servers` list |
| `OAS-REF-001` | `error` | Syntax | Broken local JSON Pointer `$ref` (target does not exist in `components`) |
| `OAS-SEC-001` | `error` | Security | No `components.securitySchemes` defined in specification |
| `OAS-SEC-002` | `error` | Security | Mutating operation (`POST`/`PUT`/`PATCH`/`DELETE`) has no security requirement |
| `OAS-DOC-001` | `warning` | Design | Operation missing `operationId` or `summary` |
| `OAS-DOC-002` | `error` | Design | Duplicate `operationId` detected across operations |
| `OAS-API-001` | `warning` | Design | Path uses trailing slash, uppercase characters, or CRUD verbs (`/getUsers`) |
| `OAS-API-002` | `warning` | Schema | Operation lacks explicit `4xx`/`5xx` or `default` error response |
| `OAS-SCH-001` | `warning` | Schema | Object schema missing `properties` or property missing `type`/`$ref` |
| `OAS-BRK-001` | `breaking` | Diff | Previously published `METHOD /path` was removed in head spec |
| `OAS-BRK-002` | `breaking` | Diff | New `required` request body field or required parameter added to existing op |
| `OAS-BRK-003` | `breaking` | Diff | Existing `2xx` response property removed or enum options narrowed |

---

## Spec Format (`<name>.openapi-lint.json`)

```json
{
  "title": "Payments & Webhooks API v2.1",
  "subtitle": "OpenAPI 3.1.0 Contract Audit vs v2.0 Baseline",
  "specVersion": "3.1.0",
  "apiVersion": "2.1.0",
  "verdict": "BREAKING",
  "score": 76,
  "theme": "contract-slate",
  "soundEffects": true,
  "gates": [
    { "id": "syntax", "label": "Syntax & $ref", "score": 100, "passed": true },
    { "id": "security", "label": "Security & Auth", "score": 75, "passed": false },
    { "id": "schema", "label": "Schema Hygiene", "score": 88, "passed": true },
    { "id": "diff", "label": "Breaking Diff", "score": 40, "passed": false }
  ],
  "endpoints": [
    {
      "method": "POST",
      "path": "/v1/webhooks",
      "operationId": "createWebhook",
      "authenticated": true,
      "status": "breaking",
      "findingCount": 1
    }
  ],
  "findings": [
    {
      "id": "f-1",
      "ruleId": "OAS-BRK-002",
      "severity": "breaking",
      "gate": "diff",
      "method": "POST",
      "path": "/v1/webhooks",
      "message": "Added new required field 'signing_secret' to requestBody.",
      "remediation": "Make 'signing_secret' optional with server-generated default or bump to /v2/webhooks."
    }
  ]
}
```

### Parameter Reference

| Property | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `title` | string | required | API specification title |
| `specVersion` | string | `"3.1.0"` | Detected OpenAPI version |
| `verdict` | string | `"PASS"` | `"PASS"`, `"WARN"`, or `"BREAKING"` |
| `score` | number | `100` | Overall contract health score (`0` to `100`) |
| `theme` | string | `"contract-slate"` | `"contract-slate"`, `"cyber-cyan"`, `"midnight-ink"`, `"paper-light"` |
| `soundEffects` | boolean | `true` | Optional procedural Web Audio verification chimes |
| `gates` | array | required | Gate score cards (`id`, `label`, `score`, `passed`) |
| `endpoints` | array | `[]` | Audited endpoints (`method`, `path`, `operationId`, `authenticated`, `status`, `findingCount`) |
| `findings` | array | `[]` | Lint findings (`id`, `ruleId`, `severity`, `gate`, `method`, `path`, `message`, `remediation`) |

---

## Embedded Platform Adapters

### Claude / Claude Code
Install into your local Claude skills folder:
```bash
mkdir -p ~/.claude/skills/openapi-contract-linter
cp SKILL.md template.html build.py README.md ~/.claude/skills/openapi-contract-linter/
```
Trigger prompt: *"Use openapi-contract-linter to audit openapi.json against main-openapi.json and produce the Markdown and interactive HTML contract report."*

### Google Antigravity & Gemini CLI
Copy into `.gemini/antigravity/skills/openapi-contract-linter/` (or workspace `skills/openapi-contract-linter/`). Ask the agent to inspect your OpenAPI files and run `build.py --spec`.

### ChatGPT / Custom GPTs
1. Paste `SKILL.md` into **Instructions**.
2. Upload `build.py` (and `template.html`) to **Knowledge**.
3. Prompt ChatGPT to upload/inspect your `openapi.json` and run `python build.py --spec openapi.json --markdown` via Code Interpreter.

---

## Functional Examples

### Example 1: Instant Built-In Demo Audit
```bash
python build.py --demo --markdown
```
Runs the built-in Payments & Webhooks OpenAPI 3.1 baseline vs v2.1 comparison and generates `demo-openapi-lint.openapi-lint.html` and `demo-openapi-lint.lint.md`.

### Example 2: Lint a Real OpenAPI File with Breaking-Change Diff
```bash
python build.py --spec api/v2/openapi.json --base api/v1/openapi.json --markdown
```

---

## Taste & Aesthetic Standards

- **Zero False Positives on Intentional Public Routes:** Always verify whether `GET /health` or `POST /auth/login` is intentionally unauthenticated before flagging `OAS-SEC-002`; `build.py` exempts `/health`, `/ready`, `/metrics`, and `/auth/*` login/token endpoints automatically while flagging mutating resource endpoints.
- **Concrete Remediations:** Every finding must tell the engineer *how* to resolve it (e.g., adding `400`/`401`/`500` responses or keeping a newly added request field optional).
- **Offline Self-Containment:** Compiled `.openapi-lint.html` reports embed zero remote fonts, CDNs, or telemetry calls.

---

## Error Handling & Boundaries

- **JSON Input Scope:** `build.py --spec` parses standard OpenAPI 3.0/3.1 JSON natively with zero external packages. For YAML specs, convert first or pass a pre-built `<name>.openapi-lint.json` spec.
- **Validation Guard:** `build.py <file>.openapi-lint.json --validate` exits with code `1` if `title`, `gates`, or `findings` have invalid types, out-of-range scores, or unknown severity labels.
- **Headless Audio Safety:** Procedural Web Audio synthesis initializes only upon user interaction and safely no-ops in headless environments.
