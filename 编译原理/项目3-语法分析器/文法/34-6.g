%nonterm S X E
%token cond else if other then
%start S
S -> if E then S X | other
X -> else S | ε
E -> cond
