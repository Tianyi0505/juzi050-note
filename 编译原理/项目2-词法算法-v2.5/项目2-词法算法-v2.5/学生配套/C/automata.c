/* Complete storage helpers and DFA simulator. No conversion algorithms here. */
#include "lab.h"
#include <string.h>
void set_clear(StateSet *s) { memset(s, 0, sizeof *s); }
bool set_empty(const StateSet *s) {
    for (int i = 0; i < MAX_NFA; ++i) if (s->has[i]) return false;
    return true;
}
bool set_equal(const StateSet *a, const StateSet *b) {
    return memcmp(a->has, b->has, sizeof a->has) == 0;
}
Status set_add(StateSet *s, int state) {
    if (!s || state < 0 || state >= MAX_NFA) return LAB_INVALID;
    s->has[state] = 1; return LAB_OK;
}
void nfa_init(NFA *nfa) {
    memset(nfa, 0, sizeof *nfa); nfa->start = nfa->accept = NO_STATE;
    for (int i = 0; i < MAX_NFA; ++i) nfa->head[i] = -1;
}
Status nfa_new_state(NFA *nfa, int *id) {
    if (nfa->count >= MAX_NFA) return LAB_LIMIT;
    *id = nfa->count++; return LAB_OK;
}
Status nfa_add_edge(NFA *nfa, int from, int to, int symbol) {
    if (from < 0 || from >= nfa->count || to < 0 || to >= nfa->count ||
        (symbol != EPSILON && (symbol < 0 || symbol > 127))) return LAB_INVALID;
    if (nfa->edge_count >= MAX_EDGES) return LAB_LIMIT;
    int id = nfa->edge_count++;
    nfa->edges[id] = (Edge){to, symbol, nfa->head[from]}; nfa->head[from] = id;
    return LAB_OK;
}
void dfa_init(DFA *dfa) {
    memset(dfa, 0, sizeof *dfa); dfa->start = NO_STATE;
    for (int q = 0; q < MAX_DFA; ++q)
        for (int a = 0; a < MAX_ALPHA; ++a) dfa->next[q][a] = NO_STATE;
}
Status dfa_new_state(DFA *dfa, int *id) {
    if (dfa->count >= MAX_DFA) return LAB_LIMIT;
    *id = dfa->count++; return LAB_OK;
}
Status dfa_validate(const DFA *dfa) {
    if (!dfa || dfa->count <= 0 || dfa->count > MAX_DFA || dfa->start < 0 ||
        dfa->start >= dfa->count || dfa->alpha_count < 0 || dfa->alpha_count > MAX_ALPHA)
        return LAB_INVALID;
    for (int a = 0; a < dfa->alpha_count; ++a) {
        if (dfa->alphabet[a] > 127) return LAB_INVALID;
        for (int b = 0; b < a; ++b)
            if (dfa->alphabet[a] == dfa->alphabet[b]) return LAB_INVALID;
    }
    for (int q = 0; q < dfa->count; ++q) {
        if (dfa->final[q] > 1) return LAB_INVALID;
        for (int a = 0; a < dfa->alpha_count; ++a)
            if (dfa->next[q][a] < -1 || dfa->next[q][a] >= dfa->count) return LAB_INVALID;
    }
    return LAB_OK;
}
Status dfa_match(const DFA *dfa, const char *word, bool *accepted) {
    if (!word || !accepted || !dfa || dfa->start < 0 || dfa->start >= dfa->count)
        return LAB_INVALID;
    /* Validate once after construction, outside timed repeated matching. */
    int q = dfa->start; *accepted = false;
    for (const unsigned char *p = (const unsigned char *)word; *p; ++p) {
        int a = 0;
        while (a < dfa->alpha_count && dfa->alphabet[a] != *p) ++a;
        if (a == dfa->alpha_count || dfa->next[q][a] == NO_STATE) return LAB_OK;
        q = dfa->next[q][a];
        if (q < 0 || q >= dfa->count) return LAB_INVALID;
    }
    *accepted = dfa->final[q] != 0; return LAB_OK;
}
const char *status_name(Status status) {
    switch (status) {
        case LAB_OK: return "OK";
        case LAB_INVALID: return "invalid input";
        case LAB_LIMIT: return "capacity exceeded";
        case LAB_TODO: return "core task not implemented";
    }
    return "unknown status";
}
