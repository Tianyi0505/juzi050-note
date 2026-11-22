%nonterm S A B C
%token a b c
%start S
S -> A | B
A -> C a
B -> C b
C -> c | ε
