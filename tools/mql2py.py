"""Traductor MQL5 -> Python para el subconjunto de C usado por CAVB.

Convierte clases, metodos y funciones libres a Python manteniendo la logica
linea por linea. Los inputs de Config.mqh se emiten como C.<Nombre> y las
llamadas a la API de MetaTrader se resuelven contra cavb.mql (runtime).

Uso: python mql2py.py entrada.mqh salida.py [--skip Metodo1,Metodo2]
"""
import re
import sys

sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "bot"))
from cavb.defaults import DEFAULTS  # noqa: E402

PRIMS = {"double", "int", "bool", "string", "datetime", "long", "ulong", "uint", "float", "short", "char", "uchar", "color"}
INT_TYPES = {"int", "long", "ulong", "uint", "short", "char", "uchar", "datetime"}
STRUCTS = {"SignalResult", "MarketSnapshot", "RiskResult", "RegimeState", "SymbolSpecs", "MqlDateTime", "MqlTick", "MqlRates", "ScoreComponents", "TradeContext"}
OBJ_CLASSES = {"CTrade", "CAVBLogger"}
CASTS = PRIMS | {"ENUM_SIGNAL_DIRECTION", "ENUM_BLOCK_REASON", "ENUM_CAVB_REGIME", "ENUM_POSITION_TYPE", "ENUM_ORDER_TYPE",
                 "ENUM_TIMEFRAMES", "ENUM_DEAL_ENTRY", "ENUM_ACCOUNT_MARGIN_MODE", "ENUM_EXIT_MODEL", "ENUM_CAVB_STATE"}
KEYWORDS = {"if", "else", "for", "while", "return", "continue", "break", "const", "static", "class", "struct", "public", "private", "protected"}

TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)|
    (?P<comment>//[^\n]*|/\*.*?\*/)|
    (?P<pre>\#[^\n]*)|
    (?P<num>\d+\.\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?|\d+[eE][-+]?\d+|0[xX][0-9a-fA-F]+|\d+)|
    (?P<str>"(?:\\.|[^"\\])*")|
    (?P<chr>'(?:\\.|[^'\\])')|
    (?P<id>[A-Za-z_]\w*)|
    (?P<op>::|\+\+|--|\+=|-=|\*=|/=|%=|==|!=|<=|>=|&&|\|\||[-+*/%<>=!?:;,.(){}\[\]&|^~])
