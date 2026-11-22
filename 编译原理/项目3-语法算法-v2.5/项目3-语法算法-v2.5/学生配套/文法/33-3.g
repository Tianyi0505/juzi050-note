%nonterm S A
%token a b
%start S
S -> A S | b
A -> a | ε
