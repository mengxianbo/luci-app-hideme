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

return view.extend({
	load: function() {
		return uci.load('hideme');
	},

	render: function() {
		var m, s, o, auth, username, password, loginButton;

		m = new form.Map('hideme', _('hide.me VPN SOCKS5'),
			_('Independent hide.me WireGuard tunnel for a local PassWall SOCKS5 upstream. The service remains disabled until its fail-closed data plane is installed and verified.'));

		auth = m.section(form.TypedSection, 'hideme', _('hide.me account'));
		auth.anonymous = true;
		auth.addremove = false;

		username = auth.option(form.Value, '_account_username', _('hide.me username'));
		username.rmempty = false;
		username.maxlength = 256;
		username.cfgvalue = function() { return ''; };
		username.write = function() {};
		username.description = _('Used only for authentication. It is not saved in router configuration.');

		password = auth.option(form.Value, '_account_password', _('hide.me password'));
		password.password = true;
		password.rmempty = false;
		password.maxlength = 1024;
		password.cfgvalue = function() { return ''; };
		password.write = function() {};
		password.description = _('Password is submitted only when you click Login. It is not saved in UCI or displayed after submission.');

		loginButton = auth.option(form.Button, '_account_login', _('Login'));
		loginButton.inputtitle = _('Login to hide.me');
		loginButton.inputstyle = 'apply';
		loginButton.onclick = function(ev, section_id) {
			var user = username.formvalue(section_id);
			var pass = password.formvalue(section_id);
			var button = ev && (ev.currentTarget || ev.target);
			var originalTitle = button ? button.value : null;

			if (window.location.protocol !== 'https:') {
				ui.addNotification(null, E(_('For account security, open LuCI over HTTPS before submitting credentials.')), 'warning');
				return;
			}
			if (!user || !pass) {
				ui.addNotification(null, E(_('Enter your hide.me username and password.')), 'warning');
				return;
			}

			if (button) {
				button.disabled = true;
				button.value = _('Logging in…');
			}

			function finish() {
				password.formvalue(section_id, '');
				if (button) {
					button.disabled = false;
					button.value = originalTitle || _('Login to hide.me');
				}
			}

			return callLogin(user, pass).then(function(res) {
				finish();
				if (res && res.ok) {
					ui.addNotification(null, E(_('hide.me login successful. Access token stored securely.')), 'info');
				}
				else {
					ui.addNotification(null, E(loginErrorMessage(res && res.error)), 'error');
				}
			}, function() {
				finish();
				ui.addNotification(null, E(_('hide.me login RPC request failed. Check rpcd permissions and the hideme service.')), 'error');
			});
		};

		s = m.section(form.NamedSection, 'main', 'hideme', _('Service settings'));
		s.addremove = false;

		o = s.option(form.Flag, 'enabled', _('Enable service'));
		o.default = '0';
		o.rmempty = false;
		o.description = _('Enabling is currently guarded by the runtime safety gate; no proxy listener will start until all security adapters are ready.');

		o = s.option(form.Value, 'server', _('hide.me server'));
		o.default = 'any.hideservers.net';
		o.rmempty = false;
		o.datatype = 'hostname';
		o.description = _('Provider server hostname. Fixed PassWall SOCKS5 endpoint: 127.0.0.1:44026. Current status: NOT READY.');

		return m.render();
	}
});
