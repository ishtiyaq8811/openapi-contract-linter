# 🛡️ API Contract & OpenAPI Linter

> **Audit REST API specifications against OpenAPI 3.0/3.1 standards, catch breaking schema diffs before release, and compile interactive 60fps HTML5 Canvas contract reports and Markdown dossiers — 100% offline with zero pip dependencies or external AI API keys.**

[![Track](https://img.shields.io/badge/Track-Medium_Utility-00C2FF?style=flat-square)](#)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero_Pip_Deps-10B981?style=flat-square)](#)
[![OpenAPI](https://img.shields.io/badge/OpenAPI-3.0_%26_3.1-7C3AED?style=flat-square)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B?style=flat-square)](LICENSE)

---

## 🌟 Capabilities

- **Deterministic OpenAPI 3.0 & 3.1 Linter (`--spec`):** Validates specification metadata, JSON Pointer `$ref` integrity, unique `operationId`s, REST path hygiene, error response coverage, and object schema typing.
- **Breaking-Change Diff Engine (`--base`):** Compares base and head OpenAPI specs to flag removed endpoints, newly required request fields, removed `2xx` response properties, and narrowed enum values.
- **Security & Auth Hygiene:** Audits `components.securitySchemes` and ensures mutating endpoints (`POST`, `PUT`, `PATCH`, `DELETE`) enforce authentication (with smart exemptions for `/health` and `/auth/*`).
- **60fps Interactive Contract Visualizer:** Standalone `.openapi-lint.html` report featuring animated verification gate packets, endpoint matrix filtering, severity breakdown, 4 visual themes, and optional procedural Web Audio chimes.
- **Structured Markdown Dossier (`--markdown`):** Emits `.lint.md` executive audit tables ready for PR comments, CI summaries, or release notes.
- **Multi-Platform AI Skill:** Works natively in Claude Code, Google Antigravity, Google Gemini, and ChatGPT / Custom GPTs.

---

## 🚀 Quickstart

### 1. Run the Built-In Reference Demo
```bash
python build.py --demo --markdown
```
Generates `demo-openapi-lint.openapi-lint.html` and `demo-openapi-lint.lint.md`.

### 2. Lint Your OpenAPI Specification
```bash
python build.py --spec path/to/openapi.json --markdown
```

### 3. Detect Breaking Changes Against a Baseline
```bash
python build.py --spec openapi-v2.json --base openapi-v1.json --markdown
```

### 4. Validate a Pre-Built Lint Spec
```bash
python build.py my-api.openapi-lint.json --validate
```

---

## 📦 Package Structure

```text
openapi-contract-linter/
├── SKILL.md        # All-in-one AI skill spec, rule catalog, schema & platform adapters
├── build.py        # Zero-dependency Python CLI OpenAPI linter, diff engine & compiler
├── template.html   # Standalone 60fps HTML5 Canvas contract visualizer & audio engine
└── README.md       # Documentation, quickstart, and creator ecosystem
```

---

## 🏛️ Creator Ecosystem & Official Stores

Built by **HASSAN STUDIO** — *DIGITAL LEARNING • ONLINE BUSINESS • GROWTH*

- [![Agensi Store](https://img.shields.io/badge/Agensi-Store-7928CA?style=for-the-badge&logo=codefactor&logoColor=white)](https://agensi.io/creators/ishtiyaq) — Browse and install our premium 60fps interactive motion engines, AI agent directors, and developer utilities.
- [![Agent Alley](https://img.shields.io/badge/Agent_Alley-Marketplace-00F0FF?style=for-the-badge)](https://agentalley.io) — Explore vetted community agent skills, automated workflows, and creator tools.
- [![Hassan Studio Courses](https://img.shields.io/badge/Hassan_Studio-Premium_Courses-FF007F?style=for-the-badge&logo=hotjar&logoColor=white)](https://waqaram.com/s/hassan-studio) — Master cutting-edge AI development, design engineering, and practical tech workflows with our comprehensive video courses.

---

## 📜 License

MIT License — Free for personal and commercial engineering workflows.
