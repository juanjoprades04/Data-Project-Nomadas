#!/usr/bin/env bash
# Crea un ruleset que protege main. Requiere: gh auth login, ser admin del repo.
# Uso: ./scripts/proteger-main.sh <org>/<repo>
set -euo pipefail
REPO="${1:?Uso: $0 <org>/<repo>}"

gh api --method POST "repos/${REPO}/rulesets" --input - <<'JSON'
{
  "name": "proteger-main",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "bypass_actors": [],
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    { "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 1,
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": false,
        "require_last_push_approval": true,
        "required_review_thread_resolution": true
      } },
    { "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "required_status_checks": [
          { "context": "backend" },
          { "context": "database" },
          { "context": "frontend" },
          { "context": "docker" }
        ]
      } }
  ]
}
JSON
echo "Ruleset creado. Compruébalo en https://github.com/${REPO}/settings/rules"
