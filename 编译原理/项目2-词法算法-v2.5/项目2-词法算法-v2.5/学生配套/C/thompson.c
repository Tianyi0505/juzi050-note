#include "lab.h"
Status thompson_build(const Regex *tree, NFA *out) {
    (void)tree; nfa_init(out);
    /* TODO: five rules; allocate child fragments before new wrapper endpoints. */
    return LAB_TODO;
}
Status nfa_closure(const NFA *nfa, const StateSet *in, StateSet *out) {
    (void)nfa; (void)in; set_clear(out);
    /* TODO: initialize from in; visit each reachable epsilon-state once. */
    return LAB_TODO;
}
Status nfa_move(const NFA *nfa, const StateSet *in, int ch, StateSet *out) {
    (void)nfa; (void)in; (void)ch; set_clear(out);
    /* TODO: only consume ch; epsilon closure is a separate operation. */
    return LAB_TODO;
}
Status nfa_match(const NFA *nfa, const char *word, bool *accepted) {
    (void)nfa; (void)word; *accepted = false;
    /* TODO: closure(start), then closure(move(...)); check the final set. */
    return LAB_TODO;
}
