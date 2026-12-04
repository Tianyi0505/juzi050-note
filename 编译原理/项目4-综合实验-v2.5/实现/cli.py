"""python cli.py source.sy --stage tokens|ast|ir --check-ir"""
import argparse
from dataclasses import asdict
import json
import sys
from pathlib import Path
from lexer import tokenize, CompileError
from parser import parse
from semantic import analyze
from ir import verify


def compile_source(source: str, stage='ir', check_ir=False):
    tokens = tokenize(source)
    if stage == 'tokens':
        return [asdict(token) for token in tokens]
    tree = parse(tokens)
    if stage == 'ast':
        return asdict(tree)
    module = analyze(tree)
    if check_ir:
        verify(module)
    return module.export()


def main(argv=None):
    parser = argparse.ArgumentParser(description='SysY2022 Python 前端')
    parser.add_argument('source', type=Path)
    parser.add_argument('--stage', choices=('tokens', 'ast', 'ir'), default='ir')
    parser.add_argument('--check-ir', action='store_true', help='执行 IR 结构/类型/引用核验（不是程序执行）')
    parser.add_argument('-o', '--output', type=Path)
    args = parser.parse_args(argv)
    try:
        result = compile_source(args.source.read_text(encoding='utf-8'), args.stage, args.check_ir)
    except (CompileError, ValueError) as error:
        print(f'{args.source}: {error}', file=sys.stderr)
        return 1
    output = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        args.output.write_text(output, encoding='utf-8')
    else:
        sys.stdout.write(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
