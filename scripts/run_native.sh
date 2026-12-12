#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ -f "$ROOT/ports.env" ]]; then source "$ROOT/ports.env"; fi
export PATH="$ROOT/bin:$HOME/.local/bin:$PATH"
export UV_CACHE_DIR="$ROOT/cache/uv"
export KUBECONFIG="$ROOT/kubeconfig"
export SREGYM_CACHE_DIR="$ROOT/cache/sregym"
export SREGYM_AGENT_REGISTRY="$ROOT/agents.json"
export JUDGE_API_BASE=http://127.0.0.1:18762/v1
export JUDGE_API_KEY
JUDGE_API_KEY=$(cat "$ROOT/oncall_eval/.runtime/relay.token")
cd "$ROOT/SREGym"
exec .venv/bin/python main.py --agent "${2:-oncall}" --model gpt-5.6-luna --judge-model openai/gpt-5.6-luna --judge-backend api --internet-access open --profile full --problem "$1" --n-attempts "${3:-1}" --agent-timeout 1800
