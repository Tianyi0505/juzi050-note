"""类型化非 SSA 三地址 IR：storage 是地址，%t 是值；所有跳转目标在同一函数。"""
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass(frozen=True)
class Type:
    base: str
    dims: tuple[int | None, ...] = ()

    def __str__(self):
        return self.base + ''.join(f'[{n if n is not None else ""}]' for n in self.dims)


@dataclass
class Instruction:
    op: str
    args: list[Any] = field(default_factory=list)
    result: str | None = None
    type: str | None = None


@dataclass
class Function:
    name: str
    returns: str
    params: list[dict]
    instructions: list[Instruction] = field(default_factory=list)


@dataclass
class Module:
    globals: list[dict] = field(default_factory=list)
    functions: list[Function] = field(default_factory=list)
    externals: list[dict] = field(default_factory=list)

    def export(self):
        return asdict(self)


class Builder:
    def __init__(self, function):
        self.function, self.counter = function, 0

    def unique(self, prefix):
        self.counter += 1
        return f'{prefix}{self.counter}'

    def emit(self, op, *args, type=None, result=False):
        destination = self.unique('%t') if result else None
        self.function.instructions.append(Instruction(op, list(args), destination, str(type) if type is not None else None))
        return destination

    def mark(self, label):
        self.emit('label', label)


def verify(module: Module):
    """核验定义、主要操作数类型、调用签名和标签引用。非执行验证。"""
    signatures = {f.name: (f.returns, [p['type'] for p in f.params]) for f in module.functions}
    signatures.update({e['name']: (e['returns'], e['params']) for e in module.externals})
    seen_funcs = set()
    for function in module.functions:
        assert function.name not in seen_funcs, f'重复函数 {function.name}'
        seen_funcs.add(function.name)
        definitions = {p['storage']: p['type'] for p in function.params}
        definitions.update({g['storage']: g['type'] for g in module.globals})
        labels = [i.args[0] for i in function.instructions if i.op == 'label']
        assert len(labels) == len(set(labels)), f'{function.name}: 重复标签'
        branches = {'jump': (0,), 'branch': (1, 2)}
        producing = {'load', 'addr', 'binary', 'unary', 'convert', 'compare', 'call'}
        valid = producing | {'alloc', 'store', 'jump', 'branch', 'label', 'return', 'param'}
        for instr in function.instructions:
            assert instr.op in valid, f'未知指令 {instr.op}'
            assert (instr.result is not None) == (instr.op in producing and (instr.op != 'call' or instr.type != 'void')), f'缺少结果 {instr}'
            if instr.op == 'alloc':
                assert instr.args[0] not in definitions
                definitions[instr.args[0]] = instr.type
            if instr.op in branches:
                for index in branches[instr.op]:
                    assert instr.args[index] in labels, f'未定义标签 {instr.args[index]}'
            for arg in instr.args:
                if isinstance(arg, str) and (arg.startswith('%t') or arg.startswith('%s')):
                    assert arg in definitions, f'未定义值 {arg}'
            def kind(value):
                if isinstance(value, str) and (value.startswith('%t') or value.startswith('%s')):
                    assert value in definitions, f'未定义值 {value}'
                    return definitions[value]
                if isinstance(value, str) and value.startswith('@'):
                    assert value in definitions, f'未定义地址 {value}'
                    return definitions[value]
                return 'float' if isinstance(value, float) else 'int'
            if instr.op == 'load':
                assert kind(instr.args[0]) == instr.type or kind(instr.args[0]) == f'ptr<{instr.type}>'
            if instr.op == 'store':
                assert kind(instr.args[0]) == instr.type or kind(instr.args[0]) == f'ptr<{instr.type}>'
                assert kind(instr.args[1]) == instr.type
            if instr.op == 'binary':
                assert kind(instr.args[1]) == kind(instr.args[2]) == instr.type
                assert instr.type in ('int', 'float')
            if instr.op == 'compare':
                assert kind(instr.args[1]) == kind(instr.args[2])
                assert kind(instr.args[1]) in ('int', 'float') and instr.type == 'int'
            if instr.op == 'unary':
                assert kind(instr.args[1]) in ('int', 'float')
                assert instr.type == ('int' if instr.args[0] == '!' else kind(instr.args[1]))
            if instr.op == 'convert':
                assert kind(instr.args[1]) == ('int' if instr.args[0] == 'i2f' else 'float')
                assert instr.type == ('float' if instr.args[0] == 'i2f' else 'int')
            if instr.op == 'addr':
                assert instr.type.startswith('ptr<') and kind(instr.args[1]) == 'int'
            if instr.op == 'call':
                assert instr.args[0] in signatures, f'未知调用 {instr.args[0]}'
                ret, params = signatures[instr.args[0]]
                assert ret == instr.type and len(instr.args[1]) == len(params)
                for arg, param in zip(instr.args[1], params):
                    actual = kind(arg)
                    shape_match = '[' in param and '[' in actual and param[:param.index('[')] == actual[:actual.index('[')] and param[param.index(']') + 1:] == actual[actual.index(']') + 1:]
                    assert actual == param or shape_match, f'调用参数类型不匹配 {instr}'
            if instr.op == 'return':
                assert (len(instr.args) == 0) == (function.returns == 'void')
                if instr.args: assert kind(instr.args[0]) == function.returns
            if instr.op == 'branch':
                assert kind(instr.args[0]) in ('int', 'float')
            if instr.result:
                assert instr.type and instr.result not in definitions
                definitions[instr.result] = instr.type
    return True
