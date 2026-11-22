%nonterm S
%token a b c d e
%start S
S -> a b c | a b d | a e
