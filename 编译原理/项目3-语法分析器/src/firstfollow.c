/* 任务 3.3：FIRST / FOLLOW / SELECT 的不动点计算。 */
#include "lab.h"
#include <string.h>

Status first_sequence(const Grammar *g, const First *f, const int *rhs,
                      int len, FirstSet *out) {
    if (!g || !f || !out || len < 0 || len > MAX_RHS) return LAB_INVALID;
    set_clear(&out->terminals);
    out->nullable = true;                       /* 空序列可推出 ε */
    for (int i = 0; i < len; ++i) {
        int x = rhs[i];
        if (x < 0 || x >= g->ns) return LAB_INVALID;
        set_union(&out->terminals, &f->symbol[x].terminals);
        if (!f->symbol[x].nullable) { out->nullable = false; break; }
    }
    return LAB_OK;
}

Status compute_first(const Grammar *g, First *out) {
    if (!g || !out || grammar_validate(g) != LAB_OK) return LAB_INVALID;
    memset(out, 0, sizeof *out);
    for (int i = 0; i < g->ns; ++i) {
        if (g->symbols[i].nonterminal) continue;
        set_insert(&out->symbol[i].terminals, i);   /* FIRST(t) = {t} */
        out->symbol[i].nullable = false;
    }
    for (bool changed = true; changed;) {
        changed = false;
        for (int p = 0; p < g->np; ++p) {
            FirstSet fs;
            Status st = first_sequence(g, out, g->prods[p].rhs, g->prods[p].len, &fs);
            if (st != LAB_OK) return st;
            FirstSet *dst = &out->symbol[g->prods[p].lhs];
            if (set_union(&dst->terminals, &fs.terminals)) changed = true;
            if (fs.nullable && !dst->nullable) { dst->nullable = true; changed = true; }
        }
    }
    return LAB_OK;
}

Status compute_follow(const Grammar *g, const First *f, Follow *out) {
    if (!g || !f || !out || grammar_validate(g) != LAB_OK) return LAB_INVALID;
    memset(out, 0, sizeof *out);
    set_insert(&out->symbol[g->start], END_ID);     /* 只有开始符号含 $ */
    for (bool changed = true; changed;) {
        changed = false;
        for (int p = 0; p < g->np; ++p) {
            const Production *pr = &g->prods[p];
            for (int i = 0; i < pr->len; ++i) {
                int b = pr->rhs[i];
                if (!g->symbols[b].nonterminal) continue;
                FirstSet fs;
                Status st = first_sequence(g, f, pr->rhs + i + 1, pr->len - i - 1, &fs);
                if (st != LAB_OK) return st;
                if (set_union(&out->symbol[b], &fs.terminals)) changed = true;
                if (fs.nullable && set_union(&out->symbol[b], &out->symbol[pr->lhs]))
                    changed = true;
            }
        }
    }
    return LAB_OK;
}

Status compute_select(const Grammar *g, const First *f, const Follow *fo, Select *out) {
    if (!g || !f || !fo || !out || grammar_validate(g) != LAB_OK) return LAB_INVALID;
    memset(out, 0, sizeof *out);
    for (int p = 0; p < g->np; ++p) {
        FirstSet fs;
        Status st = first_sequence(g, f, g->prods[p].rhs, g->prods[p].len, &fs);
        if (st != LAB_OK) return st;
        out->production[p] = fs.terminals;
        if (fs.nullable) set_union(&out->production[p], &fo->symbol[g->prods[p].lhs]);
    }
    return LAB_OK;
}
