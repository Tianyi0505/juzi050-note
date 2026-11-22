from regex_parser import parse
from automata import DFA
assert parse('a|b')[0] == 'or'
d=DFA(('a','b'),{0,1},0,{1},{(0,'a'):1,(0,'b'):1})
assert d.match('a') and not d.match('ab')
print('解析器与数据结构可用；核心算法仍须完成。')
