include $(TOPDIR)/rules.mk

LUCI_TITLE:=LuCI support for hide.me VPN SOCKS5
LUCI_DEPENDS:=+luci-base +luci-lib-jsonc +lua +curl +ip-full +nftables +wireguard-tools +sing-box
LUCI_PKGARCH:=all

PKG_NAME:=luci-app-hideme
PKG_VERSION:=0.1.0
PKG_RELEASE:=23

include $(TOPDIR)/feeds/luci/luci.mk

# luci.mk owns Package/install and copies root/ with cp -pR.
# The build workflow normalizes executable modes before that copy.

# call BuildPackage - OpenWrt buildroot signature
