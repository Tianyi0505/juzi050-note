"""递归下降语法。Node(tag, pos, data) 的 data 为结构化字段，不丢失源码位置。"""
from dataclasses import dataclass, field
from typing import Any
from lexer import Token, CompileError


@dataclass
class Node:
    tag: str
    line: int
    column: int
    data: dict[str, Any] = field(default_factory=dict)


def node(tag, token, **data):
    return Node(tag, token.line, token.column, data)


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens, self.i, self.condition_mode = tokens, 0, False

    @property
    def t(self):
        return self.tokens[self.i]

    def peek(self, n=1):
        return self.tokens[self.i + n].kind

    def take(self, kind=None):
        t = self.t
        if kind and t.kind != kind:
            raise CompileError('B', t.line, t.column, f'预期 {kind}，实际 {t.kind}')
        self.i += 1
        return t

    def accept(self, kind):
        if self.t.kind == kind:
            return self.take()
        return None

    def parse(self):
        items = []
        while self.t.kind != 'EOF':
            if self.t.kind == 'const' or self.t.kind in ('int', 'float') and self.peek(2) != '(':
                items.extend(self.decl())
            elif self.t.kind in ('int', 'float', 'void'):
                items.append(self.function())
            else:
                self.take('int')
        return Node('program', 1, 1, {'items': items})

    def dims(self, param=False):
        result = []
        while self.accept('['):
            if param and not result:
                result.append(None)
            else:
                result.append(self.expr())
            self.take(']')
        return result

    def decl(self):
        start = self.t
        const = self.accept('const') is not None
        base = self.take().kind
        if base not in ('int', 'float'):
            raise CompileError('B', start.line, start.column, '声明必须使用 int 或 float')
        out = []
        while True:
            name = self.take('IDENT')
            dims = self.dims()
            init = self.initializer() if self.accept('=') else None
            if const and init is None:
                raise CompileError('B', name.line, name.column, 'const 必须初始化')
            out.append(node('decl', name, name=name.text, base=base, const=const, dims=dims, init=init))
            if not self.accept(','):
                break
        self.take(';')
        return out

    def initializer(self):
        if start := self.accept('{'):
            values = []
            if self.t.kind != '}':
                values.append(self.initializer())
                while self.accept(',') and self.t.kind != '}':
                    values.append(self.initializer())
            self.take('}')
            return node('init', start, items=values)
        return self.expr()

    def function(self):
        ret = self.take()
        name = self.take('IDENT')
        self.take('(')
        params = []
        if self.t.kind != ')':
            while True:
                base = self.take()
                if base.kind not in ('int', 'float'):
                    raise CompileError('B', base.line, base.column, '参数只能使用 int 或 float')
                n = self.take('IDENT')
                params.append(node('param', n, name=n.text, base=base.kind, dims=self.dims(param=True)))
                if not self.accept(','):
                    break
        self.take(')')
        body = self.block()
        return node('function', ret, name=name.text, ret=ret.kind, params=params, body=body)

    def block(self):
        start = self.take('{')
        items = []
        while self.t.kind != '}':
            if self.t.kind == 'EOF':
                self.take('}')
            if self.t.kind in ('const', 'int', 'float'):
                items.extend(self.decl())
            else:
                items.append(self.stmt())
        self.take('}')
        return node('block', start, items=items)

    def stmt(self):
        start = self.t
        if start.kind == '{':
            return self.block()
        if start.kind == 'if':
            self.take(); self.take('('); cond = self.cond(); self.take(')')
            yes = self.stmt()
            no = self.stmt() if self.accept('else') else None
            return node('if', start, cond=cond, yes=yes, no=no)
        if start.kind == 'while':
            self.take(); self.take('('); cond = self.cond(); self.take(')')
            return node('while', start, cond=cond, body=self.stmt())
        if start.kind in ('break', 'continue'):
            self.take(); self.take(';')
            return node(start.kind, start)
        if start.kind == 'return':
            self.take()
            expr = None if self.t.kind == ';' else self.expr()
            self.take(';')
            return node('return', start, value=expr)
        if self.accept(';'):
            return node('empty', start)
        value = self.expr()
        if self.accept('='):
            if value.tag != 'var':
                raise CompileError('B', value.line, value.column, '赋值左侧必须为左值')
            rhs = self.expr()
            self.take(';')
            return node('assign', start, target=value, value=rhs)
        self.take(';')
        return node('exprstmt', start, value=value)

    # Exp = AddExp；关系与逻辑操作只允许出现在 Cond 中。
    PRECEDENCE = {'||': 1, '&&': 2, '==': 3, '!=': 3, '<': 4, '<=': 4, '>': 4, '>=': 4,
                  '+': 5, '-': 5, '*': 6, '/': 6, '%': 6}

    def expr(self):
        return self.binary(5)

    def cond(self):
        previous = self.condition_mode
        self.condition_mode = True
        try:
            return self.binary(1)
        finally:
            self.condition_mode = previous

    def binary(self, minimum):
        left = self.unary()
        while self.t.kind in self.PRECEDENCE and self.PRECEDENCE[self.t.kind] >= minimum:
            op = self.take()
            right = self.binary(self.PRECEDENCE[op.kind] + 1)
            left = node('binary', op, op=op.kind, left=left, right=right)
        return left

    def unary(self):
        if self.t.kind in ('+', '-', '!'):
            op = self.take()
            return node('unary', op, op=op.kind, value=self.unary())
        if self.accept('('):
            value = self.cond() if self.condition_mode else self.expr()
            self.take(')')
            return value
        if self.t.kind in ('INT_CONST', 'FLOAT_CONST'):
            t = self.take()
            return node('number', t, value=t.value, base='int' if t.kind == 'INT_CONST' else 'float')
        t = self.take('IDENT')
        if self.accept('('):
            args = []
            if self.t.kind != ')':
                args.append(self.expr())
                while self.accept(','):
                    args.append(self.expr())
            self.take(')')
            return node('call', t, name=t.text, args=args)
        indexes = []
        while self.accept('['):
            indexes.append(self.expr()); self.take(']')
        return node('var', t, name=t.text, indexes=indexes)

def parse(tokens):
    return Parser(tokens).parse()