""", re.S | re.X)


def tokenize(src):
    toks = []
    for m in TOKEN_RE.finditer(src):
        kind = m.lastgroup
        if kind in ("ws", "comment", "pre"):
            continue
        toks.append((kind, m.group()))
    return toks


class P:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else ("eof", "")

    def val(self, k=0):
        return self.peek(k)[1]

    def next(self):
        tok = self.peek()
        self.i += 1
        return tok

    def expect(self, v):
        tok = self.next()
        if tok[1] != v:
            raise SyntaxError(f"esperaba {v!r} y vino {tok!r} cerca de {self.t[self.i-5:self.i+5]}")
        return tok

    def accept(self, v):
        if self.val() == v:
            self.i += 1
            return True
        return False


# ---------------------------------------------------------------- AST
# Expresiones como tuplas: ('num',v) ('str',v) ('id',n) ('call',f,args) ('mem',obj,name)
# ('idx',obj,i) ('un',op,e) ('bin',op,a,b) ('tern',c,a,b) ('cast',t,e) ('post',op,e) ('pre',op,e) ('asg',op,l,r)

BIN_PREC = {"||": 1, "&&": 2, "|": 3, "^": 4, "&": 5, "==": 6, "!=": 6, "<": 7, ">": 7, "<=": 7, ">=": 7,
            "+": 9, "-": 9, "*": 10, "/": 10, "%": 10}
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%="}


def parse_expr(p):
    return parse_assign(p)


def parse_assign(p):
    left = parse_ternary(p)
    if p.val() in ASSIGN_OPS:
        op = p.next()[1]
        right = parse_assign(p)
        return ("asg", op, left, right)
    return left


def parse_ternary(p):
    cond = parse_bin(p, 1)
    if p.accept("?"):
        a = parse_assign(p)
        p.expect(":")
        b = parse_assign(p)
        return ("tern", cond, a, b)
    return cond


def parse_bin(p, minp):
    left = parse_unary(p)
    while True:
        op = p.val()
        prec = BIN_PREC.get(op)
        if prec is None or prec < minp or p.peek()[0] != "op":
            return left
        p.next()
        right = parse_bin(p, prec + 1)
        left = ("bin", op, left, right)


def parse_unary(p):
    v = p.val()
    if v in ("!", "-", "+", "~") and p.peek()[0] == "op":
        p.next()
        return ("un", v, parse_unary(p))
    if v in ("++", "--"):
        p.next()
        return ("pre", v, parse_unary(p))
    if v == "(" and p.peek(1)[0] == "id" and p.val(1) in CASTS and p.val(2) == ")":
        p.next()
        t = p.next()[1]
        p.next()
        return ("cast", t, parse_unary(p))
    return parse_postfix(p)


def parse_postfix(p):
    e = parse_primary(p)
    while True:
        v = p.val()
        if v == "(":
            p.next()
            args = []
            if not p.accept(")"):
                while True:
                    args.append(parse_assign(p))
                    if p.accept(")"):
                        break
                    p.expect(",")
            e = ("call", e, args)
        elif v == ".":
            p.next()
            e = ("mem", e, p.next()[1])
        elif v == "[":
            p.next()
            idx = parse_expr(p)
            p.expect("]")
            e = ("idx", e, idx)
        elif v in ("++", "--"):
            p.next()
            e = ("post", v, e)
        else:
            return e


def parse_primary(p):
    kind, v = p.next()
    if kind == "num":
        return ("num", v)
    if kind == "str":
        return ("str", v)
    if kind == "chr":
        return ("str", '"' + v[1:-1] + '"')
    if kind == "id":
        return ("id", v)
    if v == "(":
        e = parse_expr(p)
        p.expect(")")
        return ("par", e)
    raise SyntaxError(f"expresion inesperada {v!r} cerca de {p.t[p.i-6:p.i+6]}")


# ---------------------------------------------------------------- statements

def is_type_start(p):
    """Detecta una declaracion: [const|static] Tipo [&] nombre ..."""
    j = 0
    while p.val(j) in ("const", "static"):
        j += 1
    if p.peek(j)[0] != "id" or p.val(j) in KEYWORDS:
        return False
    j += 1
    if p.val(j) == "&":
        j += 1
    return p.peek(j)[0] == "id" and p.val(j + 1) in ("=", ";", ",", "[", "(")


def parse_type(p):
    while p.val() in ("const", "static"):
        p.next()
    t = p.next()[1]
    ref = p.accept("&")
    return t, ref


def parse_stmt(p):
    v = p.val()
    if v == "{":
        p.next()
        body = []
        while not p.accept("}"):
            body.append(parse_stmt(p))
        return ("block", body)
    if v == ";":
        p.next()
        return ("block", [])
    if v == "if":
        p.next()
        p.expect("(")
        c = parse_expr(p)
        p.expect(")")
        a = parse_stmt(p)
        b = None
        if p.accept("else"):
            b = parse_stmt(p)
        return ("if", c, a, b)
    if v == "for":
        p.next()
        p.expect("(")
        init = None
        if not p.accept(";"):
            if is_type_start(p):
                init = parse_decl(p)
            else:
                init = ("expr", parse_expr(p))
                p.expect(";")
        cond = None if p.val() == ";" else parse_expr(p)
        p.expect(";")
        step = None if p.val() == ")" else parse_expr(p)
        p.expect(")")
        body = parse_stmt(p)
        return ("for", init, cond, step, body)
    if v == "while":
        p.next()
        p.expect("(")
        c = parse_expr(p)
        p.expect(")")
        return ("while", c, parse_stmt(p))
    if v == "return":
        p.next()
        if p.accept(";"):
            return ("return", None)
        e = parse_expr(p)
        p.expect(";")
        return ("return", e)
    if v in ("continue", "break"):
        p.next()
        p.expect(";")
        return (v,)
    if is_type_start(p):
        return parse_decl(p)
    e = parse_expr(p)
    p.expect(";")
    return ("expr", e)


def parse_decl(p):
    t, ref = parse_type(p)
    items = []
    while True:
        name = p.next()[1]
        dims = []
        while p.accept("["):
            if p.accept("]"):
                dims.append(None)
            else:
                dims.append(parse_expr(p))
                p.expect("]")
        init = None
        if p.accept("="):
            init = parse_assign(p)
        items.append((name, dims, init))
        if p.accept(";"):
            break
        p.expect(",")
    return ("decl", t, items)


def parse_params(p):
    p.expect("(")
    params = []
    if p.accept(")"):
        return params
    while True:
        const = False
        while p.val() in ("const",):
            p.next()
            const = True
        t = p.next()[1]
        ref = p.accept("&")
        name = p.next()[1]
        arr = False
        if p.accept("["):
            p.expect("]")
            arr = True
        default = None
        if p.accept("="):
            default = parse_ternary(p)
        params.append(dict(type=t, ref=ref, const=const, name=name, arr=arr, default=default))
        if p.accept(")"):
            return params
        p.expect(",")


def parse_toplevel(src):
    p = P(tokenize(src))
    items = []
    while p.peek()[0] != "eof":
        v = p.val()
        if v in ("class", "struct"):
            p.next()
            name = p.next()[1]
            p.expect("{")
            members = []
            methods = []
            while not p.accept("}"):
                if p.val() in ("private", "public", "protected") and p.val(1) == ":":
                    p.next()
                    p.next()
                    continue
                # constructor
                if p.val() == name and p.val(1) == "(":
                    p.next()
                    params = parse_params(p)
                    body = parse_stmt(p)
                    methods.append(dict(name="__ctor__", ret="void", params=params, body=body))
                    continue
                if p.val() == "~":
                    p.next()
                    p.next()
                    parse_params(p)
                    parse_stmt(p)
                    continue
                save = p.i
                rt, _ = parse_type(p)
                mname = p.next()[1]
                if p.val() == "(":
                    params = parse_params(p)
                    p.accept("const")
                    if p.accept(";"):
                        continue
                    body = parse_stmt(p)
                    methods.append(dict(name=mname, ret=rt, params=params, body=body))
                else:
                    p.i = save
                    members.append(parse_decl(p))
            p.accept(";")
            items.append(("class", name, members, methods))
        elif v == "input":
            while not p.accept(";"):
                p.next()
        elif v == "enum":
            while not p.accept("}"):
                p.next()
            p.accept(";")
        else:
            save = p.i
            rt, _ = parse_type(p)
            name = p.next()[1]
            if p.val() == "(":
                params = parse_params(p)
                if p.accept(";"):
                    continue
                body = parse_stmt(p)
                items.append(("func", dict(name=name, ret=rt, params=params, body=body)))
            else:
                p.i = save
                items.append(("global", parse_decl(p)))
    return items


# ---------------------------------------------------------------- emitter

REF_FUNCS = {"OrderCalcProfit": [5]}  # nombre -> posiciones de params por referencia primitivos
STRUCT_RETURNING = set()


class Ctx:
    def __init__(self, cls=None, members=None, methods=None, ref_params=None, var_types=None):
        self.cls = cls
        self.members = members or set()
        self.methods = methods or set()
        self.ref_params = ref_params or set()
        self.var_types = var_types or {}
        self.tmp = 0
        self.pre = []
        self.post = []

    def newtmp(self):
        self.tmp += 1
        return f"_t{self.tmp}"


PY_KEYWORDS = {"None", "True", "False", "lambda", "from", "in", "is", "not", "and", "or", "type", "range", "min", "max", "abs", "round", "len", "str", "int", "float", "id", "list", "dict", "pass", "print"}


def pyname(n):
    return n + "_" if n in PY_KEYWORDS else n


def emit_id(n, ctx):
    if n in ctx.ref_params:
        return f"{pyname(n)}.v"
    if n in ctx.var_types:
        return pyname(n)
    if n in ctx.members:
        return f"self.{n}"
    if n in ctx.methods:
        return f"self.{n}"
    if n in DEFAULTS:
        return f"C.{n}"
    if n == "true":
        return "True"
    if n == "false":
        return "False"
    if n == "NULL":
        return "None"
    return pyname(n)


def expr_type(e, ctx):
    k = e[0]
    if k == "num":
        return "float" if any(c in e[1] for c in ".eE") and not e[1].startswith("0x") else "int"
    if k == "id":
        n = e[1]
        if n in ctx.var_types:
            return ctx.var_types[n]
        if n in DEFAULTS:
            v = DEFAULTS[n]
            return "int" if isinstance(v, int) and not isinstance(v, bool) else None
        return None
    if k == "cast":
        return "int" if e[1] in INT_TYPES or e[1].startswith("ENUM") else ("float" if e[1] == "double" else None)
    if k == "par":
        return expr_type(e[1], ctx)
    if k == "bin" and e[1] in "+-*%":
        a, b = expr_type(e[2], ctx), expr_type(e[3], ctx)
        return "int" if a == "int" and b == "int" else None
    if k == "un" and e[1] == "-":
        return expr_type(e[2], ctx)
    return None


def emit(e, ctx, prec=0):
    k = e[0]
    if k == "num":
        v = e[1]
        return v
    if k == "str":
        return e[1]
    if k == "id":
        return emit_id(e[1], ctx)
    if k == "par":
        return "(" + emit(e[1], ctx) + ")"
    if k == "mem":
        return emit(e[1], ctx, 20) + "." + e[2]
    if k == "idx":
        return emit(e[1], ctx, 20) + "[" + emit(e[2], ctx) + "]"
    if k == "cast":
        t = e[1]
        inner = emit(e[2], ctx)
        if t == "double" or t == "float":
            return f"float({inner})"
        if t in INT_TYPES or t.startswith("ENUM"):
            return f"int({inner})"
        if t == "string":
            return f"str({inner})"
        if t == "bool":
            return f"bool({inner})"
        return inner
    if k == "un":
        op = e[1]
        if op == "!":
            s = "not " + emit(e[2], ctx, 15)
            return f"({s})" if prec > 3 else s
        return op + emit(e[2], ctx, 16)
    if k == "tern":
        s = f"{emit(e[2], ctx, 1)} if {emit(e[1], ctx, 1)} else {emit(e[3], ctx, 1)}"
        return f"({s})"
    if k == "bin":
        op = e[1]
        pyop = {"&&": "and", "||": "or"}.get(op, op)
        myp = {"or": 1, "and": 2}.get(pyop, BIN_PREC[op] + 2)
        a = emit(e[2], ctx, myp)
        b = emit(e[3], ctx, myp + 1)
        if op == "/" and expr_type(e[2], ctx) == "int" and expr_type(e[3], ctx) == "int":
            s = f"CDIV({a}, {b})"
            return s
        s = f"{a} {pyop} {b}"
        if op in ("==", "!=", "<", ">", "<=", ">="):
            myp = 5
        return f"({s})" if myp < prec else s
    if k == "call":
        return emit_call(e, ctx)
    if k in ("post", "pre"):
        raise SyntaxError(f"++/-- dentro de expresion no soportado: {e}")
    if k == "asg":
        raise SyntaxError(f"asignacion dentro de expresion no soportada: {e}")
    raise SyntaxError(str(e))


def lvalue_code(e, ctx):
    return emit(e, ctx)


def emit_call(e, ctx):
    f = e[1]
    args = e[2]
    if f[0] == "id":
        n = f[1]
        if n in REF_FUNCS:
            positions = REF_FUNCS[n]
            out = []
            for i, a in enumerate(args):
                if i in positions:
                    if a[0] == "id" and a[1] in ctx.ref_params:
                        out.append(pyname(a[1]))
                    else:
                        t = ctx.newtmp()
                        lv = lvalue_code(a, ctx)
                        ctx.pre.append(f"{t} = Ref({lv})")
                        ctx.post.append(f"{lv} = {t}.v")
                        out.append(t)
                else:
                    out.append(emit(a, ctx))
            return f"{emit_id(n, ctx)}({', '.join(out)})"
        return f"{emit_id(n, ctx)}({', '.join(emit(a, ctx) for a in args)})"
    if f[0] == "mem":
        meth = f[2]
        obj = emit(f[1], ctx, 20)
        key = meth
        if key in REF_FUNCS:
            positions = REF_FUNCS[key]
            out = []
            for i, a in enumerate(args):
                if i in positions:
                    if a[0] == "id" and a[1] in ctx.ref_params:
                        out.append(pyname(a[1]))
                    else:
                        t = ctx.newtmp()
                        lv = lvalue_code(a, ctx)
                        ctx.pre.append(f"{t} = Ref({lv})")
                        ctx.post.append(f"{lv} = {t}.v")
                        out.append(t)
                else:
                    out.append(emit(a, ctx))
            return f"{obj}.{meth}({', '.join(out)})"
        return f"{obj}.{meth}({', '.join(emit(a, ctx) for a in args)})"
    return f"{emit(f, ctx)}({', '.join(emit(a, ctx) for a in args)})"


def default_value(t, dims):
    if dims:
        base = default_value(t, [])
        code = base
        for d in reversed(dims):
            if d is None:
                code = "[]"
            else:
                code = f"[{code} for _ in range({emit(d, Ctx())})]"
        return code
    if t in ("double", "float"):
        return "0.0"
    if t in INT_TYPES or t.startswith("ENUM"):
        return "0"
    if t == "bool":
        return "False"
    if t == "string":
        return '""'
    if t in STRUCTS:
        return f"{t}()"
    if t in OBJ_CLASSES:
        return f"{t}()"
    return f"{t}()"


class Emitter:
    def __init__(self):
        self.lines = []

    def w(self, ind, s):
        self.lines.append("    " * ind + s)

    def flush_pre(self, ind, ctx):
        for s in ctx.pre:
            self.w(ind, s)
        ctx.pre = []

    def flush_post(self, ind, ctx):
        for s in ctx.post:
            self.w(ind, s)
        ctx.post = []

    def stmt(self, s, ind, ctx):
        k = s[0]
        if k == "block":
            if not s[1]:
                return
            for x in s[1]:
                self.stmt(x, ind, ctx)
            return
        if k == "decl":
            t = s[1]
            for name, dims, init in s[2]:
                if t in INT_TYPES or t.startswith("ENUM"):
                    ctx.var_types[name] = "int"
                elif t in ("double", "float"):
                    ctx.var_types[name] = "float"
                else:
                    ctx.var_types[name] = t
                if init is None:
                    self.w(ind, f"{pyname(name)} = {default_value(t, dims)}")
                else:
                    code = emit(init, ctx)
                    if t in STRUCTS and init[0] in ("id", "mem", "idx"):
                        code = f"copy.copy({code})"
                    if t in INT_TYPES and expr_type(init, ctx) != "int" and init[0] not in ("call",):
                        code = f"int({code})"
                    self.flush_pre(ind, ctx)
                    self.w(ind, f"{pyname(name)} = {code}")
                    self.flush_post(ind, ctx)
            return
        if k == "expr":
            e = s[1]
            if e[0] in ("post", "pre"):
                op = "+=" if e[1] == "++" else "-="
                self.w(ind, f"{lvalue_code(e[2], ctx)} {op} 1")
                return
            if e[0] == "asg":
                op, l, r = e[1], e[2], e[3]
                code = emit(r, ctx)
                lc = lvalue_code(l, ctx)
                if op == "=" and l[0] == "id" and l[1] in getattr(ctx, "struct_ref_params", ()):
                    self.flush_pre(ind, ctx)
                    self.w(ind, f"assign_struct({lc}, {code})")
                    self.flush_post(ind, ctx)
                    return
                if op == "=" and l[0] == "id" and ctx.var_types.get(l[1]) in STRUCTS and r[0] in ("id", "mem", "idx"):
                    code = f"copy.copy({code})"
                if op == "/=" and expr_type(l, ctx) == "int":
                    self.flush_pre(ind, ctx)
                    self.w(ind, f"{lc} = CDIV({lc}, {code})")
                    self.flush_post(ind, ctx)
                    return
                if op == "=" and l[0] == "id" and ctx.var_types.get(l[1]) == "int" and expr_type(r, ctx) != "int" and r[0] not in ("call", "num", "tern"):
                    code = f"int({code})"
                self.flush_pre(ind, ctx)
                self.w(ind, f"{lc} {op} {code}")
                self.flush_post(ind, ctx)
                return
            if e[0] == "call" and e[1][0] == "id":
                n = e[1][1]
                a = e[2]
                if n == "ZeroMemory":
                    self.w(ind, f"{emit(a[0], ctx)}.reset()")
                    return
                if n == "StringReplace":
                    lv = emit(a[0], ctx)
                    self.w(ind, f"{lv} = {lv}.replace({emit(a[1], ctx)}, {emit(a[2], ctx)})")
                    return
                if n == "TimeToStruct":
                    self.w(ind, f"{emit(a[1], ctx)} = TimeToStruct({emit(a[0], ctx)})")
                    return
                if n in ("ArrayInitialize",):
                    self.w(ind, f"{emit(a[0], ctx)} = ArrayInitialize({emit(a[0], ctx)}, {emit(a[1], ctx)})")
                    return
                if n in ("ArraySetAsSeries", "Comment"):
                    return
            if e[0] == "call" and e[1][0] == "mem" and e[1][1] == ("id", "g_logger"):
                self.flush_pre(ind, ctx)
                self.w(ind, emit(e, ctx))
                self.flush_post(ind, ctx)
                return
            code = emit(e, ctx)
            self.flush_pre(ind, ctx)
            self.w(ind, code)
            self.flush_post(ind, ctx)
            return
        if k == "if":
            self.emit_if(s, ind, ctx, first=True)
            return
        if k == "for":
            init, cond, step, body = s[1], s[2], s[3], s[4]
            simple = False
            if init and init[0] == "decl" and len(init[2]) == 1 and cond and cond[0] == "bin" and step:
                var = init[2][0][0]
                start = init[2][0][2]
                if cond[2] == ("id", var) and cond[1] in ("<", "<=", ">=", ">") and step[0] in ("post", "pre") and step[2] == ("id", var):
                    ctx.var_types[var] = "int"
                    sv = emit(start, ctx)
                    lim = emit(cond[3], ctx)
                    if step[1] == "++" and cond[1] in ("<", "<="):
                        end = lim if cond[1] == "<" else f"({lim}) + 1"
                        self.w(ind, f"for {pyname(var)} in range({sv}, {end}):")
                        simple = True
                    elif step[1] == "--" and cond[1] in (">=", ">"):
                        end = f"({lim}) - 1" if cond[1] == ">=" else lim
                        self.w(ind, f"for {pyname(var)} in range({sv}, {end}, -1):")
                        simple = True
            if not simple:
                raise SyntaxError(f"for no simple: {s}")
            n0 = len(self.lines)
            self.stmt(body, ind + 1, ctx)
            if len(self.lines) == n0:
                self.w(ind + 1, "pass")
            return
        if k == "while":
            self.w(ind, f"while {emit(s[1], ctx)}:")
            n0 = len(self.lines)
            self.stmt(s[2], ind + 1, ctx)
            if len(self.lines) == n0:
                self.w(ind + 1, "pass")
            return
        if k == "return":
            if s[1] is None:
                self.w(ind, "return")
                return
            code = emit(s[1], ctx)
            if ctx.post:
                t = ctx.newtmp()
                self.flush_pre(ind, ctx)
                self.w(ind, f"{t} = {code}")
                self.flush_post(ind, ctx)
                self.w(ind, f"return {t}")
            else:
                self.flush_pre(ind, ctx)
                self.w(ind, f"return {code}")
            return
        if k in ("continue", "break"):
            self.w(ind, k)
            return
        raise SyntaxError(str(s))

    def emit_if(self, s, ind, ctx, first):
        _, c, a, b = s
        code = emit(c, ctx)
        if ctx.pre:
            t = ctx.newtmp()
            self.flush_pre(ind, ctx)
            self.w(ind, f"{t} = {code}")
            self.flush_post(ind, ctx)
            code = t
        self.w(ind, f"if {code}:")
        n0 = len(self.lines)
        self.stmt(a, ind + 1, ctx)
        if len(self.lines) == n0:
            self.w(ind + 1, "pass")
        if b is None:
            return
        if b[0] == "if":
            # intentar elif si la condicion no necesita sentencias previas
            probe = Ctx(ctx.cls, ctx.members, ctx.methods, ctx.ref_params, dict(ctx.var_types))
            probe.tmp = ctx.tmp
            emit(b[1], probe)
            if not probe.pre:
                self.lines.append("    " * ind + "el" + "")  # marcador
                self.lines.pop()
                save_len = len(self.lines)
                self.emit_if(b, ind, ctx, first=False)
                self.lines[save_len] = self.lines[save_len].replace("if ", "elif ", 1)
                return
        self.w(ind, "else:")
        n0 = len(self.lines)
        self.stmt(b, ind + 1, ctx)
        if len(self.lines) == n0:
            self.w(ind + 1, "pass")

    def function(self, fn, ind, cls=None, members=(), methods=(), member_types=None):
        params = fn["params"]
        ref_params = set()
        var_types = {}
        for prm in params:
            t = prm["type"]
            if prm["ref"] and not prm["arr"] and (t in PRIMS or t.startswith("ENUM")):
                ref_params.add(prm["name"])
            if t in INT_TYPES or t.startswith("ENUM"):
                var_types[prm["name"]] = "int"
            elif t in ("double", "float"):
                var_types[prm["name"]] = "float"
            else:
                var_types[prm["name"]] = t
        ctx = Ctx(cls, set(members), set(methods), ref_params, var_types)
        ctx.struct_ref_params = {prm["name"] for prm in params if prm["ref"] and prm["type"] in STRUCTS and not prm["arr"]}
        ps = []
        for prm in params:
            s = pyname(prm["name"])
            if prm["default"] is not None:
                s += "=" + emit(prm["default"], Ctx())
            ps.append(s)
        name = "__init__" if fn["name"] == "__ctor__" else fn["name"]
        if cls:
            ps = ["self"] + ps
        self.w(ind, f"def {name}({', '.join(ps)}):")
        n0 = len(self.lines)
        if fn["name"] == "__ctor__" and cls:
            for d in member_types or []:
                t = d[1]
                for mname, dims, init in d[2]:
                    self.w(ind + 1, f"self.{mname} = {default_value(t, dims)}")
        self.stmt(fn["body"], ind + 1, ctx)
        if len(self.lines) == n0:
            self.w(ind + 1, "pass")
        self.w(0, "")


def collect_refs(items):
    for it in items:
        fns = []
        if it[0] == "class":
            fns = it[3]
        elif it[0] == "func":
            fns = [it[1]]
        for fn in fns:
            pos = [i for i, prm in enumerate(fn["params"])
                   if prm["ref"] and not prm["arr"] and (prm["type"] in PRIMS or prm["type"].startswith("ENUM"))]
            if pos:
                REF_FUNCS[fn["name"]] = pos


def translate(src, skip=()):
    items = parse_toplevel(src)
    collect_refs(items)
    em = Emitter()
    for it in items:
        if it[0] == "class":
            _, name, members, methods = it
            mnames = {n for d in members for n, _, _ in d[2]}
            meths = {m["name"] for m in methods}
            em.w(0, f"class {name}:")
            has_ctor = any(m["name"] == "__ctor__" for m in methods)
            if not has_ctor:
                em.w(1, "def __init__(self):")
                any_member = False
                for d in members:
                    for mname, dims, init in d[2]:
                        em.w(2, f"self.{mname} = {default_value(d[1], dims)}")
                        any_member = True
                if not any_member:
                    em.w(2, "pass")
                em.w(0, "")
            for m in methods:
                if m["name"] in skip:
                    continue
                em.function(m, 1, name, mnames, meths, members)
        elif it[0] == "func":
            if it[1]["name"] in skip:
                continue
            em.function(it[1], 0)
    return "\n".join(em.lines) + "\n"


def register_refs_from(paths):
    for path in paths:
        collect_refs(parse_toplevel(open(path, encoding="utf-8", errors="ignore").read()))


if __name__ == "__main__":
    src_path, out_path = sys.argv[1], sys.argv[2]
    skip = set()
    extra = []
    args = sys.argv[3:]
    i = 0
    while i < len(args):
        if args[i] == "--skip":
            skip = set(args[i + 1].split(","))
            i += 2
        elif args[i] == "--refs":
            extra = args[i + 1].split(",")
            i += 2
        else:
            i += 1
    register_refs_from(extra)
    src = open(src_path, encoding="utf-8", errors="ignore").read()
    out = translate(src, skip)
    header = f'"""Traducido automaticamente desde {src_path.split("/")[-1]} (CAVB v3). No editar a mano."""\n' \
             "import copy  # noqa: F401\n\nfrom ..mql import *  # noqa: F401,F403\nfrom ..types import *  # noqa: F401,F403\nfrom ..config import C  # noqa: F401\n\n\n"
    open(out_path, "w").write(header + out)
    print("ok", out_path, len(out.splitlines()), "lineas")
