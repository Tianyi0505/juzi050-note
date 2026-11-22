/* 子集构造：NFA 状态集合到 DFA 状态的 BFS 映射。 */
#include "lab.h"

static int set_index(const Subsets *subsets, const StateSet *s, int count) {
    for (int i = 0; i < count; ++i)
        if (set_equal(&subsets->sets[i], s)) return i;
    return -1;
}

Status determinize(const NFA *nfa, const Regex *tree, DFA *out, Subsets *subsets) {
    if (!nfa || !tree || !out || !subsets) return LAB_INVALID;
    dfa_init(out);
    out->alpha_count = tree->alpha_count;
    for (int a = 0; a < tree->alpha_count; ++a) out->alphabet[a] = tree->alphabet[a];

    StateSet start, closure;
    set_clear(&start);
    if (nfa->start < 0 || nfa->start >= nfa->count) return LAB_INVALID;
    if (set_add(&start, nfa->start) != LAB_OK) return LAB_INVALID;
    if (nfa_closure(nfa, &start, &closure) != LAB_OK) return LAB_INVALID;

    int d0;
    if (dfa_new_state(out, &d0) != LAB_OK) return LAB_LIMIT;
    subsets->sets[d0] = closure;
    out->final[d0] = closure.has[nfa->accept] ? 1 : 0;
    out->start = d0;

    /* 队列按 DFA 状态编号顺序推进，编号即发现顺序。 */
    for (int q = 0; q < out->count; ++q) {
        for (int a = 0; a < out->alpha_count; ++a) {
            StateSet moved, target;
            if (nfa_move(nfa, &subsets->sets[q], out->alphabet[a], &moved) != LAB_OK) return LAB_INVALID;
            if (set_empty(&moved)) { out->next[q][a] = NO_STATE; continue; }
            if (nfa_closure(nfa, &moved, &target) != LAB_OK) return LAB_INVALID;
            int idx = set_index(subsets, &target, out->count);
            if (idx < 0) {
                if (dfa_new_state(out, &idx) != LAB_OK) return LAB_LIMIT;
                subsets->sets[idx] = target;
                out->final[idx] = target.has[nfa->accept] ? 1 : 0;
            }
            out->next[q][a] = idx;
        }
    }
    return LAB_OK;
}
