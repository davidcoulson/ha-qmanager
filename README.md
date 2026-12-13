# QManager for Home Assistant

Home Assistant integration for modems running [QManager](https://github.com/dr-dolomite/QManager-RM520N)
(Quectel RM5xx 5G modems). It polls QManager's web API locally and creates sensors for signal,
carrier, data rates, latency, temperature, uptime and watchdog state.

## Install

Add this repository to the Marketplace (HACS) as a custom repository of type *Integration*,
install **QManager**, restart Home Assistant, then add it from Settings → Devices & services.

## Setup

You need the modem's address (usually `192.168.225.1`) and the QManager admin password.
QManager has one admin password and no separate accounts, so the integration logs in with that
password. It is the same password that protects SSH on the modem, so use a strong, unique one
and keep the modem's web interface reachable only from your LAN.

QManager uses a self-signed certificate, so *Verify SSL certificate* is off by default.

The update interval (default 30 s, 10–300 s) is under the integration's Configure button.

## Entities

Sensors: network type, carrier, service status, 5G and LTE band / RSRP / SINR (RSRQ disabled by
default), total bandwidth, temperature, CPU and memory use, uptime, connection uptime, download
and upload speed, total traffic, latency, jitter, packet loss, watchdog state and recoveries.

Binary sensors: internet, modem reachable, recovering, SIM failover, SIM swap.

## Development

`custom_components/qmanager/hot_reload.py` adds the `qmanager.reload_code` action, which reloads the
integration's Python files without restarting Home Assistant. It comes from
[ha-hot-reload](https://github.com/davidcoulson/ha-hot-reload).

This integration was written from QManager's API documentation and has not yet been verified
against every firmware; some fields may be missing on your modem.
