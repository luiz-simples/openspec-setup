#!/usr/bin/env bash
# Provision local AWS resources from the OpenSpec contracts (idempotent).
#
#   ./openspec/scripts/init-local-aws.sh [--dry-run] [--yes] [--root PATH]
#
# Sources of truth, in order:
#   1. openspec/contracts/resources.yaml   explicit queues/topics/buckets/tables
#   2. openspec/contracts/asyncapi/*.yaml  channels -> queue + queue-dlq + topic
#   3. openspec/contracts/openapi/*.yaml   x-s3-buckets / x-dynamodb-tables hints
#
# Endpoints always point at MiniStack, never at real AWS.
set -euo pipefail

DRY=0; ASSUME_YES=0; ROOT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --yes|-y) ASSUME_YES=1 ;;
    --root|--store) ROOT="$2"; shift ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 64 ;;
  esac
  shift
done

if [ -z "$ROOT" ]; then
  dir="$PWD"
  while [ "$dir" != "/" ]; do
    if [ -d "$dir/openspec/contracts" ]; then ROOT="$dir"; break; fi
    dir="$(dirname "$dir")"
  done
  ROOT="${ROOT:-$PWD}"
fi
CONTRACTS="$ROOT/openspec/contracts"
[ -d "$CONTRACTS" ] || { echo "FAIL no openspec/contracts under $ROOT" >&2; exit 1; }
command -v aws >/dev/null || { echo "FAIL aws CLI not installed" >&2; exit 1; }
command -v python3 >/dev/null || { echo "FAIL python3 not installed" >&2; exit 1; }

# ---- endpoint discovery -----------------------------------------------------
if [ -f "$HOME/.openspec-templates/ministack.env" ] && [ -z "${AWS_ENDPOINT_URL:-}" ]; then
  set -a; . "$HOME/.openspec-templates/ministack.env"; set +a
fi
ENDPOINT="${AWS_ENDPOINT_URL:-http://localhost:4566}"
export AWS_ACCESS_KEY_ID="${AWS_ACCESS_KEY_ID:-test}"
export AWS_SECRET_ACCESS_KEY="${AWS_SECRET_ACCESS_KEY:-test}"
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}"
export AWS_EC2_METADATA_DISABLED=true
export AWS_PAGER=""

healthy() {
  curl -sf -m 5 --cacert "${AWS_CA_BUNDLE:-/dev/null}" "$1/_ministack/health" >/dev/null 2>&1 && return 0
  curl -sfk -m 5 "$1/_ministack/health" >/dev/null 2>&1
}
if ! healthy "$ENDPOINT"; then
  for alt in http://localhost:4566 https://localhost:4566; do
    if healthy "$alt"; then ENDPOINT="$alt"; break; fi
  done
fi
healthy "$ENDPOINT" || {
  echo "FAIL MiniStack is not answering on :4566." >&2
  echo "     docker compose -f docker-compose.ministack.yml up -d" >&2
  exit 1
}

# ---- plan from contracts ----------------------------------------------------
PLAN_FILE="$(mktemp -t ospec-plan.XXXXXX)"
trap 'rm -f "$PLAN_FILE"' EXIT
python3 - "$CONTRACTS" > "$PLAN_FILE" <<'PYEOF'
import json, re, sys
from pathlib import Path

base = Path(sys.argv[1])
plan = {"queues": [], "topics": [], "buckets": [], "tables": []}


def flow(value):
    value = value.strip().strip("[]")
    return [x.strip().strip("\"'") for x in value.split(",") if x.strip()]


def block_list(lines, start, indent):
    out = []
    for line in lines[start:]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if (len(line) - len(line.lstrip())) <= indent:
            break
        if line.strip().startswith("- "):
            out.append(line.strip()[2:].strip().strip("\"'"))
        else:
            break
    return out


def add(target, item):
    if not any(e.get("name") == item["name"] for e in plan[target]):
        plan[target].append(item)


res = base / "resources.yaml"
if res.is_file():
    lines = res.read_text(encoding="utf-8", errors="replace").splitlines()
    section, entry = None, None
    for i, line in enumerate(lines):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        stripped = line.strip()
        if indent == 0 and stripped.endswith(":"):
            section, entry = stripped[:-1], None
            continue
        if indent == 2 and stripped.endswith(":"):
            target = {"queues": "queues", "topics": "topics",
                      "buckets": "buckets", "tables": "tables"}.get(section)
            entry = {"name": stripped[:-1]}
            if target:
                plan[target].append(entry)
            continue
        if entry is not None and ":" in stripped:
            key, value = stripped.split(":", 1)
            key, value = key.strip(), value.strip().strip("\"'")
            if value.startswith("["):
                entry[key] = flow(value)
            elif value in ("", "|"):
                entry[key] = block_list(lines, i + 1, indent)
            else:
                entry[key] = value.split(" #", 1)[0].strip()

