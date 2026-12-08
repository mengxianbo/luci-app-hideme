# Provider authentication implementation contract

## Verified upstream behavior

The inspected GPL-2.0 upstream script confirms:

- The accessToken request is JSON with domain and the first DNS label as host, plus either username/password or an existing accessToken.
- The upstream treats the successful access-token response as a JSON string scalar: it removes quote characters from the response rather than reading an object property. This adapter therefore accepts only a valid JSON string scalar and rejects objects/arrays.
- The connect request is JSON with domain, host, accessToken, and publicKey.
- A connect HTTP 401 is the upstream signal to request a replacement access token using the existing token, then retry connect once. If refresh fails with HTTP 401, the upstream clears its stored token and requires a fresh login.
- The connect response paths are publicKey, presharedKey, persistentKeepalive, sessionToken, endpoint.IP, endpoint.Port, allowedIps[1], allowedIps[2], DNS[1], and DNS[2]. The upstream normalizes its nanosecond keepalive value to seconds by removing nine trailing zeroes.

These findings establish source-level field names and retry behavior; they do not prove that the provider API is currently reachable or that its schema is unchanged.

## Credential handling in this project

The interactive login adapter prompts on the controlling TTY, builds the request with OpenWrt's JSON builder, clears the password variable before the network call, and stores only the returned access token in /etc/hideme/access-token with directory mode 0700 and file mode 0600. It does not put credentials in UCI, command-line arguments, logs, or service status output.

The parser accepts only a JSON string scalar containing a conservative token character set. It rejects unexpected JSON types and unsafe characters. A failed request or parse does not replace an existing token.

## Not implemented by this unit

This login helper does not implement access-token refresh, connect-response parsing, WireGuard configuration, tunnel setup, routing, firewall rules, or SOCKS5. The service remains blocked. The upstream's broad default-route and DNS behavior is not imported.
