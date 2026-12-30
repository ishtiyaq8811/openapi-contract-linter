#!/usr/bin/env python3
"""
API Contract & OpenAPI Linter — Zero-Dependency CLI Linter, Breaking-Change Diff & Compiler.
Audits OpenAPI 3.0/3.1 JSON specs (or *.openapi-lint.json specs) and compiles interactive
HTML5 Canvas contract reports (.openapi-lint.html) and Markdown dossiers (.lint.md).
"""

import argparse
import html
import http.server
import json
import re
import socketserver
import sys
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SKILL_DIR = Path(__file__).resolve().parent
TEMPLATE_PATH = SKILL_DIR / "template.html"

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "options", "head")
MUTATING_METHODS = {"post", "put", "patch", "delete"}
PUBLIC_PATH_EXEMPTIONS = ("/health", "/ready", "/metrics", "/auth/", "/oauth/")
CRUD_VERB_RE = re.compile(r"^(get|create|update|delete|remove|fetch|list)[A-Z_-]")

VALID_VERDICTS = {"PASS", "WARN", "BREAKING"}
VALID_SEVERITIES = {"breaking", "error", "warning", "info"}
VALID_THEMES = {"contract-slate", "cyber-cyan", "midnight-ink", "paper-light"}

DEMO_BASE_OPENAPI: Dict[str, Any] = {
    "openapi": "3.1.0",
    "info": {"title": "Payments & Webhooks API", "version": "2.0.0"},
    "servers": [{"url": "https://api.hassanstudio.dev/v1"}],
    "components": {
        "securitySchemes": {
            "bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
        },
        "schemas": {
            "WebhookCreate": {
                "type": "object",
                "required": ["url", "events"],
                "properties": {
                    "url": {"type": "string", "format": "uri"},
                    "events": {"type": "array", "items": {"type": "string"}},
                },
            },
            "PaymentResponse": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "status": {"type": "string", "enum": ["pending", "succeeded", "failed"]},
                    "receipt_url": {"type": "string"},
                },
            },
        },
    },
    "security": [{"bearerAuth": []}],
    "paths": {
        "/v1/webhooks": {
            "post": {
                "operationId": "createWebhook",
                "summary": "Register webhook endpoint",
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/WebhookCreate"}
                        }
                    },
                },
                "responses": {
                    "201": {"description": "Created"},
                    "400": {"description": "Bad request"},
                },
            }
        },
        "/v1/payments/{id}": {
            "get": {
                "operationId": "getPayment",
                "summary": "Fetch payment status",
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/PaymentResponse"}
                            }
                        },
                    },
                    "404": {"description": "Not found"},
                },
            }
        },
        "/v1/legacy-exports": {
            "get": {
                "operationId": "exportLegacyCsv",
                "summary": "Download legacy CSV export",
                "responses": {"200": {"description": "CSV"}},
            }
        },
    },
}

DEMO_HEAD_OPENAPI: Dict[str, Any] = {
    "openapi": "3.1.0",
    "info": {"title": "Payments & Webhooks API", "version": "2.1.0"},
    "servers": [{"url": "https://api.hassanstudio.dev/v1"}],
    "components": {
        "securitySchemes": {
            "bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
        },
        "schemas": {
            "WebhookCreate": {
                "type": "object",
                "required": ["url", "events", "signing_secret"],
                "properties": {
                    "url": {"type": "string", "format": "uri"},
                    "events": {"type": "array", "items": {"type": "string"}},
                    "signing_secret": {"type": "string"},
                },
            },
            "PaymentResponse": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "status": {"type": "string", "enum": ["pending", "succeeded"]},
                },
            },
        },
    },
    "paths": {
        "/v1/webhooks": {
            "post": {
                "operationId": "createWebhook",
                "summary": "Register webhook endpoint",
                "security": [{"bearerAuth": []}],
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/WebhookCreate"}
                        }
                    },
                },
                "responses": {
                    "201": {"description": "Created"},
                    "400": {"description": "Validation error"},
                },
            }
        },
        "/v1/payments/{id}": {
            "get": {
                "operationId": "getPayment",
                "summary": "Fetch payment status",
                "security": [{"bearerAuth": []}],
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/PaymentResponse"}
                            }
                        },
                    },
                    "404": {"description": "Not found"},
                },
            }
        },
        "/v1/tokens/{id}": {
            "delete": {
                "summary": "Revoke API token",
                "responses": {"204": {"description": "Deleted"}},
            }
        },
    },
}


