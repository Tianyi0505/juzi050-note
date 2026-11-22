/* 任务 3.2：左公共因子提取。 */
#include "lab.h"
#include <string.h>

static Status fresh_symbol(Grammar *g, int *id) {
    char name[MAX_NAME];
    for (int k = 0; k < 1000; ++k) {
        if (!k) { strcpy(name, "R"); }
        else {
            char digits[8];
            int m = 0, t = k;
            do { digits[m++] = (char)('0' + t % 10); t /= 10; } while (t && m < 7);
            if ((size_t)m + 1 >= MAX_NAME) return LAB_LIMIT;
            name[0] = 'R';
            for (int i = 0; i < m; ++i) name[1 + i] = digits[m - 1 - i];
            name[1 + m] = '\0';
        }
        if (symbol_find(g, name) < 0) return symbol_add(g, name, true, id);
    }
    return LAB_LIMIT;
}

/* 该左部的候选式下标列表。 */
static int prods_of(const Grammar *g, int a, int *list) {
    int n = 0;
    for (int p = 0; p < g->np; ++p)
        if (g->prods[p].lhs == a) list[n++] = p;
    return n;
}

/* 找同一左部中长度 ≥1 的最长公共前缀，返回长度，start/set_n 给出分组。 */
static int common_prefix(const Grammar *g, const int *list, int n,
                         int *best, int *group, int *group_n) {
    int bestlen = 0;
    for (int i = 0; i < n; ++i) {
        const Production *pi = &g->prods[list[i]];
        for (int j = i + 1; j < n; ++j) {
            const Production *pj = &g->prods[list[j]];
            int lim = pi->len < pj->len ? pi->len : pj->len;
            int k = 0;
            while (k < lim && pi->rhs[k] == pj->rhs[k]) ++k;
            if (k > bestlen) {
                bestlen = k;
                memcpy(best, pi->rhs, (size_t)k * sizeof(int));
                *group_n = 0;
                for (int q = 0; q < n; ++q) {
                    const Production *pq = &g->prods[list[q]];
                    if (pq->len < k || memcmp(pq->rhs, best, (size_t)k * sizeof(int)) != 0) continue;
                    group[(*group_n)++] = list[q];
                }
            }
        }
    }
    return bestlen;
}

Status left_factor(const Grammar *in, Grammar *out) {
    if (!in || !out) return LAB_INVALID;
    if (grammar_validate(in) != LAB_OK) return LAB_INVALID;

    grammar_init(out);
    out->ns = in->ns;
    out->start = in->start;
    memcpy(out->symbols, in->symbols, sizeof out->symbols);
    for (int p = 0; p < in->np; ++p) {
        Status st = production_add(out, in->prods[p].lhs, in->prods[p].rhs, in->prods[p].len);
        if (st != LAB_OK) return st;
    }

    /* 反复扫描所有非终结符（含新增符号），直到没有任何可提取的分组。 */
    for (bool again = true; again;) {
        again = false;
        for (int a = 0; a < out->ns; ++a) {
            if (!out->symbols[a].nonterminal) continue;
            int list[MAX_PRODS], n = prods_of(out, a, list);
            if (n < 2) continue;
            int best[MAX_RHS], group[MAX_PRODS], gn = 0;
            int len = common_prefix(out, list, n, best, group, &gn);
            if (len == 0) continue;

            int rid;
            Status st = fresh_symbol(out, &rid);
            if (st != LAB_OK) return st;

            Grammar tmp;
            grammar_init(&tmp);
            tmp.ns = out->ns;
            tmp.start = out->start;
            memcpy(tmp.symbols, out->symbols, sizeof tmp.symbols);
            bool placed = false;
            for (int p = 0; p < out->np; ++p) {
                const Production *pr = &out->prods[p];
                bool member = false;
                for (int q = 0; q < gn; ++q)
                    if (group[q] == p) { member = true; break; }
                if (pr->lhs == a && member) {
                    if (!placed) {
                        placed = true;
                        int rhs[MAX_RHS];
                        memcpy(rhs, best, (size_t)len * sizeof(int));
                        rhs[len] = rid;                        /* A -> α R */
                        st = production_add(&tmp, a, rhs, len + 1);
                        if (st != LAB_OK) return st;
                        for (int q = 0; q < gn; ++q) {
                            const Production *pq = &out->prods[group[q]];
                            st = production_add(&tmp, rid, pq->rhs + len, pq->len - len);
                            if (st != LAB_OK) return st;
                        }
                    }
                } else {
                    st = production_add(&tmp, pr->lhs, pr->rhs, pr->len);
                    if (st != LAB_OK) return st;
                }
            }
            *out = tmp;
            again = true;
            break;                     /* 结构已变，重新从第一个左部扫描 */
        }
    }
    return LAB_OK;
}
