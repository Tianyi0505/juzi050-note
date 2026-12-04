"""SysY2022 扫描器。Token(kind, text, value, line, column) 是语法分析的唯一输入。"""
from dataclasses import dataclass
import re
import struct


class CompileError(Exception):
    def __init__(self, kind, line, column, message):
        self.kind, self.line, self.column, self.message = kind, line, column, message
        super().__init__(f"{kind} at {line}:{column}: {message}")


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    value: int | float | None
    line: int
    column: int


KEYWORDS = set('const int float void if else while break continue return'.split())
PUNCT = set('+-*/%!<>=;:,(){}[]')
NUMBER = re.compile(r'(?:0[xX](?:(?:[0-9a-fA-F]+(?:\.[0-9a-fA-F]*)?|\.[0-9a-fA-F]+)[pP][+-]?\d+|[0-9a-fA-F]+)|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)')
IDENT = re.compile(r'[A-Za-z_][A-Za-z_0-9]*')


def tokenize(source: str) -> list[Token]:
    out, i, line, col = [], 0, 1, 1
    while i < len(source):
        start_line, start_col = line, col
        if source[i].isspace():
            lexeme = source[i]
        elif source.startswith('//', i):
            lexeme = source[i:source.find('\n', i) if '\n' in source[i:] else len(source)]
        elif source.startswith('/*', i):
            end = source.find('*/', i + 2)
            if end < 0:
                raise CompileError('A', line, col, '未终止的块注释')
            lexeme = source[i:end + 2]
        else:
            match = NUMBER.match(source, i) if source[i].isdigit() or source[i] == '.' else None
            if match:
                lexeme = match.group()
                if match.end() < len(source) and (source[match.end()].isalnum() or source[match.end()] == '_'):
                    raise CompileError('A', line, col, '非法数值字面量')
                floating = '.' in lexeme or bool(re.search('[pPeE]', lexeme)) and not (lexeme.lower().startswith('0x') and 'p' not in lexeme.lower())
                try:
                    if floating:
                        raw = float.fromhex(lexeme) if lexeme.lower().startswith('0x') else float(lexeme)
                        value = struct.unpack('f', struct.pack('f', raw))[0]
                        kind = 'FLOAT_CONST'
                    else:
                        base = 16 if lexeme.lower().startswith('0x') else 8 if len(lexeme) > 1 and lexeme.startswith('0') else 10
                        value = int(lexeme, base)
                        if value > 0xffffffff:
                            raise ValueError('整数超过 32 位')
                        kind = 'INT_CONST'
                except (ValueError, OverflowError, struct.error) as error:
                    raise CompileError('A', line, col, f'非法或超出范围的数值 {lexeme}: {error}') from error
                out.append(Token(kind, lexeme, value, line, col))
            elif (match := IDENT.match(source, i)):
                lexeme = match.group()
                out.append(Token(lexeme if lexeme in KEYWORDS else 'IDENT', lexeme, None, line, col))
            elif source.startswith(('<=', '>=', '==', '!=', '&&', '||'), i):
                lexeme = source[i:i + 2]
                out.append(Token(lexeme, lexeme, None, line, col))
            elif source[i] in PUNCT:
                lexeme = source[i]
                out.append(Token(lexeme, lexeme, None, line, col))
            else:
                raise CompileError('A', line, col, f'非法字符 {source[i]!r}')
        line += lexeme.count('\n')
        col = len(lexeme.rsplit('\n', 1)[-1]) + 1 if '\n' in lexeme else col + len(lexeme)
        i += len(lexeme)
    out.append(Token('EOF', '', None, line, col))
    return out
