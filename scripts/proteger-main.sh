#!/usr/bin/env bash
# Protege la rama main con un ruleset de GitHub.
#
# Requiere: gh (gh auth login) y ser ADMIN del repo (en un repo personal, solo su dueño).
# Uso:
#   ./scripts/proteger-main.sh                    # repo del remote "origin"
#   ./scripts/proteger-main.sh <owner>/<repo>
#   ./scripts/proteger-main.sh <owner>/<repo> --dry-run   # solo enseña lo que haría
#
# Se puede repetir: si el ruleset "proteger-main" ya existe, lo actualiza en vez de
# crear otro.
#
# Qué exige en main:
#   - Nada de push directo, force-push ni borrar la rama.
#   - PR con 1 aprobación de otra persona, posterior al último commit
#     (si subes cambios, hay que volver a aprobar) y conversaciones resueltas.
#   - CI en verde: backend, database, frontend, docker y api, con la rama al día con main.
#   - Sin excepciones (ni para admins).
set -euo pipefail

NOMBRE="proteger-main"
CHECKS=(backend database frontend docker api)   # = nombres de los jobs de .github/workflows/ci.yml

DRY_RUN=false
REPO=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=true ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    *) REPO="$arg" ;;
  esac
done

command -v gh >/dev/null || { echo "ERROR: falta gh (https://cli.github.com)" >&2; exit 1; }
if [[ -z "$REPO" ]]; then
  REPO=$(gh repo view --json nameWithOwner --jq .nameWithOwner) \
    || { echo "ERROR: no sé qué repo es; pásalo como <owner>/<repo>" >&2; exit 1; }
fi

# Los checks tienen que existir con ese nombre; si no, ningún PR podría mergearse.
for c in "${CHECKS[@]}"; do
  grep -Eq "^  ${c}:$" "$(dirname "$0")/../.github/workflows/ci.yml" \
    || { echo "ERROR: el job '${c}' no está en .github/workflows/ci.yml" >&2; exit 1; }
done

CHECKS_JSON=$(printf '{ "context": "%s" },' "${CHECKS[@]}")
CHECKS_JSON="[${CHECKS_JSON%,}]"

CUERPO=$(cat <<JSON
{
  "name": "${NOMBRE}",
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
        "required_status_checks": ${CHECKS_JSON}
      } }
  ]
}
JSON
)

if $DRY_RUN; then
  echo "Repo: ${REPO}"
  echo "Ruleset que se aplicaría:"
  echo "$CUERPO"
  exit 0
fi

if [[ "$(gh api "repos/${REPO}" --jq .permissions.admin)" != "true" ]]; then
  echo "ERROR: tu usuario ($(gh api user --jq .login)) no es admin de ${REPO}." >&2
  echo "       Tiene que ejecutarlo el dueño del repo o un admin." >&2
  exit 1
fi

ID=$(gh api "repos/${REPO}/rulesets" --jq ".[] | select(.name == \"${NOMBRE}\") | .id" | head -n1)
if [[ -n "$ID" ]]; then
  echo "$CUERPO" | gh api --method PUT "repos/${REPO}/rulesets/${ID}" --input - >/dev/null
  echo "Ruleset '${NOMBRE}' actualizado (id ${ID})."
else
  echo "$CUERPO" | gh api --method POST "repos/${REPO}/rulesets" --input - >/dev/null
  echo "Ruleset '${NOMBRE}' creado."
fi

# Comprobación: lo que GitHub aplica ahora mismo a main.
echo
echo "Reglas activas en main:"
gh api "repos/${REPO}/rules/branches/main" --jq '.[] |
  if .type == "pull_request" then
    "  - pull_request: \(.parameters.required_approving_review_count) aprobación(es), conversaciones resueltas: \(.parameters.required_review_thread_resolution)"
  elif .type == "required_status_checks" then
    "  - checks obligatorios: \([.parameters.required_status_checks[].context] | join(", "))"
  else "  - \(.type)" end'
echo
echo "Compruébalo también en https://github.com/${REPO}/settings/rules"
