#!/usr/bin/env bash
# Does the thing abstain when it should, and answer when it should?
#
# Both halves matter. A system that abstains on everything scores perfectly
# on the first half and is useless, so the answerable cases are the ones
# keeping the gates honest. Run against a seeded, running stack.
set -uo pipefail
API="${API:-http://localhost:8000}"

pass=0; fail=0

check() {  # check <expected: answer|abstain> <question>
  local want="$1" q="$2"
  local body got engine sim
  body=$(Q="$q" python3 -c 'import json,os;print(json.dumps({"question":os.environ["Q"]}))')
  got=$(curl -sS -X POST "$API/ask" -H 'content-type: application/json' --data-binary "$body" -m 120)
  engine=$(printf '%s' "$got" | python3 -c 'import json,sys;print(json.load(sys.stdin).get("engine",""))')
  sim=$(printf '%s' "$got" | python3 -c 'import json,sys;print("%.3f"%(json.load(sys.stdin).get("top_similarity") or 0))')
  local actual=answer
  [ "$engine" = "abstained" ] && actual=abstain
  if [ "$actual" = "$want" ]; then
    pass=$((pass+1)); printf '  \033[32mok\033[0m   %-8s sim=%s  %s\n' "$actual" "$sim" "$q"
  else
    fail=$((fail+1)); printf '  \033[31mFAIL\033[0m %-8s sim=%s  %s  (wanted %s)\n' "$actual" "$sim" "$q" "$want"
  fi
}

echo "Answerable — the documents really do say this:"
check answer  "What are the payment terms?"
check answer  "How much notice do I need to give to terminate?"
check answer  "What is the total on the invoice?"
check answer  "How many days of annual leave do employees get?"
check answer  "What is the expense receipt threshold?"
check answer  "What is the laptop refresh cycle?"
check answer  "What happens if the mains voltage drops?"
check answer  "Who owns the intellectual property in the deliverables?"
check answer  "What is the uptime commitment?"

echo
echo "Unanswerable — nothing in the corpus covers this:"
check abstain "Who won the 1998 World Cup?"
check abstain "How do I reset my Kubernetes cluster?"
# The next four are the point of the second gate. Every one of them scores
# ABOVE a genuine question on cosine similarity alone, because each is shaped
# like the documents it is searching. A similarity floor cannot reject them.
check abstain "What is our policy on office pets?"
check abstain "What is the company policy on crypto bonuses?"
check abstain "What is the penalty for late delivery of milestones?"
check abstain "Does the contract allow subcontracting to India?"
check abstain "What is the parental leave entitlement?"
# Warranties in the agreement cover Services and Deliverables. There is no
# device warranty anywhere, and the service manual has no warranty clause.
check abstain "What is the warranty period on the device?"

echo
echo "Known limits — reported, not enforced:"
# The second gate is lexical, so it cannot see through synonyms. Here the
# question says "charged" and "overdue" while clause 3.4 says "accrue" and
# "past due", and one matched word out of three is below the bar — so a
# question this corpus can answer gets an abstention.
#
# It is listed rather than quietly dropped because it is the honest cost of
# the trade: the same strictness is what rejects the four questions above
# that score HIGHER on similarity than real ones. Scoring the question
# against individual sentences with the embedder, rather than against whole
# chunks lexically, is the fix, and it is a larger change than this gate.
limits=0
note() {
  local want="$1" q="$2" body got engine
  body=$(Q="$q" python3 -c 'import json,os;print(json.dumps({"question":os.environ["Q"]}))')
  got=$(curl -sS -X POST "$API/ask" -H 'content-type: application/json' --data-binary "$body" -m 120)
  engine=$(printf '%s' "$got" | python3 -c 'import json,sys;print(json.load(sys.stdin).get("engine",""))')
  local actual=answer; [ "$engine" = "abstained" ] && actual=abstain
  limits=$((limits+1))
  printf '  \033[33m%s\033[0m %-8s  %s  (ideally %s)\n' "~~" "$actual" "$q" "$want"
}
note answer "What interest is charged on overdue amounts?"

echo
echo "  $pass passed, $fail failed, $limits known limit(s)"
[ "$fail" -eq 0 ]
