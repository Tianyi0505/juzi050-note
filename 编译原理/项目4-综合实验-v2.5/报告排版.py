"""将项目 4.1 的 Markdown 研究笔记转为 Word 段落、表格及代码块。"""
import re

from docx.shared import Pt


INLINE = re.compile(
    r'\*\*(.+?)\*\*|\[\[([^\]|]+)(?:\|([^\]]+))?\]\]|'
    r'\[([^\]]+)\]\(([^)]+)\)|`([^`]+)`'
)


def add_inline(paragraph, text, font, strong=False):
    """去掉标记并使用 Word 的加粗与等宽字体表现内联强调。"""
    pos = 0
    for match in INLINE.finditer(text):
        if match.start() > pos:
            font(paragraph.add_run(text[pos:match.start()]), bold=strong)
        bold, wiki, alias, label, url, code = match.groups()
        if bold is not None:
            add_inline(paragraph, bold, font, strong=True)
        elif wiki is not None:
            font(paragraph.add_run(alias or wiki), bold=strong)
        elif label is not None:
            font(paragraph.add_run(f'{label}（{url}）'), bold=strong)
        else:
            code = re.sub(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', lambda m: m.group(2) or m.group(1), code)
            font(paragraph.add_run(code), size=9.5, bold=strong, mono=True)
        pos = match.end()
    if pos < len(text):
        font(paragraph.add_run(text[pos:]), bold=strong)


def split_cells(line):
    """只在行内代码之外的竖线处分栏，保留 `||` 等代码内容。"""
    parts, current, in_code = [], [], False
    for char in line.strip().strip('|'):
        if char == '`':
            in_code = not in_code
        if char == '|' and not in_code:
            parts.append(''.join(current).strip())
            current = []
        else:
            current.append(char)
    parts.append(''.join(current).strip())
    return parts


def render_markdown(doc, source, font, heading):
    """本资料中的标题、段落、列表、表格和 fenced 文法块均成为原生 Word 元素。"""
    lines = source.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue
        if stripped.startswith('```'):
            index += 1
            while index < len(lines) and not lines[index].strip().startswith('```'):
                paragraph = doc.add_paragraph()
                paragraph.paragraph_format.left_indent = Pt(13)
                paragraph.paragraph_format.space_after = Pt(0)
                font(paragraph.add_run(lines[index] or ' '), size=8.6, mono=True)
                index += 1
            index += 1
            continue
        level = re.match(r'^(#{1,6})\s+(.+)$', stripped)
        if level:
            heading(doc, re.sub(r'`([^`]+)`', r'\1', level.group(2)), min(4, len(level.group(1)) + 1))
            index += 1
            continue
        if stripped.startswith('|') and stripped.endswith('|'):
            rows = []
            while index < len(lines) and lines[index].strip().startswith('|') and lines[index].strip().endswith('|'):
                cells = split_cells(lines[index])
                if not all(re.fullmatch(r':?-{3,}:?', cell) for cell in cells):
                    rows.append(cells)
                index += 1
            if not rows:
                continue
            grid = doc.add_table(rows=0, cols=len(rows[0]))
            grid.style = 'Table Grid'
            for row_index, cells in enumerate(rows):
                row = grid.add_row()
                for col, text in enumerate(cells):
                    if col < len(row.cells):
                        add_inline(row.cells[col].paragraphs[0], text, font, strong=row_index == 0)
            continue
        item = re.match(r'^\s*-\s+(.+)$', line)
        if item:
            paragraph = doc.add_paragraph(style='List Bullet')
            paragraph.paragraph_format.space_after = Pt(4)
            add_inline(paragraph, item.group(1), font)
            index += 1
            continue
        if stripped.startswith('> '):
            stripped = stripped[2:]
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(6)
        add_inline(paragraph, stripped, font)
        index += 1
