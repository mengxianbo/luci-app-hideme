include $(TOPDIR)/rules.mk

LUCI_TITLE:=LuCI support for hide.me VPN SOCKS5
LUCI_DEPENDS:=+luci-base +luci-lib-jsonc +lua +curl +ip-full +nftables
LUCI_PKGARCH:=all

PKG_NAME:=luci-app-hideme
PKG_VERSION:=0.1.0
PKG_RELEASE:=8

include $(TOPDIR)/feeds/luci/luci.mk

define Package/luci-app-hideme/install
	$(INSTALL_DIR) $(1)/etc/config
	$(INSTALL_CONF) ./root/etc/config/hideme $(1)/etc/config/hideme
	$(INSTALL_DIR) $(1)/etc/init.d
	$(INSTALL_BIN) ./root/etc/init.d/hideme $(1)/etc/init.d/hideme
	$(INSTALL_DIR) $(1)/usr/libexec/rpcd
	$(INSTALL_BIN) ./root/usr/libexec/rpcd/hideme $(1)/usr/libexec/rpcd/hideme
	$(INSTALL_DIR) $(1)/usr/libexec/hideme
	$(INSTALL_BIN) ./root/usr/libexec/hideme/provider-api $(1)/usr/libexec/hideme/provider-api
	$(INSTALL_BIN) ./root/usr/libexec/hideme/login $(1)/usr/libexec/hideme/login
	$(INSTALL_BIN) ./root/usr/libexec/hideme/platform-check $(1)/usr/libexec/hideme/platform-check
	# Enforce executable modes explicitly; SDK packaging must preserve these in the IPK.
	chmod 0755 $(1)/etc/init.d/hideme $(1)/usr/libexec/rpcd/hideme
	chmod 0755 $(1)/usr/libexec/hideme/provider-api $(1)/usr/libexec/hideme/login $(1)/usr/libexec/hideme/platform-check
	$(INSTALL_DIR) $(1)/etc/ssl/certs
	$(INSTALL_DATA) ./root/etc/ssl/certs/hideme-root-ca.pem $(1)/etc/ssl/certs/hideme-root-ca.pem
	$(INSTALL_DIR) $(1)/usr/share/rpcd/acl.d
	$(INSTALL_DATA) ./root/usr/share/rpcd/acl.d/luci-app-hideme.json $(1)/usr/share/rpcd/acl.d/luci-app-hideme.json
	$(INSTALL_DIR) $(1)/usr/share/luci/menu.d
	$(INSTALL_DATA) ./root/usr/share/luci/menu.d/luci-app-hideme.json $(1)/usr/share/luci/menu.d/luci-app-hideme.json
	$(INSTALL_DIR) $(1)/www/luci-static/resources/view/hideme
	$(INSTALL_DATA) ./root/www/luci-static/resources/view/hideme/overview.js $(1)/www/luci-static/resources/view/hideme/overview.js
endef

# call BuildPackage - OpenWrt buildroot signature
