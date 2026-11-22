/* Complete caller; core algorithms are student tasks. */
#include "lab.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int fail(Status s) { fprintf(stderr, "%s\n", status_name(s)); return (int)s; }
int main(int argc, char **argv) {
    int stage = 3, first = 1;
    if (argc > 1 && strcmp(argv[1], "--nfa") == 0) { stage = 1; first = 2; }
    else if (argc > 1 && strcmp(argv[1], "--dfa") == 0) { stage = 2; first = 2; }
    if (argc <= first) {
        fprintf(stderr, "usage: ./demo [--nfa|--dfa] REGEX [WORD ...]\n"); return 1;
    }
    Regex tree; NFA nfa;
    DFA *dfa = NULL, *small = NULL; Subsets *subsets = NULL; Groups groups;
    if (stage >= 2) { dfa = malloc(sizeof *dfa); subsets = malloc(sizeof *subsets); }
    if (stage == 3) small = malloc(sizeof *small);
    if ((stage >= 2 && (!dfa || !subsets)) || (stage == 3 && !small)) {
        free(dfa); free(small); free(subsets); return fail(LAB_LIMIT);
    }
    fprintf(stderr, "[parse]\n");
    Status s = regex_parse(argv[first], &tree);
    if (s == LAB_OK) { fprintf(stderr, "[thompson]\n"); s = thompson_build(&tree, &nfa); }
    if (s == LAB_OK && stage >= 2) {
        fprintf(stderr, "[determinize]\n"); s = determinize(&nfa, &tree, dfa, subsets);
        if (s == LAB_OK) s = dfa_validate(dfa);
    }
    if (s == LAB_OK && stage == 3) {
        fprintf(stderr, "[minimize]\n"); s = minimize(dfa, small, &groups);
        if (s == LAB_OK) s = dfa_validate(small);
    }
    if (s == LAB_OK) {
        printf("states: NFA=%d", nfa.count);
        if (stage >= 2) printf(" DFA=%d", dfa->count);
        if (stage == 3) printf(" MIN=%d", small->count);
        putchar('\n'); fflush(stdout);
        for (int i = first + 1; i < argc && s == LAB_OK; ++i) {
            bool a = false, b = false, c = false;
            fprintf(stderr, "[match NFA] \"%s\"\n", argv[i]);
            s = nfa_match(&nfa, argv[i], &a);
            if (s == LAB_OK && stage >= 2) {
                fprintf(stderr, "[match DFA] \"%s\"\n", argv[i]); s = dfa_match(dfa, argv[i], &b);
            }
            if (s == LAB_OK && stage == 3) {
                fprintf(stderr, "[match MIN] \"%s\"\n", argv[i]); s = dfa_match(small, argv[i], &c);
            }
            if (s == LAB_OK) {
                printf("\"%s\": %d", argv[i], a);
                if (stage >= 2) printf(" %d", b);
                if (stage == 3) printf(" %d", c);
                putchar('\n'); fflush(stdout);
            }
        }
    }
    free(dfa); free(small); free(subsets);
    return s == LAB_OK ? 0 : fail(s);
}
