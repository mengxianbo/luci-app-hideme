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
	expect: { ok: false, message: '' }
});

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
			if (window.location.protocol !== 'https:') {
				ui.addNotification(null, E(_('For account security, open LuCI over HTTPS before submitting credentials.')), 'warning');
				return;
			}
			if (!user || !pass) {
				ui.addNotification(null, E(_('Enter your hide.me username and password.')), 'warning');
				return;
			}
			return callLogin(user, pass).then(function(res) {
				password.formvalue(section_id, '');
				if (res && res.ok)
					ui.addNotification(null, E(_('hide.me login successful. Access token stored securely.')), 'info');
				else
					ui.addNotification(null, E(_('hide.me login failed. Check credentials and provider connectivity.')), 'error');
			}).catch(function() {
				document.getElementById(password.cbid(section_id)).value = '';
				ui.addNotification(null, E(_('hide.me login request failed.')), 'error');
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
