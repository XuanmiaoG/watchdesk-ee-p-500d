#!/usr/bin/env bash
set -euo pipefail
ROOT=/mnt/ssd/watchdesk
mkdir -p "$ROOT/bin" "$ROOT/cache" "$ROOT/logs"
export PATH="$ROOT/bin:$HOME/.local/bin:$PATH"
export UV_CACHE_DIR="$ROOT/cache/uv"
# Dependencies stay under the dedicated experiment directory.
if ! command -v uv >/dev/null; then
  curl -fsSL https://github.com/astral-sh/uv/releases/download/0.11.8/uv-x86_64-unknown-linux-gnu.tar.gz | tar -xz -C "$ROOT/bin" --strip-components=1 uv-x86_64-unknown-linux-gnu/uv
fi
if ! command -v kind >/dev/null; then curl -fsSL https://kind.sigs.k8s.io/dl/v0.30.0/kind-linux-amd64 -o "$ROOT/bin/kind"; chmod +x "$ROOT/bin/kind"; fi
if ! command -v kubectl >/dev/null; then curl -fsSL https://dl.k8s.io/release/v1.32.5/bin/linux/amd64/kubectl -o "$ROOT/bin/kubectl";chmod +x "$ROOT/bin/kubectl";fi
if ! command -v helm >/dev/null;then curl -fsSL https://get.helm.sh/helm-v4.0.0-linux-amd64.tar.gz | tar -xz -C "$ROOT/bin" --strip-components=1 linux-amd64/helm;fi
sudo -n setfacl -m "u:$(id -un):rw" /var/run/docker.sock
sudo -n sysctl -w fs.inotify.max_user_instances=1024 fs.inotify.max_user_watches=1048576
cd "$ROOT/SREGym"
git submodule update --init --recursive
uv sync --frozen --python 3.12 > "$ROOT/logs/uv-sync.log" 2>&1
export KUBECONFIG="$ROOT/kubeconfig"
export KIND_CLUSTER_NAME=eep500d
export SREGYM_CACHE_DIR="$ROOT/cache/sregym"
if ! kind get clusters | grep -qx eep500d; then bash kind/setup_kind_cluster.sh; fi
kubectl get nodes
