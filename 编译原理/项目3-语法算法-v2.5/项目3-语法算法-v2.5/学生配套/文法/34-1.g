%nonterm E R T Q F
%token ( ) * + id
%start E
E -> T R
R -> + T R | ε
T -> F Q
Q -> * F Q | ε
F -> ( E ) | id
