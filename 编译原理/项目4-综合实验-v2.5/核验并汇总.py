"""独立运行前端、错误用例与原创样例，形成供四份报告使用的真实记录。"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '实现'))
from cli import compile_source
from lexer import CompileError


def verify():
    public = ROOT / '学生配套/testbench/testcases/student'
    own = ROOT / '原创用例'
    counts = {}
    examples = {}
    for name, folder in [('课程公开', public), ('自撰', own)]:
        cases = sorted(folder.glob('*.sy'))
        if not cases:
            raise RuntimeError(f'找不到{name}样例')
        result = []
        for source in cases:
            text = source.read_text(encoding='utf-8')
            tokens = compile_source(text, 'tokens')
            ast = compile_source(text, 'ast')
            try:
                ir = compile_source(text, 'ir', check_ir=True)
            except Exception:
                print(f'核验失败: {source}', file=sys.stderr)
                raise
            if not tokens or ast.get('tag') != 'program' or not ir:
                raise AssertionError(f'{source.name}: 结构空缺')
            result.append(source.name)
        counts[name] = result
        examples[name] = len(result)
    negatives = {'A': 'int main(){ @ return 0; }', 'B': 'int main(){int x=;return 0;}',
                 '1': 'int main(){ return x; }', '2': 'int main(){int x;int x;return 0;}',
                 '3': 'int main(){return lost(1);}', '4': 'int f(){return 0;} int f(){return 0;}',
                 '5': 'int main(){int x=1;return x();}', '6': 'int f(){return 1;} int main(){return f;}',
                 '7': 'int main(){int x[2];return x[1.2];}',
                 '8': 'int main(){int x=1;return x[0];}',
                 '9': 'int f(int x){return x;} int main(){return f(1,2);}',
                 '10': 'void f(){return 1;} int main(){return 0;}',
                 '11': 'void f(){return;} int main(){return f()+1;}',
                 '12': 'int main(){int a[2];a=1;return 0;}',
                 '13': 'int main(){const int n=1;n=2;return 0;}'}
    errors = {}
    for expected, text in negatives.items():
        try:
            compile_source(text, check_ir=True)
        except CompileError as error:
            errors[expected] = {'actual': error.kind, 'line': error.line, 'column': error.column,
                                'message': error.message, 'pass': error.kind == expected}
        else:
            errors[expected] = {'actual': 'none', 'pass': False}
    reference_file = ROOT / '学生配套/build/reference-check.json'
    ref = json.loads(reference_file.read_text(encoding='utf-8')) if reference_file.exists() else []
    normalized = []
    for item in ref:
        expected = (public / f"{item['name']}.out").read_text(encoding='utf-8')
        # MinGW Windows 文本模式的 CRLF 与 %a 固定位宽不是 SysY 编译器错误。
        actual = item['stdout'].replace('\r\n', '\n')
        import re
        actual = re.sub(r'(?<=\.[0-9a-fA-F])0+(?=p[+-])', '', actual)
        normalized.append({'name': item['name'], 'raw_pass': item['passed'],
                           'normalized_pass': actual == expected, 'exit': item['exit']})
    lexical = ('前端独立实测：课程公开 ' + str(examples['课程公开']) + ' 个、自撰 ' + str(examples['自撰']) +
               ' 个完整程序均生成 Token；非法字符负例 ' + ('通过' if errors['A']['pass'] else '未通过') +
               '，词法边界数值/注释测试见实现目录自动测试。Token 非执行产物。')
    syntactic = ('前端独立实测：课程公开 ' + str(examples['课程公开']) + ' 个、自撰 ' + str(examples['自撰']) +
                 ' 个完整程序均形成 Program AST；缺失初始化表达式负例 ' +
                 ('通过' if errors['B']['pass'] else '未通过') + '。AST 结构检查不等于程序行为验证。')
    failed = [key for key, value in errors.items() if not value['pass']]
    semantic = ('前端独立实测：课程公开 ' + str(examples['课程公开']) + ' 个、自撰 ' + str(examples['自撰']) +
                ' 个完整程序均通过语义检查并导出通过结构核验的 IR；负例 A/B/1—13 中 ' +
                str(len(errors)-len(failed)) + '/' + str(len(errors)) + ' 与预期分类一致。' +
                (' 未通过类别：' + ', '.join(failed) + '。' if failed else '') +
                '参考 C 运行库在此 Windows 环境下原始字节对比 ' +
                str(sum(r['raw_pass'] for r in normalized)) + '/' + str(len(normalized)) +
                '；正规化 CRLF 和十六进制浮点 %a 补零后 ' +
                str(sum(r['normalized_pass'] for r in normalized)) + '/' + str(len(normalized)) +
                '，该参考执行不等同于编译器 IR 动态运行。')
    report = {'cases': counts, 'negative': errors, 'reference': normalized,
              'lexical': lexical, 'syntactic': syntactic, 'semantic': semantic}
    (ROOT / '验证记录.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(lexical, syntactic, semantic, sep='\n')
    if failed or any(not r['normalized_pass'] for r in normalized):
        raise SystemExit(1)


if __name__ == '__main__':
    verify()
