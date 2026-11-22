#include "lab.h"
Status build_table(const Grammar *g,const Select *s,Table *out,Conflicts *conflicts) {
    (void)g;(void)s;
    for(int a=0;a<MAX_SYMBOLS;a++)for(int t=0;t<=END_ID;t++)out->cell[a][t]=EMPTY_CELL;
    conflicts->count=0; /* TODO: report all competing productions; never overwrite silently. */
    return LAB_TODO;
}
Status parse_ll1(const Grammar *g,const Table *table,const Tokens *tokens,ParseResult *out,FILE *trace) {
    (void)g;(void)table;(void)tokens;(void)trace;
    out->accepted=false;out->position=0;out->errors=0;
    /* TODO: explicit stack, reverse RHS push, skip epsilon; accept only at both EOFs. */
    return LAB_TODO;
}
