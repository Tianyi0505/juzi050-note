%nonterm S
%token a b c
%start S
S -> a b c | a b | a
