#!/bin/bash
# Apply the GitHub settings this template expects, one approved step at a time
# (issue #16).
#
#   bash scripts/admin/github_settings.sh [--repo OWNER/NAME] [--login LOGIN] MODE
#
# MODE is one of:
#   plan            print every command the steps would run, and change nothing
#   check           read the live settings and report each one as ok or DRIFT
#                   (exit 1 on any drift); changes nothing
#   apply STEP...   run the named steps, printing each command first; there is
#                   no "all": name the steps you approved
#   report          read-only: org two-factor status, members and outside
#                   collaborators without it, apps installed on every
#                   repository, and the settings only the web page can change
#
# The steps, in the order a new project applies them:
#   labels      every label in .github/labels.yml (gh label create --force)
#   variables   DESK_REVIEWERS and AGENT_TRIGGER_USERS set to LOGIN
#   merge       merge commits only, delete merged branches, offer "Update
#               branch", no auto-merge
#   actions     actions must be pinned to a full commit SHA; the workflow
#               token is read-only by default and cannot approve pull requests
#   dependabot  vulnerability alerts and automated security updates on
#   ruleset     .github/rulesets/main.json on the default branch: pull request
#               required, the merge checks required, no force-push, no
#               deletion, no bypass (created, or updated by name)
#
# --repo defaults to the repository of the current folder, and --login to the
# account gh is signed in as. Run it yourself: it needs admin rights on the
# repository, and the owner approves each step (CLAUDE.md, "a named human signs
# every merge"; the same holds for the rules a merge has to pass).

set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
LABELS="$ROOT/.github/labels.yml"
RULESET="$ROOT/.github/rulesets/main.json"
RULESET_NAME=main
STEPS="labels variables merge actions dependabot ruleset"

REPO=""
LOGIN=""
MODE=""
ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO=${2:?--repo needs OWNER/NAME}; shift 2 ;;
    --login) LOGIN=${2:?--login needs a GitHub login}; shift 2 ;;
    -h | --help) sed -n '2,32p' "$0"; exit 0 ;;
    -*) echo "Unknown option: $1" >&2; exit 2 ;;
    *) if [ -z "$MODE" ]; then MODE=$1; else ARGS+=("$1"); fi; shift ;;
  esac
done

case "$MODE" in
  plan | check | report) [ ${#ARGS[@]} -eq 0 ] || { echo "$MODE takes no steps" >&2; exit 2; } ;;
  apply)
    [ ${#ARGS[@]} -gt 0 ] || { echo "apply needs the steps you approved: $STEPS" >&2; exit 2; }
    for step in "${ARGS[@]}"; do
      case " $STEPS " in *" $step "*) ;; *) echo "Unknown step: $step (steps: $STEPS)" >&2; exit 2 ;; esac
    done ;;
  *) echo "Usage: github_settings.sh [--repo OWNER/NAME] [--login LOGIN] plan|check|apply STEP...|report" >&2; exit 2 ;;
esac