def resolve_pointer(doc: Dict[str, Any], ref: str) -> Tuple[bool, Any]:
    """Resolve an internal JSON Pointer (#/...) inside an OpenAPI document."""
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return False, None
    parts = ref[2:].split("/")
    cur: Any = doc
    for raw in parts:
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, dict) and token in cur:
            cur = cur[token]
        else:
            return False, None
    return True, cur


def deref(doc: Dict[str, Any], node: Any, seen: Optional[set] = None) -> Any:
    """Dereference chained local $ref objects safely with cycle protection."""
    seen = seen or set()
    cur = node
    while isinstance(cur, dict) and "$ref" in cur:
        ref = cur["$ref"]
        if ref in seen:
            break
        seen.add(ref)
        ok, target = resolve_pointer(doc, ref)
        if not ok:
            break
        cur = target
    return cur


def collect_refs(node: Any, path_hint: str = "#") -> List[Tuple[str, str]]:
    """Collect all local JSON Pointer $ref strings with their enclosing path."""
    refs: List[Tuple[str, str]] = []
    if isinstance(node, dict):
        if "$ref" in node and isinstance(node["$ref"], str):
            refs.append((node["$ref"], path_hint))
        for k, v in node.items():
            refs.extend(collect_refs(v, f"{path_hint}/{k}"))
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            refs.extend(collect_refs(item, f"{path_hint}[{idx}]"))
    return refs


def extract_json_schema(doc: Dict[str, Any], content_holder: Dict[str, Any]) -> Dict[str, Any]:
    """Extract and dereference application/json schema from requestBody or response."""
    content = content_holder.get("content", {})
    if not isinstance(content, dict):
        return {}
    media = content.get("application/json") or next(iter(content.values()), {})
    if not isinstance(media, dict):
        return {}
    schema = deref(doc, media.get("schema", {}))
    return schema if isinstance(schema, dict) else {}


def _is_public_exempt(path: str) -> bool:
    lowered = path.lower()
    return any(tok in lowered for tok in PUBLIC_PATH_EXEMPTIONS)


