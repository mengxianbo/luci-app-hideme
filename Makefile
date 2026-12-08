include $(TOPDIR)/rules.mk

LUCI_TITLE:=LuCI support for hide.me VPN SOCKS5
LUCI_DEPENDS:=+luci-base +curl +wireguard-tools +kmod-wireguard +ip-full +nftables
LUCI_PKGARCH:=all

PKG_NAME:=luci-app-hideme
PKG_VERSION:=0.1.0
PKG_RELEASE:=2

include $(TOPDIR)/feeds/luci/luci.mk
