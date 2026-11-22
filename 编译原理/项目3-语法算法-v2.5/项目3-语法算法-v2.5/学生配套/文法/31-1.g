%nonterm E T
%token + id
%start E
E -> E + T | T
T -> id
