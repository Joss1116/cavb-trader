"""Genera bot/cavb/defaults.py a partir de los inputs de Config.mqh."""
import re
import sys

ENUMS = {"SIGNAL_NONE": 0, "SIGNAL_LONG": 1, "SIGNAL_SHORT": 2, "PERIOD_M1": 1, "PERIOD_M5": 5, "PERIOD_M15": 15,
         "PERIOD_M30": 30, "PERIOD_H1": 16385, "PERIOD_H4": 16388, "PERIOD_D1": 16408, "PERIOD_W1": 32769,
         "EXIT_FIXED_RR": 0, "EXIT_ATR": 1, "EXIT_TRAILING_ATR": 2, "EXIT_STRUCTURE": 3, "EXIT_PARTIAL_RUNNER": 4,
         "EXIT_TIME": 5}
TYPES = {"bool": "bool", "int": "int", "ulong": "int", "long": "int", "uint": "int", "double": "float", "string": "str"}

src = open(sys.argv[1], encoding="utf-8", errors="ignore").read()
out, types = {}, {}
for m in re.finditer(r"^input\s+(\w+)\s+(\w+)\s*=\s*(.+?);", src, re.M):
    t, n, v = m.groups()
    v = v.strip()
    if t == "bool":
        val = v == "true"
    elif t in ("int", "ulong", "long", "uint"):
        val = int(v)
    elif t == "double":
        val = float(v)
    elif t == "string":
        val = v.strip('"')
    else:
        val, t = ENUMS[v], "int"
    out[n] = val
    types[n] = TYPES.get(t, "int")
with open(sys.argv[2], "w") as f:
    f.write('"""Valores por defecto de los inputs de Config.mqh (CAVB v3). Generado por tools/gen_defaults.py."""\n\nDEFAULTS = {\n')
    for k, v in out.items():
        f.write(f"    {k!r}: {v!r},\n")
    f.write("}\n\nTYPES = {\n")
    for k, v in types.items():
        f.write(f"    {k!r}: {v},\n")
    f.write("}\n")
print("defaults:", len(out), "inputs")
