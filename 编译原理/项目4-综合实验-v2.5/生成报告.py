"""据课程任务与仓颉前端的真实验证记录生成四份独立 DOCX。

运行：python 生成报告.py。先由仓颉实现生成 仓颉实现/验证记录.json；
此脚本不运行编译器、不统计旧 Python 实现，也不生成 PDF。
"""
from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parent
VAULT = ROOT.parents[1]
PUBLIC = ROOT / '报告'
PRIVATE = VAULT / '个人任务' / '编译原理-项目4-综合实验'
IMPLEMENTATION = ROOT / '仓颉实现'
RECORD = IMPLEMENTATION / '验证记录.json'
TITLES = {
    '4.1': 'SysY2022 语言规范理解',
    '4.2': '词法分析器设计与实现',
    '4.3': '语法分析器设计与实现',
    '4.4': '语义分析与中间代码生成',
}
SAMPLE_THEMES = {
    'arith_bases': '整数进制、常量、运算优先级',
    'branch_loop': '条件、循环、break 与 continue',
    'recursion_io': '输入、递归函数与输出',
    'matrix_scope': '多维数组、初始化与嵌套作用域',
    'float_mix': 'int/float 混合运算和转换',
    'short_circuit': '条件短路与副作用',
}
STAGES = {'4.2': 'lex', '4.3': 'syntax', '4.4': 'semantic'}
STATUS = {'pass': '通过', 'fail': '失败', 'not_run': '未运行'}
# 六组原创用例的设计退出码；不依赖旧 Python 验证器。
EXPECTED_EXITS = {'arith_bases': 5, 'branch_loop': 0, 'recursion_io': 0,
                  'matrix_scope': 0, 'float_mix': 0, 'short_circuit': 0}


def identity() -> dict[str, str]:
    """身份只供个人版文件名，报告正文不设任务书未要求的身份栏。"""
    values = {}
    env = VAULT / '个人任务' / '.env'
    for line in env.read_text(encoding='utf-8-sig').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            key, value = line.split('=', 1)
            values[key.strip()] = value.strip().strip('"\'')
    return values


def font(run, size=10, bold=False, mono=False):
    name = 'Consolas' if mono else 'Microsoft YaHei'
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), name)


def paragraph(doc, text, size=10):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    font(p.add_run(str(text)), size)
    return p


def heading(doc, title, level=1):
    p = doc.add_heading(title, level)
    for run in p.runs:
        font(run, 13 if level == 1 else 10.5, True)
    return p


def table(doc, headers, rows):
    grid = doc.add_table(rows=1, cols=len(headers))
    grid.style = 'Table Grid'
    grid.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, title in enumerate(headers):
        font(grid.rows[0].cells[i].paragraphs[0].add_run(title), 8.5, True)
    for row in rows:
        cells = grid.add_row().cells
        for i, value in enumerate(row):
            font(cells[i].paragraphs[0].add_run(str(value)), 8)
    return grid


def source(doc, title, text):
    """以原生 Word 段落逐行收录，不截断、不转 Markdown，不遗漏空行。"""
    heading(doc, title, 2)
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1
        font(p.add_run(f'{number:04d}  '), 7, mono=True)
        font(p.add_run(line or ' '), 7, mono=True)


def load_record():
    if not RECORD.is_file():
        raise FileNotFoundError(f'必须先由仓颉实现生成最终验证记录：{RECORD}')
    record = json.loads(RECORD.read_text(encoding='utf-8'))
    # 测试状态只允许来自本实现的记录；绝不读取旧 Python 验证记录.json。
    for key in ('build', 'tests', 'limitations'):
        if key not in record:
            raise ValueError(f'仓颉验证记录缺少字段 {key}')
    for test in record['tests']:
        for stage in ('lex', 'syntax', 'semantic'):
            if test.get(stage) not in STATUS:
                raise ValueError(f'测试 {test.get("name", "? ")} 的 {stage} 状态无效')
    return record


def source_files():
    files = sorted(IMPLEMENTATION.rglob('*.cj'))
    if not files:
        raise FileNotFoundError(f'缺少完整仓颉源码：{IMPLEMENTATION} 下没有 .cj 文件')
    return files


def new_document(task):
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(1.9)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2)
    normal = doc.styles['Normal']
    normal.font.name = 'Microsoft YaHei'
    normal.font.size = Pt(10)
    normal.paragraph_format.line_spacing = 1.25
    doc.core_properties.author = ''
    doc.core_properties.last_modified_by = ''
    doc.core_properties.title = f'编译原理项目4 任务{task}实验报告'
    top = doc.add_paragraph()
    top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    font(top.add_run('编译原理 · 项目4 综合实验'), 17, True)
    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    font(sub.add_run(f'任务 {task}  {TITLES[task]}'), 13, True)
    paragraph(doc, '参考资料：课程项目4任务书与实验指南（v2.5）。AI 辅助用于方案设计、仓颉代码编写、用例整理及排版；结果取自实际构建与测试。', 8)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    font(footer.add_run(f'项目4 · 任务{task}'), 8)
    return doc