def lint_openapi(
    head: Dict[str, Any], base: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Run deterministic OpenAPI 3.0/3.1 lint rules and optional breaking-change diff."""
    findings: List[Dict[str, str]] = []
    endpoints: List[Dict[str, Any]] = []
    counter = 0

    def add_finding(
        rule_id: str,
        severity: str,
        gate: str,
        method: str,
        path: str,
        message: str,
        remediation: str,
    ) -> None:
        nonlocal counter
        counter += 1
        findings.append(
            {
                "id": f"f-{counter}",
                "ruleId": rule_id,
                "severity": severity,
                "gate": gate,
                "method": method,
                "path": path,
                "message": message,
                "remediation": remediation,
            }
        )

    oas_ver = str(head.get("openapi", ""))
    if not (oas_ver.startswith("3.0.") or oas_ver.startswith("3.1.")):
        add_finding(
            "OAS-SYN-001",
            "error",
            "syntax",
            "*",
            "/",
            f"Unsupported or missing 'openapi' version '{oas_ver or 'none'}' (expected 3.0.x or 3.1.x).",
            "Set top-level 'openapi' to '3.1.0' or '3.0.3'.",
        )

    info = head.get("info") if isinstance(head.get("info"), dict) else {}
    if not info.get("title") or not info.get("version") or not head.get("servers"):
        add_finding(
            "OAS-SYN-002",
            "warning",
            "syntax",
            "*",
            "/",
            "Specification missing info.title, info.version, or non-empty servers list.",
            "Populate info.title, info.version, and at least one servers[].url entry.",
        )

    for ref_str, loc in collect_refs(head):
        if ref_str.startswith("#/"):
            ok, _ = resolve_pointer(head, ref_str)
            if not ok:
                add_finding(
                    "OAS-REF-001",
                    "error",
                    "syntax",
                    "*",
                    loc,
                    f"Broken local $ref pointer '{ref_str}'.",
                    "Define the referenced component under #/components/ or fix the pointer path.",
                )

    components = head.get("components") if isinstance(head.get("components"), dict) else {}
    sec_schemes = components.get("securitySchemes") if isinstance(components.get("securitySchemes"), dict) else {}
    if not sec_schemes:
        add_finding(
            "OAS-SEC-001",
            "error",
            "security",
            "*",
            "/components/securitySchemes",
            "No components.securitySchemes defined in specification.",
            "Declare at least one security scheme (e.g., bearerAuth or apiKey) under components.securitySchemes.",
        )

    schemas = components.get("schemas") if isinstance(components.get("schemas"), dict) else {}
    for s_name, raw_schema in schemas.items():
        if not isinstance(raw_schema, dict):
            continue
        if raw_schema.get("type") == "object" and "properties" not in raw_schema:
            if not any(k in raw_schema for k in ("additionalProperties", "allOf", "oneOf", "anyOf")):
                add_finding(
                    "OAS-SCH-001",
                    "warning",
                    "schema",
                    "SCHEMA",
                    f"#/components/schemas/{s_name}",
                    f"Object schema '{s_name}' defines no properties or composition keywords.",
                    "Add explicit 'properties' or 'additionalProperties' schema constraints.",
                )
        for p_name, prop in (raw_schema.get("properties") or {}).items():
            if isinstance(prop, dict) and not any(
                k in prop for k in ("type", "$ref", "oneOf", "anyOf", "allOf")
            ):
                add_finding(
                    "OAS-SCH-001",
                    "warning",
                    "schema",
                    "SCHEMA",
                    f"#/components/schemas/{s_name}/{p_name}",
                    f"Property '{p_name}' in schema '{s_name}' lacks 'type' or '$ref'.",
                    "Specify an explicit JSON Schema 'type' or '$ref' for every property.",
                )

    global_security = head.get("security") or []
    paths = head.get("paths") if isinstance(head.get("paths"), dict) else {}
    seen_op_ids: Dict[str, str] = {}

    for path_str, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        if len(path_str) > 1 and path_str.endswith("/"):
            add_finding(
                "OAS-API-001",
                "warning",
                "schema",
                "*",
                path_str,
                f"Path '{path_str}' ends with a trailing slash.",
                "Remove trailing slash to keep canonical REST resource URIs.",
            )
        for seg in path_str.strip("/").split("/"):
            if seg and not (seg.startswith("{") and seg.endswith("}")):
                if any(ch.isupper() for ch in seg) or CRUD_VERB_RE.match(seg):
                    add_finding(
                        "OAS-API-001",
                        "warning",
                        "schema",
                        "*",
                        path_str,
                        f"Path segment '{seg}' uses uppercase or CRUD verb naming.",
                        "Use lowercase kebab-case noun resources (e.g., '/v1/payment-intents').",
                    )
                    break

        for method in HTTP_METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue
            m_upper = method.upper()
            op_findings_before = len(findings)
            op_id = op.get("operationId")
            op_sec = op.get("security") if "security" in op else global_security
            is_auth = bool(op_sec) and op_sec != [{}]

            if method in MUTATING_METHODS and not is_auth and not _is_public_exempt(path_str):
                add_finding(
                    "OAS-SEC-002",
                    "error",
                    "security",
                    m_upper,
                    path_str,
                    f"Mutating operation {m_upper} {path_str} has no security requirement.",
                    "Apply global security or add operation-level 'security' referencing securitySchemes.",
                )

            if not op_id or not op.get("summary"):
                add_finding(
                    "OAS-DOC-001",
                    "warning",
                    "schema",
                    m_upper,
                    path_str,
                    f"Operation {m_upper} {path_str} is missing 'operationId' or 'summary'.",
                    "Add a unique camelCase 'operationId' and concise 'summary' for SDK generation.",
                )
            elif op_id in seen_op_ids:
                add_finding(
                    "OAS-DOC-002",
                    "error",
                    "schema",
                    m_upper,
                    path_str,
                    f"Duplicate operationId '{op_id}' (already used by {seen_op_ids[op_id]}).",
                    "Assign a globally unique operationId to every endpoint.",
                )
            else:
                seen_op_ids[op_id] = f"{m_upper} {path_str}"

            responses = op.get("responses") if isinstance(op.get("responses"), dict) else {}
            has_err = any(
                str(code).startswith(("4", "5")) or str(code) == "default"
                for code in responses
            )
            if not has_err:
                add_finding(
                    "OAS-API-002",
                    "warning",
                    "schema",
                    m_upper,
                    path_str,
                    f"Operation {m_upper} {path_str} defines no 4xx/5xx or default error response.",
                    "Document expected client/server error responses (e.g., 400, 401, 500).",
                )

            new_findings = findings[op_findings_before:]
            sevs = {f["severity"] for f in new_findings}
            ep_status = (
                "breaking" if "breaking" in sevs else
                "error" if "error" in sevs else
                "warning" if "warning" in sevs else "pass"
            )
            endpoints.append(
                {
                    "method": m_upper,
                    "path": path_str,
                    "operationId": op_id or "",
                    "authenticated": is_auth,
                    "status": ep_status,
                    "findingCount": len(new_findings),
                }
            )

    if base:
        _diff_breaking(base, head, endpoints, add_finding)

    gate_penalties = {"syntax": 0, "security": 0, "schema": 0, "diff": 0}
    weights = {"breaking": 25, "error": 15, "warning": 6, "info": 1}
    for f in findings:
        g = f["gate"]
        if g in gate_penalties:
            gate_penalties[g] += weights.get(f["severity"], 5)

    gates = [
        {"id": "syntax", "label": "Syntax & $ref", "score": max(0, 100 - gate_penalties["syntax"])},
        {"id": "security", "label": "Security & Auth", "score": max(0, 100 - gate_penalties["security"])},
        {"id": "schema", "label": "Schema Hygiene", "score": max(0, 100 - gate_penalties["schema"])},
        {"id": "diff", "label": "Breaking Diff", "score": max(0, 100 - gate_penalties["diff"])},
    ]
    for g in gates:
        g["passed"] = g["score"] >= 80

    overall_score = round(sum(g["score"] for g in gates) / len(gates))
    sevs = {f["severity"] for f in findings}
    verdict = "BREAKING" if "breaking" in sevs else ("WARN" if ("error" in sevs or "warning" in sevs) else "PASS")

    subtitle = f"OpenAPI {oas_ver or '?'} Contract Audit"
    if base:
        base_ver = str((base.get("info") or {}).get("version", "base"))
        head_ver = str(info.get("version", "head"))
        subtitle = f"OpenAPI {oas_ver or '?'} Contract Audit · v{base_ver} -> v{head_ver}"

    return {
        "title": str(info.get("title") or "OpenAPI Specification Audit"),
        "subtitle": subtitle,
        "specVersion": oas_ver or "3.1.0",
        "apiVersion": str(info.get("version") or "1.0.0"),
        "verdict": verdict,
        "score": overall_score,
        "theme": "contract-slate",
        "soundEffects": True,
        "gates": gates,
        "endpoints": endpoints,
        "findings": findings,
    }


def _diff_breaking(
    base: Dict[str, Any],
    head: Dict[str, Any],
    endpoints: List[Dict[str, Any]],
    add_finding: Any,
) -> None:
    """Detect backward-incompatible changes between base and head OpenAPI specs."""
    base_paths = base.get("paths") if isinstance(base.get("paths"), dict) else {}
    head_paths = head.get("paths") if isinstance(head.get("paths"), dict) else {}
    ep_index = {(e["method"], e["path"]): e for e in endpoints}

    for path_str, b_item in base_paths.items():
        if not isinstance(b_item, dict):
            continue
        h_item = head_paths.get(path_str) if isinstance(head_paths.get(path_str), dict) else {}
        for method in HTTP_METHODS:
            b_op = b_item.get(method)
            if not isinstance(b_op, dict):
                continue
            m_upper = method.upper()
            h_op = h_item.get(method)
            if not isinstance(h_op, dict):
                add_finding(
                    "OAS-BRK-001",
                    "breaking",
                    "diff",
                    m_upper,
                    path_str,
                    f"Published operation {m_upper} {path_str} was removed.",
                    f"Restore {m_upper} {path_str} with deprecation headers or version the route.",
                )
                continue

            b_req_params = {
                (p.get("name"), p.get("in"))
                for p in (b_op.get("parameters") or [])
                if isinstance(p, dict) and p.get("required")
            }
            for p in (h_op.get("parameters") or []):
                if isinstance(p, dict) and p.get("required"):
                    key = (p.get("name"), p.get("in"))
                    if key not in b_req_params:
                        _flag_endpoint(ep_index, m_upper, path_str)
                        add_finding(
                            "OAS-BRK-002",
                            "breaking",
                            "diff",
                            m_upper,
                            path_str,
                            f"Added new required {p.get('in')} parameter '{p.get('name')}'.",
                            "Make the parameter optional with a backward-compatible default.",
                        )

            b_body = extract_json_schema(base, b_op.get("requestBody") or {})
            h_body = extract_json_schema(head, h_op.get("requestBody") or {})
            b_req_fields = set(b_body.get("required") or [])
            h_req_fields = set(h_body.get("required") or [])
            for field in sorted(h_req_fields - b_req_fields):
                _flag_endpoint(ep_index, m_upper, path_str)
                add_finding(
                    "OAS-BRK-002",
                    "breaking",
                    "diff",
                    m_upper,
                    path_str,
                    f"Added new required requestBody field '{field}'.",
                    f"Make '{field}' optional with a server-side default or bump major API version.",
                )

            b_resps = b_op.get("responses") or {}
            h_resps = h_op.get("responses") or {}
            for code in ("200", "201"):
                if code in b_resps and code in h_resps:
                    b_r = extract_json_schema(base, b_resps[code])
                    h_r = extract_json_schema(head, h_resps[code])
                    b_props = b_r.get("properties") or {}
                    h_props = h_r.get("properties") or {}
                    for prop in sorted(set(b_props) - set(h_props)):
                        _flag_endpoint(ep_index, m_upper, path_str)
                        add_finding(
                            "OAS-BRK-003",
                            "breaking",
                            "diff",
                            m_upper,
                            path_str,
                            f"Removed response property '{prop}' from HTTP {code} payload.",
                            f"Keep '{prop}' populated until next major API deprecation window.",
                        )
                    for prop in sorted(set(b_props) & set(h_props)):
                        b_enum = set((b_props[prop] or {}).get("enum") or [])
                        h_enum = set((h_props[prop] or {}).get("enum") or [])
                        if b_enum and h_enum and (b_enum - h_enum):
                            removed = ", ".join(sorted(map(str, b_enum - h_enum)))
                            _flag_endpoint(ep_index, m_upper, path_str)
                            add_finding(
                                "OAS-BRK-003",
                                "breaking",
                                "diff",
                                m_upper,
                                path_str,
                                f"Narrowed enum on response property '{prop}' (removed: {removed}).",
                                "Preserve existing enum members to prevent client deserialization failures.",
                            )


def _flag_endpoint(ep_index: Dict[Tuple[str, str], Dict[str, Any]], method: str, path: str) -> None:
    ep = ep_index.get((method, path))
    if ep:
        ep["status"] = "breaking"
        ep["findingCount"] = int(ep.get("findingCount", 0)) + 1


def validate_lint_spec(spec: Dict[str, Any]) -> List[str]:
    """Validate a *.openapi-lint.json specification structure and values."""
    errors: List[str] = []
    if not isinstance(spec, dict):
        return ["Root JSON document must be an object."]
    if not spec.get("title"):
        errors.append("Missing required string field 'title'.")
    if spec.get("verdict") and spec["verdict"] not in VALID_VERDICTS:
        errors.append(f"Invalid verdict '{spec['verdict']}' (must be one of {sorted(VALID_VERDICTS)}).")
    score = spec.get("score")
    if score is not None and (not isinstance(score, (int, float)) or not (0 <= score <= 100)):
        errors.append("Field 'score' must be a number between 0 and 100.")
    if spec.get("theme") and spec["theme"] not in VALID_THEMES:
        errors.append(f"Invalid theme '{spec['theme']}'.")
    gates = spec.get("gates")
    if not isinstance(gates, list) or not gates:
        errors.append("Field 'gates' must be a non-empty array.")
    findings = spec.get("findings", [])
    if not isinstance(findings, list):
        errors.append("Field 'findings' must be an array.")
    else:
        for idx, f in enumerate(findings):
            if not isinstance(f, dict):
                errors.append(f"findings[{idx}] must be an object.")
                continue
            sev = f.get("severity")
            if sev not in VALID_SEVERITIES:
                errors.append(f"findings[{idx}] has invalid severity '{sev}'.")
            for req_key in ("ruleId", "message", "remediation"):
                if not f.get(req_key):
                    errors.append(f"findings[{idx}] missing '{req_key}'.")
    return errors


def render_markdown(spec: Dict[str, Any]) -> str:
    """Render a clean Markdown audit dossier from a validated lint spec."""
    lines = [
        f"# API Contract Audit: {spec['title']}",
        "",
        f"- **OpenAPI Version:** `{spec.get('specVersion', '3.1.0')}`",
        f"- **Verdict:** `{spec.get('verdict', 'PASS')}`",
        f"- **Health Score:** `{spec.get('score', 100)}/100`",
        f"- **Endpoints Audited:** `{len(spec.get('endpoints', []))}`",
        f"- **Total Findings:** `{len(spec.get('findings', []))}`",
        "",
        "## Gate Scores",
        "",
        "| Gate | Score | Status |",
        "| :--- | :---: | :---: |",
    ]
    for g in spec.get("gates", []):
        lines.append(f"| {g['label']} | {g['score']}% | {'PASS' if g.get('passed') else 'FAIL'} |")
    lines.extend(["", "## Prioritized Findings", ""])
    findings = spec.get("findings", [])
    if not findings:
        lines.append("Zero findings detected. Specification meets all contract checks.")
    else:
        lines.extend(
            [
                "| Severity | Rule | Endpoint | Summary | Remediation |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for f in findings:
            ep = f"`{f.get('method', '*')} {f.get('path', '/')}`"
            lines.append(
                f"| **{f['severity'].upper()}** | `{f['ruleId']}` | {ep} | {f['message']} | {f['remediation']} |"
            )
    lines.append("")
    return "\n".join(lines)


def _fallback_html(spec_json: str, title: str) -> str:
    """Generate a self-contained fallback HTML report if template.html is absent."""
    safe_title = html.escape(title)
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'/>"
        f"<title>{safe_title}</title>"
        "<style>body{font-family:system-ui,sans-serif;background:#0b1020;color:#e6edf7;padding:24px;}"
        "pre{background:#11182c;border:1px solid #253358;padding:16px;border-radius:10px;overflow:auto;}</style>"
        f"</head><body><h1>{safe_title}</h1><p>Compiled OpenAPI Contract Audit</p>"
        f"<pre id='out'></pre><script>const SPEC_DATA={spec_json};"
        "document.getElementById('out').textContent=JSON.stringify(SPEC_DATA,null,2);</script></body></html>"
    )


def compile_html(spec: Dict[str, Any]) -> str:
    """Inject validated lint spec JSON into template.html (or minimal fallback)."""
    spec_json = json.dumps(spec, indent=2)
    if TEMPLATE_PATH.exists():
        tpl = TEMPLATE_PATH.read_text(encoding="utf-8")
        pattern = re.compile(
            r"const\s+SPEC_DATA\s*=\s*/\*__SPEC_JSON__\*/\s*\{[\s\S]*?\};\s*\n\s*const\s+THEMES",
            re.MULTILINE,
        )
        replacement = f"const SPEC_DATA = {spec_json};\n\n    const THEMES"
        compiled, count = pattern.subn(lambda _: replacement, tpl, count=1)
        if count == 1:
            return compiled
    return _fallback_html(spec_json, spec.get("title", "OpenAPI Audit"))


def serve_file(html_path: Path) -> None:
    """Serve the compiled HTML report on localhost and open the user's browser."""
    handler = lambda *a, **kw: http.server.SimpleHTTPRequestHandler(*a, directory=str(html_path.parent), **kw)
    with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
        port = httpd.server_address[1]
        url = f"http://127.0.0.1:{port}/{html_path.name}"
        print(f"Serving at {url} (Ctrl+C to stop)")
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description="API Contract & OpenAPI Linter CLI")
    parser.add_argument("input", nargs="?", help="Path to *.openapi-lint.json spec")
    parser.add_argument("--demo", action="store_true", help="Run built-in OpenAPI v2.0->v2.1 audit demo")
    parser.add_argument("--spec", type=Path, help="Path to head OpenAPI 3.0/3.1 JSON file")
    parser.add_argument("--base", type=Path, help="Optional base OpenAPI JSON for breaking-change diff")
    parser.add_argument("--validate", action="store_true", help="Validate spec and exit without writing HTML")
    parser.add_argument("--markdown", action="store_true", help="Also emit <stem>.lint.md dossier")
    parser.add_argument("--out-dir", type=Path, default=Path("."), help="Output directory")
    parser.add_argument("--open", action="store_true", help="Serve compiled HTML locally")
    args = parser.parse_args()

    if args.demo:
        spec = lint_openapi(DEMO_HEAD_OPENAPI, DEMO_BASE_OPENAPI)
        stem = "demo-openapi-lint"
    elif args.spec:
        head_doc = json.loads(args.spec.read_text(encoding="utf-8"))
        base_doc = json.loads(args.base.read_text(encoding="utf-8")) if args.base else None
        spec = lint_openapi(head_doc, base_doc)
        stem = args.spec.stem
    elif args.input:
        in_path = Path(args.input)
        spec = json.loads(in_path.read_text(encoding="utf-8"))
        stem = in_path.name.replace(".openapi-lint.json", "").replace(".json", "")
    else:
        parser.print_help()
        return 1

    errors = validate_lint_spec(spec)
    if errors:
        for err in errors:
            print(f"[INVALID] {err}", file=sys.stderr)
        return 1

    print(
        f"[OK] {spec['title']} | verdict={spec['verdict']} | "
        f"score={spec['score']}/100 | endpoints={len(spec.get('endpoints', []))} | "
        f"findings={len(spec.get('findings', []))}"
    )
    if args.validate:
        return 0

    args.out_dir.mkdir(parents=True, exist_ok=True)
    html_out = args.out_dir / f"{stem}.openapi-lint.html"
    html_out.write_text(compile_html(spec), encoding="utf-8")
    print(f"[HTML] Wrote {html_out} ({html_out.stat().st_size:,} bytes)")

    if args.markdown:
        md_out = args.out_dir / f"{stem}.lint.md"
        md_out.write_text(render_markdown(spec), encoding="utf-8")
        print(f"[MD]   Wrote {md_out} ({md_out.stat().st_size:,} bytes)")

    if args.open:
        serve_file(html_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
