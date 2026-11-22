/* Thompson 构造、epsilon 闭包、move 与 NFA 模拟。 */
#include "lab.h"

typedef struct { int start, accept; } Fragment;

static Status build(const Regex *tree, NFA *out, int node, Fragment *frag) {
    if (node < 0 || node >= tree->count) return LAB_INVALID;
    const RxNode *n = &tree->nodes[node];
    Fragment l, r;
    int s0, f0;
    Status s;

    switch (n->kind) {
    case RX_EPS:
        if ((s = nfa_new_state(out, &s0)) != LAB_OK) return s;
        if ((s = nfa_new_state(out, &f0)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, s0, f0, EPSILON)) != LAB_OK) return s;
        frag->start = s0; frag->accept = f0;
        return LAB_OK;
    case RX_CHAR:
        if ((s = nfa_new_state(out, &s0)) != LAB_OK) return s;
        if ((s = nfa_new_state(out, &f0)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, s0, f0, n->ch)) != LAB_OK) return s;
        frag->start = s0; frag->accept = f0;
        return LAB_OK;
    case RX_CAT:
        if ((s = build(tree, out, n->left, &l)) != LAB_OK) return s;
        if ((s = build(tree, out, n->right, &r)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, l.accept, r.start, EPSILON)) != LAB_OK) return s;
        frag->start = l.start; frag->accept = r.accept;
        return LAB_OK;
    case RX_OR:
        if ((s = build(tree, out, n->left, &l)) != LAB_OK) return s;
        if ((s = build(tree, out, n->right, &r)) != LAB_OK) return s;
        if ((s = nfa_new_state(out, &s0)) != LAB_OK) return s;
        if ((s = nfa_new_state(out, &f0)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, s0, l.start, EPSILON)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, s0, r.start, EPSILON)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, l.accept, f0, EPSILON)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, r.accept, f0, EPSILON)) != LAB_OK) return s;
        frag->start = s0; frag->accept = f0;
        return LAB_OK;
    case RX_STAR:
        if ((s = build(tree, out, n->left, &l)) != LAB_OK) return s;
        if ((s = nfa_new_state(out, &s0)) != LAB_OK) return s;
        if ((s = nfa_new_state(out, &f0)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, s0, l.start, EPSILON)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, s0, f0, EPSILON)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, l.accept, l.start, EPSILON)) != LAB_OK) return s;
        if ((s = nfa_add_edge(out, l.accept, f0, EPSILON)) != LAB_OK) return s;
        frag->start = s0; frag->accept = f0;
        return LAB_OK;
    }
    return LAB_INVALID;
}

Status thompson_build(const Regex *tree, NFA *out) {
    if (!tree || !out) return LAB_INVALID;
    nfa_init(out);
    Fragment whole;
    Status s = build(tree, out, tree->root, &whole);
    if (s != LAB_OK) return s;
    out->start = whole.start;
    out->accept = whole.accept;
    return LAB_OK;
}

Status nfa_closure(const NFA *nfa, const StateSet *in, StateSet *out) {
    if (!nfa || !in || !out) return LAB_INVALID;
    int stack[MAX_NFA];
    int top = 0;
    set_clear(out);
    for (int q = 0; q < nfa->count; ++q)
        if (in->has[q]) {
            if (set_add(out, q) != LAB_OK) return LAB_INVALID;
            stack[top++] = q;
        }
    while (top > 0) {
        int q = stack[--top];
        for (int e = nfa->head[q]; e != -1; e = nfa->edges[e].next) {
            if (nfa->edges[e].symbol != EPSILON) continue;
            int t = nfa->edges[e].to;
            if (out->has[t]) continue;
            if (set_add(out, t) != LAB_OK) return LAB_INVALID;
            stack[top++] = t;
        }
    }
    return LAB_OK;
}

Status nfa_move(const NFA *nfa, const StateSet *in, int ch, StateSet *out) {
    if (!nfa || !in || !out || ch == EPSILON) return LAB_INVALID;
    set_clear(out);
    for (int q = 0; q < nfa->count; ++q) {
        if (!in->has[q]) continue;
        for (int e = nfa->head[q]; e != -1; e = nfa->edges[e].next) {
            if (nfa->edges[e].symbol != ch) continue;
            if (set_add(out, nfa->edges[e].to) != LAB_OK) return LAB_INVALID;
        }
    }
    return LAB_OK;
}

Status nfa_match(const NFA *nfa, const char *word, bool *accepted) {
    if (!nfa || !word || !accepted) return LAB_INVALID;
    if (nfa->start < 0 || nfa->accept < 0 || nfa->count <= 0) return LAB_INVALID;
    StateSet cur, closure, moved, next;
    set_clear(&cur);
    if (set_add(&cur, nfa->start) != LAB_OK) return LAB_INVALID;
    if (nfa_closure(nfa, &cur, &closure) != LAB_OK) return LAB_INVALID;
    for (const unsigned char *p = (const unsigned char *)word; *p; ++p) {
        if (nfa_move(nfa, &closure, (int)*p, &moved) != LAB_OK) return LAB_INVALID;
        if (set_empty(&moved)) { *accepted = false; return LAB_OK; }
        if (nfa_closure(nfa, &moved, &next) != LAB_OK) return LAB_INVALID;
        closure = next;
    }
    *accepted = closure.has[nfa->accept] != 0;
    return LAB_OK;
}
