%nonterm E T
%token + - id
%start E
E -> E + T | E - T | T
T -> id