async_dir = base / "asyncapi"
for f in (sorted(async_dir.glob("*.y*ml")) if async_dir.is_dir() else []):
    content = f.read_text(encoding="utf-8", errors="replace")
    pm = re.search(r"^x-producer:\s*(.+)$", content, re.M)
    producer = pm.group(1).strip().strip("\"'") if pm else ""
    head = next((i for i, l in enumerate(content.splitlines()) if re.match(r"^channels:\s*$", l)), None)
    if head is None:
        continue
    lines = content.splitlines()
    for line in lines[head + 1:]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            break
        stripped = line.strip()
        if indent == 2 and stripped.endswith(":"):
            channel = stripped[:-1].strip("\"'")
            if channel.startswith("x-"):
                continue
            queue = re.sub(r"[.:]", "-", channel)
            add("queues", {"name": queue, "producer": producer})
            add("queues", {"name": queue + "-dlq", "producer": producer, "visibility": "600"})
            add("topics", {"name": channel, "producer": producer, "subscribers": [queue]})

openapi_dir = base / "openapi"
for f in (sorted(openapi_dir.glob("*.y*ml")) if openapi_dir.is_dir() else []):
    content = f.read_text(encoding="utf-8", errors="replace")
    for pattern, target, extra in ((r"^x-s3-buckets:\s*(.*)$", "buckets", {}),
                                   (r"^x-dynamodb-tables:\s*(.*)$", "tables", {"hash": "pk"})):
        m = re.search(pattern, content, re.M)
        if m and m.group(1).strip().startswith("["):
            for name in flow(m.group(1)):
                add(target, dict({"name": name}, **extra))

print(json.dumps(plan))
PYEOF

if [ "$DRY" -eq 0 ] && [ "$ASSUME_YES" -eq 0 ]; then
  summary="$(python3 -c "import json,sys;p=json.load(open(sys.argv[1]));print('queues=%d topics=%d buckets=%d tables=%d'%(len(p['queues']),len(p['topics']),len(p['buckets']),len(p['tables'])))" "$PLAN_FILE")"
  printf 'Provision %s on %s ? [y/N] ' "$summary" "$ENDPOINT"
  read -r reply
  case "$reply" in [yY]*) ;; *) echo "aborted"; exit 130 ;; esac
fi
python3 - "$PLAN_FILE" <<'PYEOF'
import json, sys
p = json.load(open(sys.argv[1]))
print("endpoint resources: queues=%d topics=%d buckets=%d tables=%d"
      % (len(p["queues"]), len(p["topics"]), len(p["buckets"]), len(p["tables"])))
PYEOF

run() {
  if [ "$DRY" -eq 1 ]; then
    echo "  dry: $*"
    return 0
  fi
  "$@" >/dev/null 2>&1 || true
}

q_url() {
  aws --endpoint-url "$ENDPOINT" sqs get-queue-url --queue-name "$1" --query QueueUrl --output text 2>/dev/null || true
}

q_arn() {
  local url
  url="$(q_url "$1")"
  [ -n "$url" ] && [ "$url" != "None" ] || return 0
  aws --endpoint-url "$ENDPOINT" sqs get-queue-attributes --queue-url "$url" \
    --attribute-names All --query Attributes.QueueArn --output text 2>/dev/null || true
}

# RedrivePolicy must be a JSON *string* inside the attributes map, and AWS calls
# the counter maxReceiveCount. Shell quoting of nested JSON is unreliable, so the
# map is written to a file and passed as file://.
create_queue() {
  local name="$1" vis="$2" dlq_arn="$3" attrs
  attrs="$(mktemp -t ospec-attrs.XXXXXX)"
  python3 - "$vis" "$dlq_arn" > "$attrs" <<'PYEOF'
import json, sys
vis, dlq = sys.argv[1], sys.argv[2]
attrs = {"VisibilityTimeout": vis, "MessageRetentionPeriod": "1209600"}
if dlq:
    attrs["RedrivePolicy"] = json.dumps({"deadLetterTargetArn": dlq, "maxReceiveCount": 3})
json.dump(attrs, sys.stdout)
PYEOF
  run aws --endpoint-url "$ENDPOINT" sqs create-queue --queue-name "$name" --attributes "file://$attrs"
  rm -f "$attrs"
}

