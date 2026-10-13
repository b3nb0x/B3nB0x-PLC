Name:           plcbridge
Version:        0.1.0
Release:        1%{?dist}
Summary:        Open S7/Modbus-to-MQTT bridge with Home Assistant and Node-RED integration
License:        MIT
URL:            https://github.com/plcbridge/plcbridge
Source0:        %{url}/archive/v%{version}/%{name}-%{version}.tar.gz
BuildArch:      noarch
Requires:       python3 python3-yaml python3-paho-mqtt python3-pymodbus
%{?systemd_requires}
BuildRequires:  systemd

%description
PLC-Bridge is a Linux-only, open alternative to parts of the Siemens TIA/Step7
ecosystem: it polls S7 (snap7, incl. LOGO! 0BA7/0BA8) and Modbus TCP devices,
publishes values over MQTT, and emits Home Assistant discovery messages.
Node-RED nodes and a soft-SPS simulator are included.

%prep
%setup -q

%install
mkdir -p %{buildroot}%{_libdir}/plcbridge/plcbridge
cp -r src/core/plcbridge/*.py %{buildroot}%{_libdir}/plcbridge/plcbridge/
mkdir -p %{buildroot}%{_bindir} %{buildroot}%{_sysconfdir}/plcbridge
mkdir -p %{buildroot}%{_unitdir}
install -m 644 packaging/plcbridge.service %{buildroot}%{_unitdir}/plcbridge.service
install -m 644 packaging/plcbridge.example.yaml %{buildroot}%{_sysconfdir}/plcbridge/
mkdir -p %{buildroot}%{_datadir}/node-red/plcbridge
cp src/nodered/package.json %{buildroot}%{_datadir}/node-red/plcbridge/
mkdir -p %{buildroot}%{_datadir}/hass-custom-components/plcbridge
cp src/hass/custom_components/plcbridge/* %{buildroot}%{_datadir}/hass-custom-components/plcbridge/

%post
%systemd_post plcbridge.service

%preun
%systemd_preun plcbridge.service

%files
%{_libdir}/plcbridge/
%{_bindir}/../etc/plcbridge/plcbridge.yaml.example
%config(noreplace) %{_sysconfdir}/plcbridge/plcbridge.yaml.example
%{_unitdir}/plcbridge.service
%{_datadir}/node-red/plcbridge/
%{_datadir}/hass-custom-components/plcbridge/

%changelog
* Sun Oct 13 2024 PLC-Bridge Project <dev@plcbridge.local> - 0.1.0-1
- Initial package
