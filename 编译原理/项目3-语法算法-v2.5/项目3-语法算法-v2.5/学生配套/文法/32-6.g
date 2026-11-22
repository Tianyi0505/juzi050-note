%nonterm S
%token a b c
%start S
S -> a a | a b | c
