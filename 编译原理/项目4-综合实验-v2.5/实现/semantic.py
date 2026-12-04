"""符号表、静态检查、初始化展开以及类型化 IR 翻译。"""
from dataclasses import dataclass
import math
import struct
from lexer import CompileError
from ir import Type, Module, Function, Builder, verify


@dataclass
class Symbol:
    name: str
    type: Type
    storage: str
    const: bool = False
    constant: int | float | None = None
    function: bool = False
    params: tuple[Type, ...] = ()


BUILTINS = {
    'getint': ('int', []), 'getch': ('int', []), 'getfloat': ('float', []),
    'getarray': ('int', [Type('int', (None,))]), 'getfarray': ('int', [Type('float', (None,))]),
    'putint': ('void', [Type('int')]), 'putch': ('void', [Type('int')]),
    'putfloat': ('void', [Type('float')]),
    'putarray': ('void', [Type('int'), Type('int', (None,))]),
    'putfarray': ('void', [Type('int'), Type('float', (None,))]),
    'starttime': ('void', []), 'stoptime': ('void', []),
}


def f32(value):
    try:
        return struct.unpack('f', struct.pack('f', value))[0]
    except (OverflowError, struct.error) as error:
        raise ValueError('float32 超出范围') from error


def int32(value):
    return (int(value) + 2**31) % 2**32 - 2**31