if [ -z "$REPO" ]; then REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner); fi
ORG=${REPO%%/*}

# Print a command; run it only in apply mode.
run() {
  printf '  $'
  printf ' %q' "$@"
  printf '\n'
  if [ "$MODE" = apply ]; then "$@"; fi
}

labels() {
  local line name="" color="" desc=""
  while IFS= read -r line; do
    case "$line" in
      "- name: "*) name=${line#- name: } ;;
      "  color: "*) color=${line#  color: }; color=${color//\"/} ;;
      "  description: "*)
        desc=${line#  description: }; desc=${desc#\"}; desc=${desc%\"}
        run gh label create "$name" --repo "$REPO" --color "$color" --description "$desc" --force ;;
    esac
  done < "$LABELS"
}

variables() {
  if [ -z "$LOGIN" ]; then LOGIN=$(gh api user -q .login); fi
  run gh variable set DESK_REVIEWERS --repo "$REPO" --body "$LOGIN"
  run gh variable set AGENT_TRIGGER_USERS --repo "$REPO" --body "$LOGIN"
}

merge() {
  run gh api -X PATCH "repos/$REPO" --silent \
    -F allow_merge_commit=true -F allow_squash_merge=false -F allow_rebase_merge=false \
    -F allow_auto_merge=false -F delete_branch_on_merge=true -F allow_update_branch=true
}

actions() {
  run gh api -X PUT "repos/$REPO/actions/permissions" --silent \
    -F enabled=true -f allowed_actions=all -F sha_pinning_required=true
  run gh api -X PUT "repos/$REPO/actions/permissions/workflow" --silent \
    -f default_workflow_permissions=read -F can_approve_pull_request_reviews=false
}

dependabot() {
  run gh api -X PUT "repos/$REPO/vulnerability-alerts" --silent
  run gh api -X PUT "repos/$REPO/automated-security-fixes" --silent
}

ruleset_id() {
  gh api "repos/$REPO/rulesets" -q ".[] | select(.name == \"$RULESET_NAME\") | .id" 2>/dev/null || true
}

ruleset() {
  local id
  id=$(ruleset_id)
  if [ -n "$id" ]; then
    run gh api -X PUT "repos/$REPO/rulesets/$id" --silent --input "$RULESET"
  else
    run gh api -X POST "repos/$REPO/rulesets" --silent --input "$RULESET"
  fi
}

DRIFT=0
expect() {  # expect WHAT WANT GOT
  if [ "$3" = "$2" ]; then
    printf '  ok     %s: %s\n' "$1" "$3"
  else
    printf '  DRIFT  %s: %s (want %s)\n' "$1" "${3:-<none>}" "$2"
    DRIFT=1
  fi
}

check() {
  local got name missing="" id
  got=$(gh api "repos/$REPO" -q '[.allow_merge_commit, .allow_squash_merge, .allow_rebase_merge, .allow_auto_merge, .delete_branch_on_merge, .allow_update_branch] | map(tostring) | join(" ")')
  expect "merge commit, squash, rebase, auto-merge, delete branch, update branch" "true false false false true true" "$got"
  got=$(gh api "repos/$REPO/actions/permissions" -q '[.enabled, .allowed_actions, .sha_pinning_required] | map(tostring) | join(" ")')
  expect "actions enabled, allowed, SHA pinning required" "true all true" "$got"
  got=$(gh api "repos/$REPO/actions/permissions/workflow" -q '[.default_workflow_permissions, .can_approve_pull_request_reviews] | map(tostring) | join(" ")')
  expect "workflow token, may approve pull requests" "read false" "$got"
  if gh api "repos/$REPO/vulnerability-alerts" --silent 2>/dev/null; then got=on; else got=off; fi
  expect "Dependabot alerts" on "$got"
  got=$(gh api "repos/$REPO/automated-security-fixes" -q .enabled 2>/dev/null || echo false)
  expect "Dependabot security updates" true "$got"
  for name in DESK_REVIEWERS AGENT_TRIGGER_USERS; do
    got=$(gh variable get "$name" --repo "$REPO" 2>/dev/null || true)
    expect "variable $name is set" yes "$([ -n "$got" ] && echo yes)"
  done
  got=$(gh label list --repo "$REPO" --limit 200 --json name -q '.[].name')
  while IFS= read -r name; do
    printf '%s\n' "$got" | grep -qxF "$name" || missing="$missing $name"
  done < <(sed -n 's/^- name: //p' "$LABELS")
  expect "labels of .github/labels.yml missing" "none" "${missing:-none}"
  id=$(ruleset_id)
  if [ -z "$id" ]; then
    expect "ruleset $RULESET_NAME" present ""
  else
    got=$(gh api "repos/$REPO/rulesets/$id" | python3 -I "$ROOT/scripts/admin/ruleset_diff.py" "$RULESET")
    expect "ruleset $RULESET_NAME matches .github/rulesets/main.json" same "$got"
  fi
  [ "$DRIFT" -eq 0 ]
}

report() {
  local got
  echo "Organization $ORG"
  got=$(gh api "orgs/$ORG" -q .two_factor_requirement_enabled 2>/dev/null || echo unknown)
  echo "  two-factor authentication required: $got"
  echo "  members without two-factor authentication:"
  gh api "orgs/$ORG/members?filter=2fa_disabled&per_page=100" --paginate -q '.[].login' 2>/dev/null | sed 's/^/    /' || echo "    (needs an owner of the organization)"
  echo "  outside collaborators without two-factor authentication:"
  gh api "orgs/$ORG/outside_collaborators?filter=2fa_disabled&per_page=100" --paginate -q '.[].login' 2>/dev/null | sed 's/^/    /' || echo "    (needs an owner of the organization)"
  echo "  apps installed on every repository of the organization:"
  gh api "orgs/$ORG/installations?per_page=100" --paginate -q '.installations[] | select(.repository_selection == "all") | .app_slug' 2>/dev/null | sed 's/^/    /' || echo "    (needs an owner of the organization)"
  cat <<'TEXT'

Settings only the web page changes (see scripts/admin/README.md):
  - Require two-factor authentication: organization Settings > Authentication
    security. Members and outside collaborators without it are REMOVED at once,
    so warn them first and give them a date.
  - Narrow each app above to the repositories it needs: organization Settings >
    GitHub Apps > Configure > Only select repositories.
  - Secret scanning and push protection on a private repository need GitHub
    Secret Protection, a paid add-on; a public repository has them free.
TEXT
}

echo "Repository $REPO ($MODE)"
case "$MODE" in
  plan)
    for step in $STEPS; do echo "[$step]"; "$step"; done
    echo "Plan only: nothing was changed." ;;
  apply)
    for step in "${ARGS[@]}"; do echo "[$step]"; "$step"; done ;;
  check) check ;;
  report) report ;;
esac
