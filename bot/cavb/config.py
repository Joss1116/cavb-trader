"""Configuracion del modelo: defaults de Config.mqh + preset .set + overrides por entorno.

Igual que en MT5, si una clave aparece varias veces en el .set gana la ultima.
Cualquier input se puede sobreescribir con una variable de entorno CAVB_<Nombre>.
"""
import os

from .defaults import DEFAULTS, TYPES

PRESET_DIR = os.path.join(os.path.dirname(__file__), "presets")


def _coerce(name, raw):
    t = TYPES.get(name, str)
    raw = raw.strip()
    if t is bool:
        return raw.lower() in ("true", "1", "yes")
    if t is int:
        return int(float(raw))
    if t is float:
        return float(raw)
    return raw


def read_set_file(path):
    values = {}
    with open(path, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            line = line.strip().lstrip("﻿")
            if not line or line.startswith(";") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if key not in DEFAULTS:
                continue
            values[key] = _coerce(key, value.split("||")[0])
    return values


class Config:
    def __init__(self):
        object.__setattr__(self, "_values", dict(DEFAULTS))
        object.__setattr__(self, "preset_name", "defaults")

    def load(self, preset=None, env=os.environ):
        values = dict(DEFAULTS)
        name = "defaults"
        if preset:
            path = preset if os.path.isfile(preset) else os.path.join(PRESET_DIR, preset if preset.endswith(".set") else preset + ".set")
            values.update(read_set_file(path))
            name = os.path.splitext(os.path.basename(path))[0]
        for key, raw in env.items():
            if key.startswith("CAVB_") and key[5:] in DEFAULTS:
                values[key[5:]] = _coerce(key[5:], raw)
        object.__setattr__(self, "_values", values)
        object.__setattr__(self, "preset_name", name)
        return self

    def __getattr__(self, name):
        try:
            return self._values[name]
        except KeyError:
            raise AttributeError(name) from None

    def __setattr__(self, name, value):
        if name not in DEFAULTS:
            raise AttributeError(name)
        self._values[name] = value

    def as_dict(self):
        return dict(self._values)


C = Config()
