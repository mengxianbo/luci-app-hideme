include $(TOPDIR)/rules.mk

LUCI_TITLE:=LuCI support for hide.me VPN
LUCI_DEPENDS:=+luci-base +wireguard-tools +ip-full
LUCI_PKGARCH:=all

PKG_NAME:=luci-app-hideme
PKG_VERSION:=0.1.0
PKG_RELEASE:=1

include $(TOPDIR)/feeds/luci/luci.mk
