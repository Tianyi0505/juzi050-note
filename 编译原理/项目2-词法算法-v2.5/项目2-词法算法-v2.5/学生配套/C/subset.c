#include "lab.h"
Status determinize(const NFA *nfa, const Regex *tree, DFA *out, Subsets *subsets) {
    (void)nfa; (void)tree; (void)subsets; dfa_init(out);
    /* TODO: BFS over canonical sets; skip empty successors; check capacity. */
    return LAB_TODO;
}
