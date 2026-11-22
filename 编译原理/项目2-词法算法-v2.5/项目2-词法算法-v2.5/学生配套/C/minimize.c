#include "lab.h"
Status minimize(const DFA *in, DFA *out, Groups *groups) {
    (void)in; (void)groups; dfa_init(out);
    /* TODO: choose one algorithm; allow missing transitions and unreachable states. */
    /* Remove the rejecting class in final output; keep one start for empty language. */
    return LAB_TODO;
}