def evidence(doc, record, task):
    """测试行和通过数只从仓颉最终 JSON 计算，不把原样例的 C 参考测试挪用。"""
    heading(doc, '实际构建与测试记录')
    build = record['build']
    build_status = '通过' if build.get('status') == 'passed' else '失败'
    paragraph(doc, f'实现采用仓颉语言，联合编译 main.cj 和 semantic.cj。编译结果：{build_status}；编译器版本：{build.get("version", "未记录")}。')
    stage = STAGES[task]
    tests = record['tests']
    passed = sum(item[stage] == 'pass' for item in tests)
    failed = sum(item[stage] == 'fail' for item in tests)
    paragraph(doc, f'共测试 {len(tests)} 项。{stage} 阶段符合预期 {passed} 项，不符合预期 {failed} 项；其余 {len(tests)-passed-failed} 项在前置阶段诊断后停止。负例的“符合预期”指准确检出错误。')
    # 正文选列具有代表性的正反例；完整结果另附验证记录。
    important = [item for item in tests if item[stage] != 'pass'][:8]
    samples = important + [item for item in tests if item[stage] == 'pass'][:8 - len(important)]
    if len(samples) < len(tests):
        paragraph(doc, f'代表性用例见下表（{len(samples)} 项）；全部 {len(tests)} 项测试见验证记录。')
    rows = []
    for item in samples:
        label = item.get('name', '')
        file_name = Path(str(item.get('source', ''))).name
        expected = str(item.get('expected', ''))
        checked_here = ((stage == 'lex' and expected == 'A') or
                        (stage == 'syntax' and expected == 'B') or
                        (stage == 'semantic' and expected not in ('ok', 'A', 'B')))
        if item[stage] == 'not_run':
            observation = '前置阶段已诊断'
        elif checked_here:
            observation = f'诊断类别 {expected}'
        elif stage == 'semantic' and expected == 'ok':
            observation = '前端接受，生成 IR'
        else:
            observation = '本阶段接受'
        rows.append((label, file_name, STATUS[item[stage]], observation))
    if rows:
        table(doc, ['测试', '源文件', '该阶段', '结果'], rows)
    limitations = {
        '4.2': '标识符按 ASCII 处理；非 ASCII 非法字符的位置可能以 UTF-8 字节计算。字符串字面量及 printf 未实现。',
        '4.3': '字符串字面量及 printf 未实现；语法测试不涉及这些扩展。',
        '4.4': 'IR 仅生成而不执行，尚未进行定义先于使用、控制流图、类型和标签的完整性核验；全局初始化及 const 数组的编译期常量约束未全面检查。',
    }
    paragraph(doc, '实现局限：' + limitations[task])
    paragraph(doc, '被分析的源程序为 SysY（.sy），前端实现语言为仓颉。正例结果表示源码通过前端分析，不表示 SysY 程序已运行。')


def task_41(doc, record):
    heading(doc, '一、规范覆盖与模块约定')
    paragraph(doc, '依据课程项目4任务书与实验指南（v2.5）归纳 SysY2022 的词法、语法和静态语义要求，重点覆盖词法单元、表达式、数组、函数、作用域及静态错误诊断。')
    table(doc, ['规范主题', '规则与反例边界', '负责模块／样例'], [
        ('Token 与位置', '关键字、标识符、整数/浮点字面量、最长匹配、注释；非法字符和未闭合注释须诊断', '词法／arith_bases'),
        ('表达式与控制流', 'Exp 为 AddExp，Cond 为 LOrExp；if-else、while、短路，逻辑运算不任意进入赋值表达式', '语法、IR／branch_loop、short_circuit'),
        ('类型与初始化', 'int32、float32、const；全局默认零和数组部分初始化补零不等于局部标量自动零', '语义／float_mix、matrix_scope'),
        ('数组和作用域', '多维数组行主序；嵌套作用域允许遮蔽，同层重复定义非法', '语法、语义、IR／matrix_scope'),
        ('函数与静态约束', '支持递归、参数和返回类型校验；函数不嵌套；课程附录有 13 类静态错误', '语义／recursion_io'),
    ])
    paragraph(doc, '接口：UTF-8 源码 → Token（类别、原文、行列）→ 带位置 AST → 作用域和类型检查 → 自定义带类型 IR。IR 须表示转换、数组地址、函数调用、短路控制流。')
    build = record['build']
    paragraph(doc, f'前端实现语言为仓颉，输入语言为 SysY。开发工具：{build.get("version", "未记录")}。构建命令：cjc main.cj semantic.cj -o build/frontend.exe。')
    paragraph(doc, '模块与实验步骤：词法模块记录位置并输出 Token，语法模块生成 AST，语义模块检查类型与作用域并生成 IR，测试模块执行正反例回归。实验按规范对照、接口联调、回归测试和结果分析依次开展。')
    heading(doc, '二、六组原创程序与输入／预期')
    examples = ROOT / '原创用例'
    exits = EXPECTED_EXITS
    rows = []
    for stem, topic in SAMPLE_THEMES.items():
        sy = examples / f'{stem}.sy'
        inp = examples / f'{stem}.in'
        out = examples / f'{stem}.out'
        # 三种文件均须存在，不能用旧验证 JSON 的实测数字替代预期。
        sy.read_text(encoding='utf-8')
        rows.append((sy.name, topic, repr(inp.read_text(encoding='utf-8')),
                     repr(out.read_text(encoding='utf-8')), exits[stem]))
    table(doc, ['原创源文件', '覆盖重点', '输入', '预期标准输出', '预期退出码'], rows)
    paragraph(doc, '标准输出和退出码为用例的预期值；仓颉前端仅完成分析与 IR 生成，不执行 SysY 程序。')
    heading(doc, '附录：六组原创 SysY 完整源代码')
    for stem in SAMPLE_THEMES:
        sy = examples / f'{stem}.sy'
        source(doc, sy.name, sy.read_text(encoding='utf-8'))


