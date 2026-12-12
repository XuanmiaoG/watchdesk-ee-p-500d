#!/usr/bin/env bash
set -euo pipefail
ROOT=/mnt/ssd/watchdesk
mkdir -p "$ROOT/cache/helm/config" "$ROOT/cache/helm/cache" "$ROOT/cache/helm/data"
if [ ! -e "$ROOT/bin/helm-real" ]; then mv "$ROOT/bin/helm" "$ROOT/bin/helm-real"; fi
cat > "$ROOT/bin/helm" <<'EOF'
#!/usr/bin/env bash
export HELM_CONFIG_HOME=/mnt/ssd/watchdesk/cache/helm/config
export HELM_CACHE_HOME=/mnt/ssd/watchdesk/cache/helm/cache
export HELM_DATA_HOME=/mnt/ssd/watchdesk/cache/helm/data
exec /mnt/ssd/watchdesk/bin/helm-real "$@"
EOF
chmod +x "$ROOT/bin/helm"
"$ROOT/bin/helm" repo add grafana https://grafana.github.io/helm-charts
