%nonterm A B
%token a b
%start A
A -> B a | b
B -> A b | a
