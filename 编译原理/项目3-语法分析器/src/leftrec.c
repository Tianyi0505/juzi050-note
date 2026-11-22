/* 任务 3.1：直接/间接左递归消去。 */
#include "lab.h"
#include <string.h>

/* 计算各符号的可空性；终结符恒为 false。 */
static void compute_nullable(const Grammar *g, bool *null) {
    for (int i = 0; i < g->ns; ++i) null[i] = false;
    bool changed = true;
    while (changed) {
        changed = false;
        for (int p = 0; p < g->np; ++p) {
            const Production *pr = &g->prods[p];
            bool all = true;
            for (int j = 0; j < pr->len && all; ++j)
                if (!g->symbols[pr->rhs[j]].nonterminal || !null[pr->rhs[j]]) all = false;
            if (all && !null[pr->lhs]) { null[pr->lhs] = true; changed = true; }
        }
    }
}

static bool seq_nullable(const Grammar *g, const bool *null, const int *rhs, int len) {
    for (int i = 0; i < len; ++i)
        if (!g->symbols[rhs[i]].nonterminal || !null[rhs[i]]) return false;
    return true;
}

/* 选一个语法里未出现过的非终结符名：R、R1、R2…… */
static Status fresh_symbol(Grammar *g, const char *base, int *id) {
    char name[MAX_NAME];
    size_t n = strlen(base);
    if (n >= MAX_NAME) return LAB_LIMIT;
    memcpy(name, base, n + 1);
    for (int k = 0; k < 1000; ++k) {
        if (k) {
            char digits[8];
            int m = 0, t = k;
            do { digits[m++] = (char)('0' + t % 10); t /= 10; } while (t && m < 7);
            if (n + (size_t)m >= MAX_NAME) return LAB_LIMIT;
            for (int i = 0; i < m; ++i) name[n + (size_t)i] = digits[m - 1 - i];
            name[n + (size_t)m] = '\0';
        }
        if (symbol_find(g, name) < 0) return symbol_add(g, name, true, id);
    }
    return LAB_LIMIT;
}

/* 对指定非终结符消直接左递归，就地改写 g。 */
static Status direct_in_place(Grammar *g, int a) {
    int alpha[MAX_PRODS][MAX_RHS], alen[MAX_PRODS], na = 0;
    int beta[MAX_PRODS][MAX_RHS], blen[MAX_PRODS], nb = 0;
    for (int p = 0; p < g->np; ++p) {
        const Production *pr = &g->prods[p];
        if (pr->lhs != a) continue;
        if (pr->len >= 1 && pr->rhs[0] == a) {
            if (pr->len == 1) continue;            /* A -> A：直接删除 */
            if (na >= MAX_PRODS) return LAB_LIMIT;
            memcpy(alpha[na], pr->rhs + 1, (size_t)(pr->len - 1) * sizeof(int));
            alen[na++] = pr->len - 1;
        } else {
            if (nb >= MAX_PRODS) return LAB_LIMIT;
            memcpy(beta[nb], pr->rhs, (size_t)pr->len * sizeof(int));
            blen[nb++] = pr->len;
        }
    }

    bool null[MAX_SYMBOLS];
    compute_nullable(g, null);
    for (int i = 0; i < na; ++i)
        if (seq_nullable(g, null, alpha[i], alen[i])) return LAB_UNSUPPORTED;

    int rid = -1;
    if (na > 0 && nb > 0) {
        Status st = fresh_symbol(g, "R", &rid);
        if (st != LAB_OK) return st;
    }

    Grammar tmp;
    grammar_init(&tmp);
    tmp.ns = g->ns;
    tmp.start = g->start;
    memcpy(tmp.symbols, g->symbols, sizeof tmp.symbols);
    bool placed = false;
    for (int p = 0; p < g->np; ++p) {
        const Production *pr = &g->prods[p];
        if (pr->lhs == a) {
            if (placed) continue;
            placed = true;
            for (int i = 0; i < nb; ++i) {
                int rhs[MAX_RHS], len = blen[i];
                memcpy(rhs, beta[i], (size_t)len * sizeof(int));
                if (rid >= 0 && len < MAX_RHS) rhs[len++] = rid;   /* A -> β R */
                Status st = production_add(&tmp, a, rhs, len);
                if (st != LAB_OK) return st;
            }
            for (int i = 0; i < na && rid >= 0; ++i) {
                int rhs[MAX_RHS], len = alen[i];
                memcpy(rhs, alpha[i], (size_t)len * sizeof(int));
                if (len >= MAX_RHS) return LAB_LIMIT;
                rhs[len++] = rid;                                  /* R -> α R */
                Status st = production_add(&tmp, rid, rhs, len);
                if (st != LAB_OK) return st;
            }
            if (na > 0 && nb > 0) {
                Status st = production_add(&tmp, rid, NULL, 0);     /* R -> ε */
                if (st != LAB_OK) return st;
            }
        } else {
            Status st = production_add(&tmp, pr->lhs, pr->rhs, pr->len);
            if (st != LAB_OK) return st;
        }
    }
    *g = tmp;
    return LAB_OK;
}

