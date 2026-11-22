import sys
from regex_parser import parse, alphabet
from thompson import NFA
from subset import determinize
from minimize import minimize

expression = sys.argv[1] if len(sys.argv) > 1 else '(a|b)*abb'
words = sys.argv[2:] if len(sys.argv) > 1 else ['abb', 'aabb', 'ab', 'abba', '']
tree = parse(expression)
nfa = NFA().build(tree)
dfa, subsets = determinize(nfa, alphabet(tree))
small, groups = minimize(dfa)
print(f'states: NFA={len(nfa.edges)} DFA={len(dfa.states)} MIN={len(small.states)}')
for word in words:
    print(repr(word), int(nfa.match(word)), int(dfa.match(word)), int(small.match(word)))
