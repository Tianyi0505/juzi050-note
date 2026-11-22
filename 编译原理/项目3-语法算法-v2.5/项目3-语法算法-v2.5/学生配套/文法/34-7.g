%nonterm E R T
%token ( ) + - id
%start E
E -> T R
R -> + T R | - T R | ε
T -> ( E ) | id
