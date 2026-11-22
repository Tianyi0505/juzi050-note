%nonterm S E
%token cond else if other then
%start S
S -> if E then S | if E then S else S | other
E -> cond
