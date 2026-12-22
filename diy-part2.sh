#!/bin/bash
set -euo pipefail

repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# 只改变新生成无线接口的默认值，不覆盖保留的无线配置。
patch --batch --forward --fuzz=0 -p1 < "$repo_dir/patches/openwrt/100-enable-default-wifi.patch"
bash "$repo_dir/scripts/prepare-packages.sh"

#=============================================================
# diy-part2.sh — 自定义配置加载后执行
# 用途：修改默认设置（主机名、时区、IP 等）
#=============================================================

# 修改默认 LAN IP 为 192.168.2.1
sed -i 's/192\.168\.1\.1/192.168.2.1/g' package/base-files/files/bin/config_generate

# 使用 UCI 设置默认值，避免修改 config_generate 中的 shell 语法。
mkdir -p package/base-files/files/etc/uci-defaults
cat > package/base-files/files/etc/uci-defaults/99-r619ac-defaults <<'EOF'
#!/bin/sh
uci -q batch <<'UCI'
set system.@system[0].hostname='R619AC'
set system.@system[0].timezone='CST-8'
set system.@system[0].zonename='Asia/Shanghai'
set luci.main.lang='zh_cn'
set luci.main.mediaurlbase='/luci-static/bootstrap'
set luci.languages.zh_cn='简体中文 (Simplified Chinese)'
commit system
commit luci
UCI
exit 0
EOF

# 仅更新三个包的源码和规则数据，不切换整个 Passwall 软件包源。
patch --batch --forward --fuzz=0 -p1 -d feeds/passwall_packages < "$repo_dir/patches/passwall/100-core-and-geodata.patch"

# Xray 26.11.9 的 go.mod 要求 Go 1.27，使用官方 feed 的原生多版本工具链。
test -f feeds/packages/lang/golang/golang1.27/Makefile
sed -i 's/^GO_DEFAULT_VERSION:=.*/GO_DEFAULT_VERSION:=1.27/' feeds/packages/lang/golang/golang-values.mk

# 强制选择 Passwall 配套核心，防止同名包落到官方版本。
rm -rf feeds/packages/net/xray-core
rm -rf package/feeds/packages/xray-core
./scripts/feeds install -p passwall_packages -f xray-core smartdns

# SmartDNS 的 LuCI 沿用官方 feed；Lucky 单独固定到作者仓库。
clone_at() {
  local url="$1" revision="$2" destination="$3"
  test ! -e "$destination"
  git init -q "$destination"
  git -C "$destination" remote add origin "$url"
  git -C "$destination" fetch --depth=1 origin "$revision"
  git -C "$destination" checkout -q --detach FETCH_HEAD
}

clone_at https://github.com/gdy666/luci-app-lucky.git \
  6a45642e369c70d8eb4ecb7aba092e2787d42dfb package/lucky

# 固定 R619AC 的 ARMv7 核心包校验值，避免上游默认跳过校验。
sed -i 's/^PKG_HASH:=skip$/PKG_HASH:=34761465b4b88f6a3f19c2190d68ca3bf963d9d347ed0bcd2f8a46a73c31ea09/' \
  package/lucky/lucky/Makefile
# 仅修改镜像内的默认配置，沿用旧目录；保留配置升级不覆盖用户开关。
sed -i -e "s/option enabled '1'/option enabled '0'/" \
  -e "s|option configdir '/etc/config/lucky.daji'|option configdir '/etc/lucky'|" \
  package/lucky/lucky/files/luckyuci

# 翻译由同一份 Passwall 源码编译成原生 APK，不在开机时下载或安装 IPK。
test -s feeds/passwall_luci/luci-app-passwall/po/zh_Hans/passwall.po

echo ">>> diy-part2.sh: 默认配置已修改"
echo "    主机名: R619AC"
echo "    时区: CST-8 (中国)"
echo "    LAN IP: 192.168.2.1"
