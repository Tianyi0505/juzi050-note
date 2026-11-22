%nonterm S A B
%token a b
%start S
S -> A | B
A -> S a | a
B -> S b | b