class Analyzer:
    def __init__(self):
        self.module = Module()
        self.scopes: list[dict[str, Symbol]] = [{}]
        self.builder = None
        self.function = None
        self.loops = []
        self.symbol_id = 0
        for name, (ret, params) in BUILTINS.items():
            self.scopes[0][name] = Symbol(name, Type(ret), '@' + name, function=True, params=tuple(params))
            self.module.externals.append({'name': name, 'returns': ret, 'params': [str(p) for p in params]})

    def fail(self, n, number, text):
        raise CompileError(str(number), n.line, n.column, text)

    def lookup(self, name, n, call=False):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        self.fail(n, 3 if call else 1, f'未声明的标识符 {name}')

    def declare(self, n, name, type, const=False, function=False, params=()):
        scope = self.scopes[-1]
        if name in scope:
            self.fail(n, 4 if function else 2, f'重复定义 {name}')
        self.symbol_id += 1
        sym = Symbol(name, type, f'@{name}' if len(self.scopes) == 1 else f'%s{self.symbol_id}_{name}', const, function=function, params=tuple(params))
        scope[name] = sym
        return sym

    def analyze(self, program):
        # 先建立全局常量与对象，再收集函数签名，允许形参维度引用全局 const。
        for n in program.data['items']:
            if n.tag == 'decl':
                self.declaration(n)
        for n in program.data['items']:
            if n.tag == 'function':
                params = []
                for p in n.data['params']:
                    dims = tuple(None if dim is None else self.dimension(dim) for dim in p.data['dims'])
                    params.append(Type(p.data['base'], dims))
                sym = self.declare(n, n.data['name'], Type(n.data['ret']), function=True, params=params)
                n.data['signature'] = sym
        for n in program.data['items']:
            if n.tag == 'function':
                self.analyze_function(n)
        verify(self.module)
        return self.module

    def dimension(self, n):
        value, type = self.constant(n)
        if type != 'int' or value <= 0:
            self.fail(n, 13, '数组维度必须是正整数常量表达式')
        return value

    def constant(self, n):
        if n.tag == 'number':
            value = n.data['value']
            return int32(value) if n.data['base'] == 'int' else value, n.data['base']
        if n.tag == 'var' and not n.data['indexes']:
            sym = self.lookup(n.data['name'], n)
            if sym.constant is not None and not sym.type.dims:
                return sym.constant, sym.type.base
        if n.tag == 'unary':
            value, typ = self.constant(n.data['value'])
            if n.data['op'] == '!':
                return int(not value), 'int'
            return ((-value if n.data['op'] == '-' else value) if typ == 'float' else int32(-value if n.data['op'] == '-' else value)), typ
        if n.tag == 'binary':
            a, ta = self.constant(n.data['left'])
            b, tb = self.constant(n.data['right'])
            op = n.data['op']
            typ = 'float' if 'float' in (ta, tb) else 'int'
            if op == '%' and typ != 'int':
                self.fail(n, 11, '% 仅接受 int')
            if op in ('/', '%') and b == 0:
                self.fail(n, 13, '常量表达式除以零')
            if op == '+': value = a + b
            elif op == '-': value = a - b
            elif op == '*': value = a * b
            elif op == '/': value = a / b if typ == 'float' else math.trunc(a / b)
            elif op == '%': value = a - math.trunc(a / b) * b
            else: self.fail(n, 13, '常量表达式中存在条件运算符')
            return (f32(value) if typ == 'float' else int32(value)), typ
        self.fail(n, 13, '此处必须使用常量表达式')

    def cast_constant(self, n, value, source, target):
        if source == target: return value
        try:
            return f32(value) if target == 'float' else int32(math.trunc(value))
        except (ValueError, OverflowError) as error:
            self.fail(n, 13, f'常量无法转换到 {target}: {error}')

    def flatten(self, n, dims):
        """花括号按行优先子数组边界对齐；省略位置用 None 补零。"""
        size = math.prod(dims) if dims else 1
        result = [None] * size
        def place(init, start, shape):
            width = math.prod(shape) if shape else 1
            if init.tag != 'init':
                if start >= size: self.fail(init, 13, '初始化项过多')
                result[start] = init
                return 1
            position = 0
            sub = math.prod(shape[1:]) if len(shape) > 1 else 1
            for child in init.data['items']:
                if child.tag == 'init' and len(shape) > 1:
                    position = (position + sub - 1) // sub * sub
                    if position + sub > width: self.fail(child, 13, '初始化项超过数组大小')
                    place(child, start + position, shape[1:])
                    position += sub
                else:
                    if position >= width: self.fail(child, 13, '初始化项超过数组大小')
                    position += place(child, start + position, shape if child.tag == 'init' else ())
            return width
        place(n, 0, dims)
        return result

    def declaration(self, n):
        d = n.data
        dimensions = tuple(self.dimension(dim) for dim in d['dims'])
        typ = Type(d['base'], dimensions)
        sym = self.declare(n, d['name'], typ, const=d['const'])
        d['storage'] = sym.storage
        global_var = self.builder is None
        init = self.flatten(d['init'], dimensions) if d['init'] is not None else None
        if d['const'] and init is None:
            self.fail(n, 13, 'const 必须初始化')
        if global_var or d['const']:
            values = []
            for item in init or [None] * (math.prod(dimensions) if dimensions else 1):
                if item is None:
                    values.append(0 if typ.base == 'int' else 0.0)
                else:
                    value, base = self.constant(item)
                    values.append(self.cast_constant(item, value, base, typ.base))
            if d['const'] and not dimensions:
                sym.constant = values[0]
        if global_var:
            self.module.globals.append({'storage': sym.storage, 'name': sym.name, 'type': str(typ), 'const': sym.const, 'initial': values})
            return
        self.builder.emit('alloc', sym.storage, type=typ)
        if init is not None:
            for index, item in enumerate(init):
                address = sym.storage
                if dimensions:
                    address = self.builder.emit('addr', sym.storage, index * 4, type=f'ptr<{typ.base}>', result=True)
                value = (0 if typ.base == 'int' else 0.0) if item is None else self.cast(self.expression(item), typ.base, item)[0]
                self.builder.emit('store', address, value, type=typ.base)

    def analyze_function(self, n):
        sym = n.data['signature']
        fn = Function(sym.name, sym.type.base, [])
        self.module.functions.append(fn)
        self.function, self.builder = fn, Builder(fn)
        self.scopes.append({})
        for param, typ in zip(n.data['params'], sym.params):
            ps = self.declare(param, param.data['name'], typ)
            fn.params.append({'name': ps.name, 'storage': ps.storage, 'type': str(typ)})
        self.block(n.data['body'], new_scope=False)
        if not fn.instructions or fn.instructions[-1].op != 'return':
            if fn.returns == 'void': self.builder.emit('return')
            else: self.builder.emit('return', 0 if fn.returns == 'int' else 0.0)
        self.scopes.pop()
        self.function = self.builder = None

    def block(self, n, new_scope=True):
        if new_scope: self.scopes.append({})
        for item in n.data['items']:
            if item.tag == 'decl': self.declaration(item)
            else: self.statement(item)
        if new_scope: self.scopes.pop()

    def statement(self, n):
        tag, d = n.tag, n.data
        if tag == 'block': return self.block(n)
        if tag == 'empty': return
        if tag == 'exprstmt': self.expression(d['value']); return
        if tag == 'assign':
            address, typ, sym = self.address(d['target'])
            if sym.const: self.fail(n, 13, '不能修改 const')
            if typ.dims: self.fail(n, 12, '不能给数组赋值')
            value = self.cast(self.expression(d['value']), typ.base, n)[0]
            self.builder.emit('store', address, value, type=typ.base)
            return
        if tag == 'return':
            if d['value'] is None:
                if self.function.returns != 'void': self.fail(n, 10, '非 void 函数缺少返回值')
                self.builder.emit('return')
            else:
                if self.function.returns == 'void': self.fail(n, 10, 'void 函数不能返回值')
                value = self.cast(self.expression(d['value']), self.function.returns, n)[0]
                self.builder.emit('return', value)
            return
        if tag in ('break', 'continue'):
            if not self.loops: self.fail(n, 13, f'{tag} 必须位于循环内')
            self.builder.emit('jump', self.loops[-1][tag])
            return
        if tag == 'if':
            yes, no, end = (self.builder.unique('L') for _ in range(3))
            self.condition(d['cond'], yes, no)
            self.builder.mark(yes); self.statement(d['yes']); self.builder.emit('jump', end)
            self.builder.mark(no)
            if d['no']: self.statement(d['no'])
            self.builder.emit('jump', end); self.builder.mark(end)
            return
        if tag == 'while':
            begin, body, end = (self.builder.unique('L') for _ in range(3))
            self.builder.mark(begin); self.condition(d['cond'], body, end)
            self.builder.mark(body)
            self.loops.append({'break': end, 'continue': begin})
            self.statement(d['body']); self.loops.pop()
            self.builder.emit('jump', begin); self.builder.mark(end)
            return
        self.fail(n, 13, f'未知语句 {tag}')

    def condition(self, n, yes, no):
        if n.tag == 'binary' and n.data['op'] in ('&&', '||'):
            mid = self.builder.unique('L')
            if n.data['op'] == '&&':
                self.condition(n.data['left'], mid, no)
                self.builder.mark(mid); self.condition(n.data['right'], yes, no)
            else:
                self.condition(n.data['left'], yes, mid)
                self.builder.mark(mid); self.condition(n.data['right'], yes, no)
            return
        value, typ = self.expression(n)
        if typ.dims or typ.base == 'void': self.fail(n, 11, '条件需要数值类型')
        self.builder.emit('branch', value, yes, no, type=typ.base)

    def address(self, n):
        sym = self.lookup(n.data['name'], n)
        if sym.function: self.fail(n, 6, '不能把函数名当变量使用')
        typ = sym.type
        if n.data['indexes'] and not typ.dims: self.fail(n, 8, '非数组对象不能下标访问')
        if len(n.data['indexes']) > len(typ.dims): self.fail(n, 8, '数组下标数量过多')
        address = sym.storage
        offset = None
        for position, index in enumerate(n.data['indexes']):
            value, index_type = self.expression(index)
            if index_type != Type('int'): self.fail(index, 7, '数组下标必须为 int')
            stride = 4 * math.prod(dim for dim in typ.dims[position + 1:] if dim is not None)
            term = self.builder.emit('binary', '*', value, stride, type='int', result=True)
            offset = term if offset is None else self.builder.emit('binary', '+', offset, term, type='int', result=True)
        remaining = Type(typ.base, typ.dims[len(n.data['indexes']):])
        if offset is not None:
            address = self.builder.emit('addr', address, offset, type=f'ptr<{remaining}>', result=True)
        return address, remaining, sym

    def cast(self, operand, target, n):
        value, typ = operand
        if typ.dims or typ.base == 'void': self.fail(n, 12, f'不能将 {typ} 转为 {target}')
        if typ.base != target:
            value = self.builder.emit('convert', 'i2f' if target == 'float' else 'f2i', value, type=target, result=True)
        return value, Type(target)

    def expression(self, n):
        tag, d = n.tag, n.data
        if tag == 'number': return (int32(d['value']) if d['base'] == 'int' else d['value']), Type(d['base'])
        if tag == 'var':
            address, typ, _ = self.address(n)
            if typ.dims: return address, typ
            return self.builder.emit('load', address, type=typ, result=True), typ
        if tag == 'call':
            sym = self.lookup(d['name'], n, call=True)
            if not sym.function: self.fail(n, 5, '变量不能当函数调用')
            if len(d['args']) != len(sym.params): self.fail(n, 9, '实参数量不匹配')
            args = []
            for arg, param in zip(d['args'], sym.params):
                value, typ = self.expression(arg)
                if param.dims:
                    if not typ.dims or typ.base != param.base or len(typ.dims) != len(param.dims) or typ.dims[1:] != param.dims[1:]:
                        self.fail(arg, 9, f'数组实参类型 {typ} 与形参 {param} 不匹配')
                    args.append(value)
                else:
                    if typ.dims or typ.base == 'void': self.fail(arg, 9, '实参类型不匹配')
                    args.append(self.cast((value, typ), param.base, arg)[0])
            result = self.builder.emit('call', sym.name, args, type=sym.type.base, result=sym.type.base != 'void')
            return result, sym.type
        if tag == 'unary':
            value, typ = self.expression(d['value'])
            if typ.dims or typ.base == 'void': self.fail(n, 11, '一元运算需要数值类型')
            out_typ = Type('int') if d['op'] == '!' else typ
            return self.builder.emit('unary', d['op'], value, type=out_typ, result=True), out_typ
        if tag == 'binary':
            op = d['op']
            if op in ('&&', '||'): self.fail(n, 11, '逻辑运算只用于条件')
            a, ta = self.expression(d['left'])
            b, tb = self.expression(d['right'])
            if ta.dims or tb.dims or ta.base == 'void' or tb.base == 'void': self.fail(n, 11, '运算符需要标量数值')
            if op == '%' and (ta.base != 'int' or tb.base != 'int'): self.fail(n, 11, '% 仅接受 int')
            base = 'float' if ta.base == 'float' or tb.base == 'float' else 'int'
            a = self.cast((a, ta), base, n)[0]; b = self.cast((b, tb), base, n)[0]
            result_type = Type('int') if op in ('<', '<=', '>', '>=', '==', '!=') else Type(base)
            kind = 'compare' if result_type.base == 'int' and op in ('<', '<=', '>', '>=', '==', '!=') else 'binary'
            return self.builder.emit(kind, op, a, b, type=result_type, result=True), result_type
        self.fail(n, 13, f'未知表达式 {tag}')


def analyze(program):
    return Analyzer().analyze(program)
