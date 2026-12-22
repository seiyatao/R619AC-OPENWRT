import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
BASH = os.environ.get("OPENWRT_TEST_BASH") or shutil.which("bash")


@unittest.skipUnless(BASH, "需要 Bash")
class BuildChecksTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="r619ac-checks-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = (REPO / ".config").read_text(encoding="utf-8")
        self.config += "\nCONFIG_USE_APK=y\nCONFIG_arm_v7=y\n"
        self.write(".config", self.config)
        self.write("target/linux/ipq40xx/Makefile", "KERNEL_PATCHVER:=6.12\n")
        self.write("target/linux/generic/kernel-6.12",
                   "LINUX_VERSION-6.12 = .122\n"
                   "LINUX_KERNEL_HASH-6.12.122 = 9996dbb27157f37ead16b49d64fef540a5a49e87165aeb129dd088d1dfc18f3a\n")
        self.write("feeds/packages/lang/golang/golang-values.mk", "GO_DEFAULT_VERSION:=1.27\n")
        self.write("feeds/packages/lang/golang/golang1.27/Makefile", "GO_VERSION_PATCH:=5\n")
        self.write("feeds/passwall_luci/luci-app-passwall/Makefile", "PKG_VERSION:=26.12.13\nPKG_RELEASE:=1\n")
        self.write("package/feeds/passwall_packages/xray-core/Makefile", "PKG_VERSION:=26.11.9\n")
        self.write("package/feeds/passwall_packages/smartdns/Makefile", "PKG_VERSION:=48.5\n")
        self.write("feeds/passwall_packages/v2ray-geodata/Makefile",
                   "GEOIP_VER:=202612170015\nGEOSITE_VER:=202612212203\n")
        self.write("feeds/passwall_luci/luci-app-passwall/po/zh_Hans/passwall.po", 'msgid "test"\n')
        self.write("package/lucky/lucky/Makefile",
                   "PKG_HASH:=34761465b4b88f6a3f19c2190d68ca3bf963d9d347ed0bcd2f8a46a73c31ea09\n")
        self.write("package/lucky/lucky/files/luckyuci",
                   "config lucky\n  option enabled '0'\n  option configdir '/etc/lucky'\n")
        self.write("package/lucky/luci-app-lucky/po/zh_Hans/lucky.po", 'msgid "test"\n')
        self.write("feeds/packages/net/samba4/Makefile",
                   "PKG_VERSION:=4.22.11\n"
                   "PKG_HASH:=d569b298a81cc212a39e9d1813bc4ca5c71ac93c4ceb2eec03db178096958d00\n")
        self.write("feeds/packages/net/transmission/files/transmission.init",
                   'r619ac_require_storage "$config_dir" "$download_dir" || return 1\n')
        self.write("feeds/packages/net/transmission/Makefile", "PKG_RELEASE:=2\n")
        self.write("package/network/config/wifi-scripts/files/lib/wifi/mac80211.uc",
                   "set ${si}.disabled='0'\n")
        shutil.copytree(REPO / "files", self.root / "files")

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")

    def run_check(self, mode="config"):
        return subprocess.run(
            [BASH, (REPO / "scripts/check-build.sh").as_posix(), mode],
            cwd=self.root,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )

    def manifest(self, omit=None, versions=None):
        packages = dict.fromkeys(re.findall(r"^CONFIG_PACKAGE_(.+)=y$", self.config, re.M), "1.0-r1")
        packages.update({
            "apk-mbedtls": "3.0.3-r1",
            "kernel": "6.12.122~0123456789abcdef-r1",
            "lucky": "3.5.0-r1",
            "luci-app-lucky": "3.0.0-r31",
            "uhttpd": "2026.11.05~93b05e0b-r3",
            "uhttpd-mod-ubus": "2026.11.05~93b05e0b-r3",
            "odhcpd-ipv6only": "2026.12.14~f2d9ebda-r1",
            "wpad-openssl": "2025.08.26~ca266cc2-r11",
            "dnsmasq-full": "2.93-r6",
            "busybox": "1.37.0-r8",
            "dropbear": "2026.95-r2",
            "libopenssl3": "3.5.10-r1",
            "libmbedtls21": "3.6.8-r1",
            "xray-core": "26.11.9-r1",
            "luci-app-passwall": "26.12.13-r1",
            "smartdns": "48.5-r1",
            "v2ray-geoip": "202612170015.1",
            "v2ray-geosite": "202612212203.1",
            "samba4-server": "4.22.11-r1",
            "samba4-libs": "4.22.11-r1",
            "samba4-utils": "4.22.11-r1",
            "transmission-daemon": "4.1.3-r2",
        })
        packages.update(versions or {})
        if omit:
            packages.pop(omit)
        self.write("bin/targets/ipq40xx/generic/test.manifest", "".join(
            f"{name} - {version}\n" for name, version in packages.items()
        ))
        self.write("bin/targets/ipq40xx/generic/openwrt-p2w_r619ac-128m-squashfs-sysupgrade.bin", "fixture")

    def test_expected_config_passes(self):
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_release_feeds_and_kernel_are_preserved(self):
        feeds = ("src-git packages https://git.openwrt.org/feed/packages.git^68f46d5b72031fee03fb43cce1ec09899c4e7dc2\n"
                 "src-git luci https://git.openwrt.org/project/luci.git^4574ce50db23612dffab7edd4ea2c3ac4bdc72c6\n")
        self.write("feeds.conf.default", feeds)
        kernel = self.root / "target/linux/generic/kernel-6.12"
        original = kernel.read_bytes()
        for _ in range(2):
            subprocess.run([BASH, (REPO / "diy-part1.sh").as_posix()], cwd=self.root,
                           check=True, capture_output=True, timeout=15)
        updated = (self.root / "feeds.conf.default").read_text(encoding="utf-8")
        self.assertTrue(updated.endswith(feeds))
        self.assertEqual(updated.count("src-git passwall_packages "), 1)
        self.assertEqual(updated.count("src-git passwall_luci "), 1)
        self.assertIn("openwrt-passwall.git^e4b4564e867e170708c122ab21481b4966401afd", updated)
        self.assertIn("openwrt-passwall-packages.git^d3230c7645d8f046039c84161c9384ae81a294f2", updated)
        self.assertEqual(kernel.read_bytes(), original)

    def test_missing_lucky_is_rejected(self):
        self.write(".config", self.config.replace("CONFIG_PACKAGE_luci-app-lucky=y", ""))
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_previous_proxy_packages_are_rejected(self):
        for package, version in (("luci-app-passwall", "26.10.22-r2"),
                                 ("xray-core", "26.10.21-r1"), ("smartdns", "48.4-r1"),
                                 ("v2ray-geoip", "202610190920.1"), ("v2ray-geosite", "202610202206.1")):
            with self.subTest(package=package):
                self.manifest(versions={package: version})
                result = self.run_check("firmware")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(package, result.stderr)

    def test_unverified_lucky_is_rejected(self):
        self.write("package/lucky/lucky/Makefile", "PKG_HASH:=skip\n")
        result = self.run_check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Lucky ARMv7", result.stderr)

    def test_previous_lucky_packages_are_rejected(self):
        for package, version in (("lucky", "2.27.2-r1"), ("luci-app-lucky", "3.0.3-r15")):
            with self.subTest(package=package):
                self.manifest(versions={package: version})
                result = self.run_check("firmware")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Lucky", result.stderr)

    def test_old_kernel_source_is_rejected(self):
        self.write("target/linux/generic/kernel-6.12", "LINUX_VERSION-6.12 = .113\n")
        result = self.run_check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("6.12.122", result.stderr)

    def test_unapproved_kernel_source_is_rejected(self):
        self.write("target/linux/generic/kernel-6.12", "LINUX_VERSION-6.12 = .123\n")
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_wrong_kernel_branch_is_rejected(self):
        self.write("target/linux/ipq40xx/Makefile", "KERNEL_PATCHVER:=6.18\n")
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_wrong_kernel_hash_is_rejected(self):
        self.write("target/linux/generic/kernel-6.12",
                   "LINUX_VERSION-6.12 = .122\nLINUX_KERNEL_HASH-6.12.122 = wrong\n")
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_missing_chinese_source_is_rejected(self):
        (self.root / "feeds/passwall_luci/luci-app-passwall/po/zh_Hans/passwall.po").unlink()
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_opkg_config_is_rejected(self):
        self.write(".config", self.config.replace("CONFIG_USE_APK=y", "# CONFIG_USE_APK is not set"))
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_old_go_is_rejected(self):
        self.write("feeds/packages/lang/golang/golang1.27/Makefile", "GO_VERSION_PATCH:=3\n")
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_invalid_passwall_repository_is_rejected(self):
        self.write(".config", self.config.replace(
            "# CONFIG_FEED_passwall_packages is not set", "CONFIG_FEED_passwall_packages=y"))
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_missing_https_generator_is_rejected(self):
        self.write(".config", self.config.replace("CONFIG_PACKAGE_px5g-mbedtls=y", ""))
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_old_samba_source_is_rejected(self):
        self.write("feeds/packages/net/samba4/Makefile", "PKG_VERSION:=4.22.7\n")
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_missing_storage_guard_is_rejected(self):
        (self.root / "files/usr/libexec/r619ac-storage-guard.sh").unlink()
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_disabled_default_wifi_is_rejected(self):
        self.write("package/network/config/wifi-scripts/files/lib/wifi/mac80211.uc",
                   "set ${si}.disabled='${defaults ? 0 : 1}'\n")
        self.assertNotEqual(self.run_check().returncode, 0)

    def test_manifest_missing_translation_is_rejected(self):
        self.manifest(omit="luci-i18n-passwall-zh-cn")
        self.assertNotEqual(self.run_check("firmware").returncode, 0)

    def test_manifest_missing_kernel_is_rejected(self):
        self.manifest(omit="kernel")
        self.assertNotEqual(self.run_check("firmware").returncode, 0)

    def test_manifest_wrong_kernel_is_rejected(self):
        for version in ("6.12.113~0123456789abcdef-r1", "6.12.123~0123456789abcdef-r1",
                        "6.18.60~0123456789abcdef-r1"):
            with self.subTest(version=version):
                self.manifest(versions={"kernel": version})
                result = self.run_check("firmware")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("6.12.122", result.stderr)

    @unittest.skipUnless(shutil.which("dpkg"), "安全版本比较在 Linux CI 中运行")
    def test_expected_manifest_passes(self):
        self.manifest()
        result = self.run_check("firmware")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_ubus_module_is_rejected(self):
        self.manifest(omit="uhttpd-mod-ubus")
        result = self.run_check("firmware")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("uhttpd-mod-ubus", result.stderr)

    def test_wrong_security_snapshot_is_rejected(self):
        for package, version in (("uhttpd", "2026.08.24~373145f7-r1"),
                                 ("uhttpd-mod-ubus", "2026.11.05~ffffffff-r3"),
                                 ("odhcpd-ipv6only", "2026.06.29~5d7be43f-r1"),
                                 ("wpad-openssl", "2025.08.26~ca266cc2-r6")):
            with self.subTest(package=package):
                self.manifest(versions={package: version})
                result = self.run_check("firmware")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(package, result.stderr)

    @unittest.skipUnless(shutil.which("dpkg"), "安全版本比较在 Linux CI 中运行")
    def test_old_security_packages_are_rejected(self):
        for package, version in (("dnsmasq-full", "2.93-r5"), ("dropbear", "2025.89-r3"),
                                 ("busybox", "1.37.0-r6"), ("libopenssl3", "3.5.9-r1"),
                                 ("libmbedtls21", "3.6.7-r1")):
            with self.subTest(package=package):
                self.manifest(versions={package: version})
                result = self.run_check("firmware")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(package, result.stderr)

    @unittest.skipUnless(shutil.which("dpkg"), "安全版本比较在 Linux CI 中运行")
    def test_old_samba_manifest_is_rejected(self):
        self.manifest(versions={"samba4-server": "4.22.7-r3"})
        self.assertNotEqual(self.run_check("firmware").returncode, 0)


if __name__ == "__main__":
    unittest.main()
