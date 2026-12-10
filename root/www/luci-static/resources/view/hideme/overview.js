'use strict';
'require view';
'require form';
'require uci';
'require rpc';
'require ui';

var callLogin = rpc.declare({
	object: 'hideme',
	method: 'login',
	params: [ 'username', 'password' ],
	expect: { '': {} },
	reject: true
});

var callStatus = rpc.declare({
	object: 'hideme',
	method: 'status',
	expect: { '': {} },
	reject: true
});

var callCheck = rpc.declare({
	object: 'hideme',
	method: 'check',
	expect: { '': {} },
	reject: true
});

function loginErrorMessage(code) {
	var messages = {
		backend_unavailable: _('hide.me login: backend privilege check failed.'),
		missing_credentials: _('Enter your hide.me username and password.'),
		provider_unavailable: _('hide.me login: provider transport is unavailable.'),
		invalid_server: _('hide.me login: invalid provider server hostname.'),
		json_runtime_unavailable: _('hide.me login: JSON runtime is unavailable.'),
		authentication_request_failed: _('hide.me authentication failed. Check account details and provider connectivity.'),
		invalid_token_response: _('hide.me returned an invalid authentication token.'),
		token_storage_failed: _('hide.me login succeeded, but the access token could not be stored.')
	};
	return messages[code] || _('hide.me login failed. Check the LuCI RPC service and system log.');
}

function platformLabel(value) {
	var labels = {
		'qemu-kvm': _('QEMU/KVM 虚拟机'),
		'pve-lxc-or-lxc': _('PVE LXC 容器'),
		'physical-or-unknown': _('物理机或未识别环境')
	};
	return labels[value] || value || _('读取失败');
}

function kernelProviderLabel(value) {
	var labels = {
		'host': _('宿主机内核'),
		'guest': _('虚拟机内核'),
		'local': _('本机内核')
	};
	return labels[value] || value || _('未知');
}

function capabilityLabel(value) {
	var labels = {
		'available': _('支持'),
		'unavailable': _('不支持'),
		'unknown': _('未知')
	};
	return labels[value] || value || _('未知');
}

function statusPanel(data) {
	var rows = [
		[ _('运行平台'), platformLabel(data && data.platform) ],
		[ _('宿主机/本机内核版本'), data && (data.kernel_release || data.kernel) || _('未知') ],
		[ _('本机内核包 ABI'), data && data.installed_kernel_abi || _('仅物理机/QEMU 检测') ],
		[ _('候选模块 ABI'), data && data.candidate_kernel_abi || _('无候选或无需安装') ],
		[ _('hide.me 账户'), data && data.logged_in ? _('已登录') : _('未登录') ],
		[ _('WireGuard 工具'), data && data.wireguard_tools ? _('已安装') : _('未安装') ],
		[ _('内核隧道能力'), data && data.wireguard_kernel_capability ? capabilityLabel(data.wireguard_kernel_capability) : _('请运行环境检测') ],
		[ _('SO_MARK 控制面标记'), data && data.control_socket_mark ? capabilityLabel(data.control_socket_mark) : _('请运行环境检测') ],
		[ _('固定 SOCKS5 地址'), '127.0.0.1:44026' ],
		[ _('VPN 服务'), data && data.service_ready ? _('已就绪') : _('尚未就绪') ]
	];
	var panel = E('div', { 'class': 'cbi-section' }, [
		E('h3', {}, [ _('运行状态') ]),
		E('table', { 'class': 'table' }, [
			E('tbody', {}, rows.map(function(row) {
				return E('tr', {}, [
					E('td', { 'style': 'width: 35%; font-weight: bold' }, [ row[0] ]),
					E('td', {}, [ row[1] ])
				]);
			}))
		]),
		E('p', { 'class': 'alert-message warning' }, [
			_('当前版本正在完善 VPN 数据通道和防泄漏保护。完成验证前不会启动代理，也不会回落到普通 WAN。')
		]),
		E('div', { 'class': 'right' }, [
			E('button', {
				'class': 'btn cbi-button',
				'click': function(ev) {
					var button = ev.currentTarget;
					button.disabled = true;
					callStatus().then(function(next) {
						var updated = statusPanel(next);
						if (panel.parentNode)
							panel.parentNode.replaceChild(updated, panel);
					}).catch(function() {
						ui.addNotification(null, E(_('读取状态失败，请刷新页面重试。')), 'error');
					}).finally(function() { button.disabled = false; });
				}
			}, [ _('刷新状态') ]),
			' ',
			E('button', {
				'class': 'btn cbi-button cbi-button-action',
				'click': function(ev) {
					var button = ev.currentTarget;
					button.disabled = true;
					button.textContent = _('正在检测和准备…');
					ui.showModal(_('WireGuard 环境检测'), [
						E('p', {}, [ _('正在识别运行环境、检查并自动准备 WireGuard 组件。此过程可能需要下载软件包，请稍候。') ])
					]);
					callCheck().then(function(result) {
						ui.hideModal();
						var lines = [
							_('检测结果：') + (result && result.ok ? _('通过') : _('未通过')),
							_('运行平台：') + platformLabel(result.platform),
							_('内核来源：') + kernelProviderLabel(result.kernel_provider),
							_('宿主机/本机内核版本：') + (result.kernel_release || result.kernel || _('未知')),
							result.installed_kernel_abi ? _('当前内核包 ABI：') + result.installed_kernel_abi : null,
							result.candidate_kernel_abi ? _('候选 WireGuard 模块 ABI：') + result.candidate_kernel_abi : null,
							_('WireGuard 工具：') + (result.wireguard_tools === 'available' ? _('已安装') : result.wireguard_tools === 'missing' ? _('缺失') : _('未知')),
							_('内核隧道能力：') + capabilityLabel(result.wireguard_kernel_capability),
							_('SO_MARK 控制面标记：') + capabilityLabel(result.control_socket_mark),
							result.error ? _('失败原因代码：') + result.error : null
						];
						ui.showModal(_('WireGuard 检测报告'), [
							E('ul', {}, lines.filter(Boolean).map(function(line) { return E('li', {}, [ line ]); })),
							E('p', { 'class': result && result.ok ? 'alert-message success' : 'alert-message warning' }, [
								result && result.ok ? _('WireGuard 环境检测通过。') : _('检测未通过，VPN 服务将保持关闭，不会使用 WAN 作为备用出口。')
							]),
							E('div', { 'class': 'right' }, [
								E('button', { 'class': 'btn', 'click': function() { ui.hideModal(); } }, [ _('关闭') ])
							])
						]);
						callStatus().then(function(next) {
							next.wireguard_kernel_capability = result.wireguard_kernel_capability || 'unknown';
							next.control_socket_mark = result.control_socket_mark || 'unknown';
							var updated = statusPanel(next);
							if (panel.parentNode)
								panel.parentNode.replaceChild(updated, panel);
						});
					}).catch(function() {
						ui.hideModal();
						ui.addNotification(null, E(_('环境检测请求失败，请检查 LuCI RPC 服务。')), 'error');
					}).finally(function() {
						button.disabled = false;
						button.textContent = _('自动检测并准备 WireGuard');
					});
				}
			}, [ _('自动检测并准备 WireGuard') ])
		])
	]);
	return panel;
}

