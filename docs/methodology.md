---
id: methodology
title: Antigravity Vibe Coding & AI SRE
sidebar_position: 5
---

# Antigravity Vibe Coding & AI-Assisted SRE

**OpenLabOps** was built from the ground up using **Google Antigravity (AGY) Vibe Coding**—a structured human-AI engineering workflow where the human architect defines hard invariants and design intent, and AI coding agents execute implementation, testing, and verification inside strict guardrails.

---

## 1. The Human-AI Collaboration Model

Traditional "vibe coding" often breaks down on infrastructure projects due to dependency sprawl, drifting conventions, and skipped tests. OpenLabOps solves this with three mechanisms:

### A. Machine-Enforced Engineering Contract (`AGENTS.md`)
Instead of relying on ad-hoc chat prompts, all architectural rules are codified in `AGENTS.md` as non-negotiable invariants:
* **Zero External Dependencies (`[INV-01]`)**: Forces AI to write pure Python 3 stdlib code.
* **Zero Plaintext Keys (`[INV-02]`)**: Blocks AI from ever generating or committing hardcoded secrets.
* **Production-Tool Verification (`[INV-09]`)**: Forbids mock-only bypasses or swallowed exceptions in tests; AI must prove changes against real Docker/Dagger sandboxes.

### B. Spec-First Three-Stage Pipeline (`[INV-10]`)

```mermaid
flowchart LR
    I["1. Design Intent<br/>Requirements & Architecture"] -->|"Document"| D["2. Formal Specs<br/>docs/ + AGENTS.md + schema/*.cue<br/>cue vet Validation"]
    D -->|"Implement"| C["3. Code & Playbooks<br/>engine/ + tools/ + ansible/"]
    C -->|"Verify"| T["4. Real Sandbox<br/>unittest + Dagger DinD + DR Drill"]
```

1. **Design Intent Capture**: Architectural requirements and safety constraints are defined upfront before writing code.
2. **Spec & Schema Alignment**: The AI first aligns formal `docs/`, `AGENTS.md`, and `schema/*.cue` (verified with `cue vet ./schema/`).
3. **Implementation & Real Verification**: Only after specs are aligned does the AI edit Python/Ansible code and run real unit, CUE, and Dagger E2E tests.

---

## 2. Empowering AI SRE Agents Within Hard Boundaries

Because OpenLabOps enforces hard security and blast-radius boundaries at the architecture level, you can safely integrate AI SRE assistants without giving them unchecked root or SSH key access.

### Practical AI SRE Workflows Inside Hard Boundaries

1. **Fleet Health & Security Triage (Read-Only)**:
   * `lab-status --json` — Structured JSON health telemetry (including `lab-git-watch` HOLD states) for every managed node.
   * `lab-status -a` — Live `authorized_keys` fingerprint audit to detect unauthorized keys.
   * `node-information/node_<hostname>.json` — Inspect live RAM, disks, running containers, and listening ports before proposing changes.
2. **CI/CD Failure Diagnosis**:
   * `lab-tools --plain inspect-run <ID>` — Pulls full Gitea Actions job logs without requiring a TTY or raw SSH access to the runner.
3. **Audited Remediation Dispatch**:
   * AI SRE agents trigger pre-approved GitOps workflows via `lab-setup -s <step>`, `lab-upgrade`, or `lab-ssh --rotate-ansible` (`ci-bot` token).
   * Because `ci-bot` is **physically barred** from modifying `openlab-operations`, an AI SRE agent cannot rewrite Ansible playbooks or exfiltrate private keys (`openlab-secrets`).
4. **Pre-Flight Schema Guardrails**:
   * Any manifest or network change proposed by an AI agent must pass `cue vet ./schema/` before `lab-diff` / `lab-apply` can render downstream configs, while `lab-boot-sync` and persistence-first key rotation guarantee human administrators are never locked out.
