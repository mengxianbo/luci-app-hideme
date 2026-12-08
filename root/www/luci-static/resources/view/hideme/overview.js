'use strict';
'require view';
'require form';
'require uci';

return view.extend({
	load: function() {
		return uci.load('hideme');
	},

	render: function() {
		var m, s, o;

		m = new form.Map('hideme', _('hide.me VPN SOCKS5'),
			_('Independent hide.me WireGuard tunnel for a local PassWall SOCKS5 upstream. The service remains disabled until its fail-closed data plane is installed and verified.'));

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
		o.description = _('Provider server hostname. Only hide.me hideservers.net hostnames are accepted by the service.');

		s = m.section(form.TypedSection, 'status', _('Connection status'));
		s.anonymous = true;
		s.addremove = false;
		s.render = function() {
			return E('div', { 'class': 'alert-message warning' }, [
				E('p', _('Not ready: dynamic authentication, isolated WireGuard routing, firewall kill switch, and SOCKS5 adapters are still under development.')),
				E('p', _('Fixed local SOCKS5 endpoint for PassWall: 127.0.0.1:44026'))
			]);
		};

		return m.render();
	}
});
