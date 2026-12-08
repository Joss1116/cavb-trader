"""Ensambla el EA traducido (cavb/gen) con el runtime MQL y el terminal activo."""
import importlib
import pkgutil

from . import gen, logger, mql, utils

_modules = None


def _load_modules():
    global _modules
    if _modules is not None:
        return _modules
    mods = [importlib.import_module(f"{gen.__name__}.{m.name}") for m in pkgutil.iter_modules(gen.__path__)]
    shared = {}
    for mod in mods:
        for name, obj in vars(mod).items():
            if name.startswith("CAVB"):
                shared[name] = obj
    for name in dir(utils):
        if name.startswith("CAVB_"):
            shared.setdefault(name, getattr(utils, name))
    shared["CAVBLogger"] = logger.CAVBLogger
    for mod in mods:
        for name, obj in shared.items():
            if name not in vars(mod) or name == "CAVBLogger":
                setattr(mod, name, obj)
    _modules = mods
    return mods


def create_expert(term):
    """Conecta el terminal y devuelve una instancia nueva de CAVBExpert lista para OnInit()."""
    mods = _load_modules()
    mql.set_terminal(term)
    mql.reset_indicators()
    for mod in mods:
        mod._Symbol = term.symbol
        mod._Digits = term.spec("digits")
        mod._Period = mql.PERIOD_M15
    expert_mod = next(m for m in mods if m.__name__.endswith(".expert"))
    return expert_mod.CAVBExpert()
