%nonterm S
%token a
%start S
S -> a S | S a | ε
