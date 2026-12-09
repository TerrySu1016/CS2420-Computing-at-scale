#!/usr/bin/env bash
set -Eeuo pipefail
LC_ROOT=/opt/cc-research/lc-20261201-seed2/hwroot
cat > "$LC_ROOT/etc/apt/sources.list" <<'EOF'
deb http://archive.ubuntu.com/ubuntu noble main universe
deb http://archive.ubuntu.com/ubuntu noble-updates main universe
EOF
cp -L /etc/resolv.conf "$LC_ROOT/etc/resolv.conf"
chroot "$LC_ROOT" apt-get update -qq
chroot "$LC_ROOT" apt-get install -y -qq --no-install-recommends yosys=0.33-5build2
sha256sum "$LC_ROOT/usr/bin/yosys" "$LC_ROOT/usr/bin/yosys-abc"