def task_42(doc, record):
    heading(doc, '一、词法规则与设计')
    paragraph(doc, '词法接口接收 UTF-8 SysY 文本，产生带类别、原文及行列的 Token。按最长匹配处理双字符运算符、进制与指数形式；负号单独成 Token。忽略空白、行注释和块注释，非法字符及未闭合块注释应定位并使编译失败。')
    paragraph(doc, '测试覆盖关键字和标识符、十/八/十六进制整数、十进制/十六进制浮点、注释、运算符以及词法错误定位。')
    evidence(doc, record, '4.2')


def task_43(doc, record):
    heading(doc, '一、语法规则与树结构')
    paragraph(doc, '采用递归下降和按优先级分层的分析方法；Exp 到 AddExp，Cond 到 LOrExp；赋值为语句，else 对应最近的未匹配 if。顶层为声明或函数定义，块中允许局部声明和语句。')
    paragraph(doc, '分析流程为词法 Token → 带源位置的 AST → 语义遍历。测试涉及数组声明与索引、函数形参与调用、嵌套块、循环及语法错误定位。')
    evidence(doc, record, '4.3')


def task_44(doc, record):
    heading(doc, '一、语义检查与中间表示')
    paragraph(doc, '符号表按全局、函数参数和块作用域分层，由内向外查找，记录类型、数组维度、常量属性及函数签名。检查同域重名、未声明引用、实参与返回类型、数组下标、常量写入和循环外跳转；课程规定的 1—13 类静态错误均配有诊断负例。')
    paragraph(doc, '自定义带类型 IR 表示数值转换、数组地址、函数调用与返回、条件分支及短路。下面的片段来自 short_circuit.sy 的实际生成结果；该 IR 尚未进行结构完整性验证或动态执行。')
    sample = next((item for item in record['tests'] if item['name'] == '原创/short_circuit.sy'), None)
    if sample and sample['ir'] == 'pass':
        fragment = [line for line in sample.get('observed', '').splitlines()
                    if 'branch ' in line or 'label ' in line or 'call mark ' in line][:16]
        if fragment:
            heading(doc, '短路分支 IR 实测片段', 2)
            for line in fragment:
                paragraph(doc, line, 8)
    evidence(doc, record, '4.4')


def create(task, record, cj_files):
    doc = new_document(task)
    if task == '4.1':
        task_41(doc, record)
    else:
        {'4.2': task_42, '4.3': task_43, '4.4': task_44}[task](doc, record)
        heading(doc, '附录：完整仓颉实现源码')
        paragraph(doc, 'main.cj 实现词法、递归下降语法分析与命令行接口；semantic.cj 实现语义检查与非执行 IR 生成。')
        for file in cj_files:
            source(doc, file.name, file.read_text(encoding='utf-8-sig'))
    return doc


def main():
    record = load_record()  # 在创建目标目录和覆盖任何 DOCX 前检查仓颉证据。
    cj_files = source_files()
    values = identity()
    student_id, student_name = values.get('STUDENT_ID', ''), values.get('STUDENT_NAME', '')
    if not student_id or not student_name:
        raise ValueError('个人任务/.env 缺少 STUDENT_ID 或 STUDENT_NAME，无法命名个人版')
    PUBLIC.mkdir(exist_ok=True)
    PRIVATE.mkdir(parents=True, exist_ok=True)
    for task in TITLES:
        for personal, folder in ((False, PUBLIC), (True, PRIVATE)):
            doc = create(task, record, cj_files)
            stem = f'{student_id}{student_name}-项目4-{task}' if personal else f'任务{task}-实验报告'
            target = folder / f'{stem}.docx'
            doc.save(target)
            check = Document(target)
            assert check.core_properties.author == '' and bool(check.tables)
            print(f'{task} {"个人" if personal else "通用"} DOCX 已生成')


if __name__ == '__main__':
    main()
