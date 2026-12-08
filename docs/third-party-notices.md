# Third-party notices

## hide.me OpenWrt router client

- Project: https://github.com/eventure/hide.client.routers
- Upstream license: GNU General Public License v2 (GPL-2.0), as distributed in that repository.
- Reviewed file: `openwrt/hidemevpn`
- Reviewed for protocol interoperability on 2026-12-08.

This project is an independent implementation. It does not run the upstream installer and does not install the upstream netifd protocol. Any future source-derived provider adapter code must retain the applicable copyright and license notices, identify modifications, and remain compliant with GPL-2.0.

The upstream script generates a netifd protocol helper containing a separate Apache-2.0 notice. That generated helper is not copied into this project.

## hide.me provider

hide.me is the VPN service provider. This project is not an official hide.me product and is not endorsed by hide.me. hide.me names, service endpoints, and API behavior are referenced only for interoperability.

## Dependency licenses

Runtime dependencies are distributed by their respective OpenWrt feeds and retain their own licenses. Their licenses must be included in the corresponding package metadata and source distributions as required by those projects.

## Bundled hide.me CA certificate

The file `root/etc/ssl/certs/hideme-root-ca.pem` is reproduced from the CA certificate embedded in the upstream `eventure/hide.client.routers` OpenWrt client (`openwrt/hidemevpn`). Preserve the upstream GPL-2.0 attribution for source-derived material. The certificate is used only as a trust anchor for the provider's server API; the adapter fails closed if the file is missing or TLS validation fails.
