#!/bin/bash
set -euo pipefail
#=============================================================
# diy-part1.sh — feeds 更新前执行
# 用途：添加第三方插件源
#=============================================================

# 保留官方发行标签固定的全部 feeds，包括提供 Go 1.27.5 的 packages。
# Passwall 必须优先于同名官方包，LuCI 与核心分别固定到已核对的源码。
sed -i '/^src-git passwall_\(luci\|packages\) /d' feeds.conf.default
sed -i '1i src-git passwall_luci https://github.com/Openwrt-Passwall/openwrt-passwall.git^e4b4564e867e170708c122ab21481b4966401afd' feeds.conf.default
sed -i '1i src-git passwall_packages https://github.com/Openwrt-Passwall/openwrt-passwall-packages.git^d3230c7645d8f046039c84161c9384ae81a294f2' feeds.conf.default
echo ""
echo ">>> diy-part1.sh: 第三方 feeds 已添加"
echo "==========================================="
cat feeds.conf.default
echo "==========================================="
