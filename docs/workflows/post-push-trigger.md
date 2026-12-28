# Git Post-Push Hook Script (`post-push-trigger.sh`)

This document describes [`ansible/scripts/post-push-trigger.sh`](../../ansible/scripts/post-push-trigger.sh), a POSIX shell hook that triggers a Gitea Actions workflow via the REST API after pushing changes.

---

## 1. Overview

Designed to run as a `post-push` or `post-commit` hook, the script dispatches a workflow (default: [`pull-docker-compose.yml`](../../workflows/.gitea/workflows/pull-docker-compose.yml)) to Gitea Actions.

---

## 2. Environment Variables & Token Discovery

- `GITEA_URL`: Gitea base URL (default: `http://gitea.lab`)
- `REPO_OWNER`: Organization or owner (default: `OpenLabOps`)
- `REPO_NAME`: Workflows repository name (default: `openlab-workflows`)
- `WORKFLOW_FILE`: Target workflow filename (default: `pull-docker-compose.yml`)
- `GITEA_TOKEN`: Optional direct API token (recommended: `ci-bot` token scoped to `["write:repository", "read:organization"]`)

### Preferred Token Location
Store the restricted `ci-bot` token with mode `0600` in `/usr/local/etc/openlab/.gitea_token` (or pass via `GITEA_TOKEN`). Legacy `~/.gitea_token` paths are deprecated and cleaned automatically by `deploy-ops-tools.yml`.

---

## 3. Execution Flow

```mermaid
flowchart TD
    Start["Run post-push-trigger.sh"] --> CheckToken{"Check Gitea Token"}
    CheckToken -- "Missing" --> Fail["Print error and exit 1"]
    CheckToken -- "Found" --> DispatchAPI["POST /api/v1/repos/{owner}/{repo}/actions/workflows/{workflow}/dispatches"]
    DispatchAPI --> CheckHTTP{"HTTP Status"}
    CheckHTTP -- "200 / 201 / 204" --> Success["Dispatched successfully"]
    CheckHTTP -- "Other" --> Warn["Print HTTP status code"]
```

---

## 4. Usage

```bash
ln -sf /path/to/ansible/scripts/post-push-trigger.sh .git/hooks/post-push
chmod +x .git/hooks/post-push

# Manual test
WORKFLOW_FILE=pull-docker-compose.yml ./ansible/scripts/post-push-trigger.sh
```
