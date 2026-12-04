"""真实调用学生前端的回归测试；python 实现/test_frontend.py --json 实现/test-results.json"""
import argparse
import json
from pathlib import Path
from cli import compile_source
from lexer import CompileError
from ir import Module, Function, Instruction, verify

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / '学生配套' / 'testbench' / 'testcases' / 'student'
NEGATIVE = {
    '1-undefined-variable': ('int main(){return x;}', '1'),
    '2-repeated-variable': ('int main(){int x;int x;return 0;}', '2'),
    '3-undefined-function': ('int main(){return f();}', '3'),
    '4-repeated-function': ('int f(){return 1;} int f(){return 2;}', '4'),
    '5-variable-called': ('int main(){int x;return x();}', '5'),
    '6-function-as-value': ('int f(){return 1;} int main(){return f;}', '6'),
    '7-float-index': ('int main(){int a[2];return a[1.5];}', '7'),
    '8-scalar-index': ('int main(){int x;return x[0];}', '8'),
    '9-argument-count': ('int f(int a){return a;} int main(){return f(1,2);}', '9'),
    '9-array-argument-shape': ('int f(int a[][3]){return 0;} int main(){int b[2][4];return f(b);}', '9'),
    '10-return-value': ('void f(){return 1;}', '10'),
    '11-float-modulo': ('int main(){return 1.0%2;}', '11'),
    '12-assign-array': ('int main(){int a[2];a=1;return 0;}', '12'),
    '13-const-assignment': ('int main(){const int a=1;a=2;return 0;}', '13'),
    '13-break': ('int main(){break;return 0;}', '13'),
    '13-dimension': ('int main(){int a[0];return 0;}', '13'),
    'A-invalid': ('int main(){@return 0;}', 'A'),
    'A-unclosed-comment': ('int main(){/*', 'A'),
    'A-bad-octal': ('int main(){return 09;}', 'A'),
    'B-invalid': ('int main(){int x=;return 0;}', 'B'),
    'B-exp-vs-cond': ('int main(){return 1<2;}', 'B'),
}
POSITIVE = {
    'numeric-bases': 'int main(){int a=010;int b=0x10;float c=0x1.8p+1;return a+b+c;}',
    'nested-condition': 'int main(){int x=2;if((x>1) && (x<3))return 1;return 0;}',
    'nested-array-init': 'int main(){int a[2][3]={{1},{2,3}};return a[1][1];}',
    'global-zero': 'int x;int main(){return x;}',
    'recursive-later-function': 'int main(){return fact(3);}int fact(int n){if(n<=1)return 1;return n*fact(n-1);}',
    'float-conversion': 'int main(){float x=2;return x*1.5;}',
    'while-continue-break': 'int main(){int x=0;while(x<10){x=x+1;if(x<2)continue;break;}return x;}',
    'inner-scope': 'int main(){int a=1;{int a=2;}return a;}',
    'array-param': 'float f(float a[][3]){return a[1][0];}int main(){float x[2][3]={{1},{2}};return f(x);}',
}


def run():
    results = []
    for file in sorted(PUBLIC.glob('*.sy')):
        try:
            ir = compile_source(file.read_text(encoding='utf-8'), check_ir=True)
            results.append({'case': file.name, 'group': 'published-positive', 'ok': True,
                            'functions': len(ir['functions'])})
        except Exception as error:
            results.append({'case': file.name, 'group': 'published-positive', 'ok': False, 'error': str(error)})
    for file in sorted((ROOT / '原创用例').glob('*.sy')):
        try:
            compile_source(file.read_text(encoding='utf-8'), check_ir=True)
            results.append({'case': file.name, 'group': 'original-positive', 'ok': True})
        except Exception as error:
            results.append({'case': file.name, 'group': 'original-positive', 'ok': False, 'error': str(error)})
    for name, source in POSITIVE.items():
        try:
            compile_source(source, check_ir=True)
            results.append({'case': name, 'group': 'added-positive', 'ok': True})
        except Exception as error:
            results.append({'case': name, 'group': 'added-positive', 'ok': False, 'error': str(error)})
    for name, (source, expected) in NEGATIVE.items():
        try:
            compile_source(source, check_ir=True)
            results.append({'case': name, 'group': 'negative', 'ok': False, 'error': '错误程序被接受'})
        except CompileError as error:
            results.append({'case': name, 'group': 'negative', 'ok': error.kind == expected,
                            'expected': expected, 'actual': error.kind, 'position': f'{error.line}:{error.column}'})
        except Exception as error:
            results.append({'case': name, 'group': 'negative', 'ok': False, 'error': str(error)})
    # 反向探针：丢失标签、未定义临时量、调用不存在函数必须被结构检查拒绝。
    malformed = [
        ('missing-label', [Instruction('jump', ['Lmissing'])]),
        ('undefined-value', [Instruction('return', ['%t99'])]),
        ('unknown-call', [Instruction('call', ['ghost', []], '%t1', 'int'), Instruction('return', ['%t1'])]),
        ('wrong-typed-return', [Instruction('return', [2.5])]),
        ('wrong-typed-binary', [Instruction('binary', ['+', 1, 2.0], '%t1', 'int'), Instruction('return', ['%t1'])]),
    ]
    for name, instrs in malformed:
        try:
            verify(Module(functions=[Function('main', 'int', [], instrs)]))
            results.append({'case': name, 'group': 'ir-negative', 'ok': False, 'error': '非法 IR 被接受'})
        except AssertionError:
            results.append({'case': name, 'group': 'ir-negative', 'ok': True})
    summary = {group: {'passed': sum(r['ok'] for r in results if r['group'] == group),
                       'total': sum(r['group'] == group for r in results)}
               for group in ('published-positive', 'original-positive', 'added-positive', 'negative', 'ir-negative')}
    return {'summary': summary, 'cases': results,
            'note': '仅前端接受/拒绝及 IR 结构验证；未执行生成 IR，不代表运行结果正确。'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--json', type=Path)
    args = parser.parse_args()
    report = run()
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.json:
        args.json.write_text(text, encoding='utf-8')
    else:
        print(text)
    for group, count in report['summary'].items():
        print(f"{group}: {count['passed']}/{count['total']}")
    for case in report['cases']:
        if not case['ok']:
            print('FAIL', case)
    raise SystemExit(0 if all(case['ok'] for case in report['cases']) else 1)
