#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"

context=sydney.json
policies=("$(cat allow.json)")
extra=()
case "${1:-baseline}" in
  baseline) ;;
  wrong-region) context=virginia.json ;;
  deny) policies+=("$(cat deny.json)") ;;
  boundary) extra+=(--permissions-boundary-policy-input-list "$(cat boundary.json)") ;;
  *) echo 'Use: bash simulate.sh baseline|wrong-region|deny|boundary [details]' >&2; exit 2 ;;
esac

query='EvaluationResults[].ResourceSpecificResults[].{Resource:EvalResourceName,Decision:EvalResourceDecision}'
output=table
if [[ "${2:-}" == details ]]; then
  query='EvaluationResults[].ResourceSpecificResults[] | [?contains(EvalResourceName, `/private/`)].{Resource:EvalResourceName,Decision:EvalResourceDecision,Matched:MatchedStatements,Boundary:PermissionsBoundaryDecisionDetail,MissingContext:MissingContextValues}'
  output=json
fi

aws iam simulate-custom-policy \
  --policy-input-list "${policies[@]}" \
  --action-names s3:GetObject \
  --resource-arns arn:aws:s3:::example-lab-bucket/public/demo.txt \
                  arn:aws:s3:::example-lab-bucket/private/demo.txt \
  --context-entries "file://$context" \
  "${extra[@]}" \
  --query "$query" --output "$output" --no-cli-pager