return view.extend({
	load: function() {
		return Promise.all([
			uci.load('hideme'),
			callStatus().catch(function() { return null; })
		]);
	},

	render: function(data) {
		var m, auth, username, password, loginButton, s, o;
		var initialStatus = data[1];

		m = new form.Map('hideme', _('hide.me VPN 管理'),
			_('通过中文网页界面管理 hide.me 账户和独立 WireGuard SOCKS5 服务。日常操作不需要 SSH 或终端。'));

		auth = m.section(form.TypedSection, 'hideme', _('账户登录'));
		auth.anonymous = true;
		auth.addremove = false;

		username = auth.option(form.Value, '_account_username', _('hide.me 用户名'));
		username.rmempty = false;
		username.maxlength = 256;
		username.cfgvalue = function() { return ''; };
		username.write = function() {};
		username.description = _('仅用于 hide.me 账户认证，不会保存到账户配置文件。');

		password = auth.option(form.Value, '_account_password', _('hide.me 密码'));
		password.password = true;
		password.rmempty = false;
		password.maxlength = 1024;
		password.cfgvalue = function() { return ''; };
		password.write = function() {};
		password.description = _('密码只会在点击登录时通过 HTTPS 提交，不会写入配置文件或磁盘。');

		loginButton = auth.option(form.Button, '_account_login', _('登录 hide.me'));
		loginButton.inputtitle = _('登录账户');
		loginButton.inputstyle = 'apply';
		loginButton.onclick = function(ev, section_id) {
			var user = username.formvalue(section_id);
			var pass = password.formvalue(section_id);
			var button = ev && (ev.currentTarget || ev.target);
			var originalTitle = button ? button.value : null;

			if (window.location.protocol !== 'https:') {
				ui.addNotification(null, E(_('请先通过 HTTPS 打开 LuCI，再提交账户信息。')), 'warning');
				return;
			}
			if (!user || !pass) {
				ui.addNotification(null, E(_('请输入 hide.me 用户名和密码。')), 'warning');
				return;
			}
			if (button) {
				button.disabled = true;
				button.value = _('正在登录…');
			}
			function finish() {
				password.formvalue(section_id, '');
				if (button) {
					button.disabled = false;
					button.value = originalTitle || _('登录账户');
				}
			}
			return callLogin(user, pass).then(function(res) {
				finish();
				if (res && res.ok) {
					ui.addNotification(null, E(_('hide.me 登录成功，访问令牌已安全保存。')), 'info');
				}
				else {
					ui.addNotification(null, E(loginErrorMessage(res && res.error)), 'error');
				}
			}, function() {
				finish();
				ui.addNotification(null, E(_('登录请求失败，请检查 LuCI RPC 服务。')), 'error');
			});
		};

		s = m.section(form.NamedSection, 'main', 'hideme', _('服务设置'));
		s.addremove = false;

		o = s.option(form.Flag, 'enabled', _('启用 hide.me 服务'));
		o.default = '0';
		o.rmempty = false;
		o.description = _('启用选项会经过安全检查；在 VPN 数据通道和防泄漏保护完成前，服务不会启动。');

		o = s.option(form.Value, 'server', _('hide.me 服务器'));
		o.default = 'any.hideservers.net';
		o.rmempty = false;
		o.datatype = 'hostname';
		o.description = _('服务商服务器主机名。通常保持默认值即可。');

		s = m.section(form.TypedSection, 'hideme', _('PassWall 上游代理'));
		s.anonymous = true;
		s.addremove = false;
		o = s.option(form.DummyValue, '_socks_endpoint', _('固定 SOCKS5 地址'));
		o.rawhtml = true;
		o.cfgvalue = function() { return '<code>127.0.0.1:44026</code>'; };
		o.description = _('将此地址添加到 PassWall 作为 SOCKS5 上游节点。仅监听本机回环地址，不对 LAN 或 WAN 开放。');

		return m.render().then(function(node) {
			var panel = statusPanel(initialStatus);
			node.insertBefore(panel, node.firstChild);
			return node;
		});
	}
});
