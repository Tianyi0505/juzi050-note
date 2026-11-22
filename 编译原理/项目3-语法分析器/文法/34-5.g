%nonterm S
%token a b
%start S
S -> a S b S | ε