# ---- queues (DLQs first so the redrive ARN resolves) ------------------------
while IFS='|' read -r name vis; do
  [ -n "$name" ] || continue
  case "$name" in
    *-dlq)
      create_queue "$name" "$vis" ""
      echo "  sqs    $name (dead-letter)"
      ;;
    *)
      create_queue "$name" "$vis" "$(q_arn "$name-dlq")"
      echo "  sqs    $name -> $name-dlq"
      ;;
  esac
done < <(python3 - "$PLAN_FILE" <<'PYEOF'
import json, sys
p = json.load(open(sys.argv[1]))
for q in sorted(p["queues"], key=lambda x: (not x["name"].endswith("-dlq"), x["name"])):
    print("%s|%s" % (q["name"], q.get("visibility", "30")))
PYEOF
)

# ---- topics + subscriptions -------------------------------------------------
while IFS='|' read -r name subs; do
  [ -n "$name" ] || continue
  arn=""
  if [ "$DRY" -eq 1 ]; then
    echo "  dry: sns $name -> ${subs:-no subscribers}"
  else
    arn="$(aws --endpoint-url "$ENDPOINT" sns create-topic --name "$name" --query TopicArn --output text 2>/dev/null || true)"
    echo "  sns    $name"
  fi
  [ -n "$arn" ] || continue
  IFS=',' read -ra list <<< "$subs"
  for q in "${list[@]}"; do
    [ -n "$q" ] || continue
    # MiniStack rejects the queue URL here and wants the SQS ARN.
    qarntgt="$(q_arn "$q")"
    [ -n "$qarntgt" ] && [ "$qarntgt" != "None" ] || continue
    aws --endpoint-url "$ENDPOINT" sns subscribe --topic-arn "$arn" --protocol sqs \
      --notification-endpoint "$qarntgt" --attributes RawMessageDelivery=true >/dev/null 2>&1 \
      || echo "  WARN subscribe $name -> $q rejected"
    echo "  bind   $name -> $q"
  done
done < <(python3 - "$PLAN_FILE" <<'PYEOF'
import json, sys
p = json.load(open(sys.argv[1]))
for t in p["topics"]:
    print("%s|%s" % (t["name"], ",".join(t.get("subscribers") or [])))
PYEOF
)

# ---- buckets ----------------------------------------------------------------
while read -r name; do
  [ -n "$name" ] || continue
  if [ "$DRY" -eq 1 ] || ! aws --endpoint-url "$ENDPOINT" s3api head-bucket --bucket "$name" >/dev/null 2>&1; then
    run aws --endpoint-url "$ENDPOINT" s3api create-bucket --bucket "$name"
  fi
  echo "  s3     $name"
done < <(python3 -c "import json,sys;[print(b['name']) for b in json.load(open(sys.argv[1]))['buckets']]" "$PLAN_FILE")

# ---- dynamo tables ----------------------------------------------------------
while IFS='|' read -r name hash range; do
  [ -n "$name" ] || continue
  attrs=(AttributeName="$hash",AttributeType=S)
  schema=(AttributeName="$hash",KeyType=HASH)
  if [ -n "$range" ] && [ "$range" != "None" ]; then
    attrs=("${attrs[@]}" AttributeName="$range",AttributeType=S)
    schema=("${schema[@]}" AttributeName="$range",KeyType=RANGE)
  fi
  if [ "$DRY" -eq 1 ] || ! aws --endpoint-url "$ENDPOINT" dynamodb describe-table --table-name "$name" >/dev/null 2>&1; then
    run aws --endpoint-url "$ENDPOINT" dynamodb create-table --table-name "$name" \
      --attribute-definitions "${attrs[@]}" --key-schema "${schema[@]}" --billing-mode PAY_PER_REQUEST
  fi
  echo "  dynamo $name ($hash${range:+,$range})"
done < <(python3 - "$PLAN_FILE" <<'PYEOF'
import json, sys
p = json.load(open(sys.argv[1]))
for t in p["tables"]:
    print("%s|%s|%s" % (t["name"], t.get("hash", "pk"), t.get("range", "") or ""))
PYEOF
)

if [ "$DRY" -eq 1 ]; then
  echo "dry-run only, nothing created"
  exit 0
fi
echo
echo "ready. tests must use only:"
echo "  AWS_ENDPOINT_URL=$ENDPOINT"
echo "  AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY AWS_DEFAULT_REGION=$AWS_DEFAULT_REGION"
[ -n "${AWS_CA_BUNDLE:-}" ] && echo "  AWS_CA_BUNDLE=$AWS_CA_BUNDLE   # this MiniStack serves TLS"
exit 0
