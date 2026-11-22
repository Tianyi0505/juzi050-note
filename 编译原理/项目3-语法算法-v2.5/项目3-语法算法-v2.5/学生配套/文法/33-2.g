%nonterm S A B
%token a b
%start S
S -> A B
A -> a | ε
B -> b | ε
