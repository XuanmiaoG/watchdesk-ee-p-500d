#!/usr/bin/env bash
set -euo pipefail
BASE=/mnt/ssd/watchdesk
ROOT=/mnt/ssd/watchdesk-fast
if [[ ! -d "$ROOT" ]]; then sudo -n install -d -o "$(id -un)" -g "$(id -gn)" "$ROOT"; fi
mkdir -p "$ROOT/bin" "$ROOT/cache/helm" "$ROOT/logs" "$ROOT/oncall_eval/.runtime"
rsync -a --exclude=.venv --exclude=results --exclude=logs --exclude=__pycache__ "$BASE/SREGym/" "$ROOT/SREGym/"
ln -sfn "$BASE/SREGym/.venv" "$ROOT/SREGym/.venv"
for tool in kind kubectl helm-real; do ln -sfn "$BASE/bin/$tool" "$ROOT/bin/$tool"; done
cat > "$ROOT/bin/helm" <<'HELM'
#!/usr/bin/env bash
ROOT=/mnt/ssd/watchdesk-fast
export HELM_CONFIG_HOME="$ROOT/cache/helm/config"
export HELM_CACHE_HOME="$ROOT/cache/helm/cache"
export HELM_DATA_HOME="$ROOT/cache/helm/data"
exec "$ROOT/bin/helm-real" "$@"
HELM
chmod +x "$ROOT/bin/helm"
rsync -a "$BASE/cache/helm/" "$ROOT/cache/helm/"
rsync -a --exclude=.runtime --exclude=__pycache__ "$BASE/oncall_eval/" "$ROOT/oncall_eval/"
install -m 600 "$BASE/oncall_eval/.runtime/relay.token" "$ROOT/oncall_eval/.runtime/relay.token"
cat > "$ROOT/ports.env" <<'PORTS'
export API_PORT=8100
export MCP_SERVER_PORT=10054
export K8S_PROXY_PORT=17443
export KIND_CLUSTER_NAME=eep500d-fast
PORTS
export PATH="$ROOT/bin:$PATH"
export KUBECONFIG="$ROOT/kubeconfig"
export KIND_CLUSTER_NAME=eep500d-fast
export SREGYM_CACHE_DIR="$ROOT/cache/sregym"
cd "$ROOT/SREGym"
if ! kind get clusters | grep -qx eep500d-fast; then bash kind/setup_kind_cluster.sh; fi
kubectl get nodes