Status eliminate_direct(const Grammar *in, int a, Grammar *out) {
    if (!in || !out) return LAB_INVALID;
    if (grammar_validate(in) != LAB_OK) return LAB_INVALID;
    if (a < 0 || a >= in->ns || !in->symbols[a].nonterminal) return LAB_INVALID;
    *out = *in;
    return direct_in_place(out, a);
}

/* 单位产生式 A -> B 构成的有向图中是否存在环。 */
static bool unit_cycle(const Grammar *g) {
    bool edge[MAX_SYMBOLS][MAX_SYMBOLS];
    memset(edge, 0, sizeof edge);
    for (int p = 0; p < g->np; ++p) {
        const Production *pr = &g->prods[p];
        if (pr->len == 1 && g->symbols[pr->rhs[0]].nonterminal) edge[pr->lhs][pr->rhs[0]] = true;
    }
    for (int k = 0; k < g->ns; ++k)
        for (int i = 0; i < g->ns; ++i)
            for (int j = 0; j < g->ns; ++j)
                if (edge[i][k] && edge[k][j]) edge[i][j] = true;
    for (int i = 0; i < g->ns; ++i)
        if (edge[i][i]) return true;
    return false;
}

/* 用 B 的全部候选式替换 A -> B γ 的首符号 B。 */
static Status substitute_first(Grammar *g, int a, int b) {
    Grammar tmp;
    grammar_init(&tmp);
    tmp.ns = g->ns;
    tmp.start = g->start;
    memcpy(tmp.symbols, g->symbols, sizeof tmp.symbols);
    for (int p = 0; p < g->np; ++p) {
        const Production *pr = &g->prods[p];
        if (pr->lhs == a && pr->len >= 1 && pr->rhs[0] == b) {
            for (int q = 0; q < g->np; ++q) {
                const Production *bq = &g->prods[q];
                if (bq->lhs != b) continue;
                if (bq->len + pr->len - 1 > MAX_RHS) return LAB_LIMIT;
                int rhs[MAX_RHS], len = 0;
                for (int i = 0; i < bq->len; ++i) rhs[len++] = bq->rhs[i];
                for (int i = 1; i < pr->len; ++i) rhs[len++] = pr->rhs[i];
                Status st = production_add(&tmp, a, rhs, len);
                if (st != LAB_OK) return st;
            }
        } else {
            Status st = production_add(&tmp, pr->lhs, pr->rhs, pr->len);
            if (st != LAB_OK) return st;
        }
    }
    *g = tmp;
    return LAB_OK;
}

Status eliminate_left_recursion(const Grammar *in, Grammar *out) {
    if (!in || !out) return LAB_INVALID;
    if (grammar_validate(in) != LAB_OK) return LAB_INVALID;
    for (int p = 0; p < in->np; ++p)
        if (in->prods[p].len == 0) return LAB_UNSUPPORTED;   /* 入口不支持 ε 产生式 */
    if (unit_cycle(in)) return LAB_UNSUPPORTED;              /* 存在 A ⇒+ A 单位循环 */

    int order[MAX_SYMBOLS], n = 0;
    for (int i = 0; i < in->ns; ++i)
        if (in->symbols[i].nonterminal) order[n++] = i;

    *out = *in;
    for (int i = 0; i < n; ++i) {
        int a = order[i];
        for (int j = 0; j < i; ++j) {
            Status st = substitute_first(out, a, order[j]);
            if (st != LAB_OK) return st;
        }
        Status st = direct_in_place(out, a);
        if (st != LAB_OK) return st;
    }

    for (int p = 0; p < out->np; ++p) {                      /* 残余左递归自检 */
        const Production *pr = &out->prods[p];
        if (pr->len >= 1 && pr->rhs[0] == pr->lhs) return LAB_UNSUPPORTED;
    }
    return LAB_OK;
}
