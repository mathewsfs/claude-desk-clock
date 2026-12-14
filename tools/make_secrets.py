#!/usr/bin/env python3
"""Gera firmware/include/secrets.h a partir do /config do firmware de fábrica, sem imprimir nenhum segredo.

Roda uma vez, antes da primeira gravação: depois dela o /config de fábrica deixa de existir.
Uso: python3 tools/make_secrets.py <ip-do-relógio>   (ou com CLOCK_HOST no ambiente)
"""
import json
import os
import secrets
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "firmware" / "include" / "secrets.h"


def c_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render(values):
    lines = ["// Gerado por tools/make_secrets.py. Fora do git: não copiar para lugar nenhum.", "#pragma once"]
    lines += [f"#define {key} {c_string(value)}" for key, value in values.items()]
    return "\n".join(lines) + "\n"


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("CLOCK_HOST")
    if not host:
        sys.exit("uso: make_secrets.py <ip-do-relógio>")
    if TARGET.exists():
        sys.exit(f"{TARGET} já existe: não sobrescrevo (apague à mão se quiser gerar de novo)")
    with urllib.request.urlopen(f"http://{host}/config", timeout=10) as resp:
        config = json.load(resp)
    values = {
        "WIFI_SSID": config["ssid"],
        "WIFI_PASS": config["password"],
        "OTA_USER": "relogio",
        "OTA_PASS": secrets.token_urlsafe(12),
        "AP_SSID": "Relogio-Setup",
        "AP_PASS": secrets.token_urlsafe(9),
        "WEATHER_KEY": config["weatherkey"],
        "WEATHER_CITY": config.get("city") or "Sao Paulo,BR",
    }
    if not all(values[k] for k in ("WIFI_SSID", "WIFI_PASS", "WEATHER_KEY")):
        sys.exit("o /config veio sem WiFi ou sem chave do clima: nada gravado")
    fd = os.open(TARGET, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as out:
        out.write(render(values))
    print(f"secrets.h criado em {TARGET}: a senha da OTA e a do ponto de acesso estão nele; guarde uma cópia")


if __name__ == "__main__":
    main()
