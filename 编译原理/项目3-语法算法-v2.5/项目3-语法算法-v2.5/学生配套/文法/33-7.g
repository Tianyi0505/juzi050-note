%nonterm S
%token a b
%start S
S -> S a | b
