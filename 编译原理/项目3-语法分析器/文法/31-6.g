%nonterm E T F
%token ( ) * + - / id
%start E
E -> E + T | E - T | T
T -> T * F | T / F | F
F -> ( E ) | id
