/* This checks only auxiliary code, not the three core algorithms. */
#include "lab.h"
#include <stdio.h>
#include <stdlib.h>
int main(void) {
    Regex tree; DFA *d = malloc(sizeof *d); bool yes = false; int q;
    if (!d) return 2;
    Status s = regex_parse("(a|b)*abb", &tree);
    if (s != LAB_OK || tree.alpha_count != 2) { free(d); return 1; }
    dfa_init(d); d->alpha_count = 1; d->alphabet[0] = 'a';
    s = dfa_new_state(d, &q);
    if (s == LAB_OK) s = dfa_new_state(d, &q);
    d->start = 0; d->final[1] = 1; d->next[0][0] = 1;
    if (s == LAB_OK) s = dfa_validate(d);
    if (s == LAB_OK) s = dfa_match(d, "a", &yes);
    if (s != LAB_OK || !yes) { free(d); return 1; }
    s = dfa_match(d, "aa", &yes);
    if (s != LAB_OK || yes) { free(d); return 1; }
    s = dfa_match(d, "b", &yes);
    if (s != LAB_OK || yes) { free(d); return 1; }
    free(d); puts("Auxiliary check passed; core algorithms are NOT checked."); return 0;
}
