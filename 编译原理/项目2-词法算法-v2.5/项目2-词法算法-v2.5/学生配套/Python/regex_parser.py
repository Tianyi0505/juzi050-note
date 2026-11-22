"""配套输入解析器；核心算法实验可直接使用本模块。
语法：R -> C ('|' C)*；C -> S+；S -> A '*'*；A -> 字母 | ε | '(' R ')'
优先级：* > 连接 > |。不支持转义、字符类、+、?、点号通配符。
"""
def parse(expression):
    index = 0
    def peek():
        return expression[index:index + 1]
    def atom():
        nonlocal index
        c = peek()
        if c == '(':
            index += 1
            node = union()
            if peek() != ')':
                raise ValueError('缺少右括号')
            index += 1
            return node
        if c == 'ε':
            index += 1
            return ('eps',)
        if c and c.isascii() and c.isalpha():
            index += 1
            return ('lit', c)
        raise ValueError(f'位置 {index} 缺少合法原子')
    def repeat():
        nonlocal index
        node = atom()
        while peek() == '*':
            index += 1
            node = ('star', node)
        return node
    def concat():
        node = repeat()
        while peek() and peek() not in '|)':
            node = ('cat', node, repeat())
        return node
    def union():
        nonlocal index
        node = concat()
        while peek() == '|':
            index += 1
            node = ('or', node, concat())
        return node
    tree = union()
    if index != len(expression):
        raise ValueError(f'位置 {index} 存在多余字符')
    return tree

def alphabet(tree):
    if tree[0] == 'lit':
        return {tree[1]}
    if tree[0] == 'eps':
        return set()
    if tree[0] == 'star':
        return alphabet(tree[1])
    return alphabet(tree[1]) | alphabet(tree[2])
