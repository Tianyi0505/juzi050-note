/* 任务 3.4：LL(1) 预测分析表构造与表驱动分析。 */
#include "lab.h"
#include <string.h>

Status build_table(const Grammar *g, const Select *s, Table *out, Conflicts *conflicts) {
    if (!g || !s || !out || !conflicts) return LAB_INVALID;
    if (grammar_validate(g) != LAB_OK) return LAB_INVALID;
    for (int a = 0; a < MAX_SYMBOLS; ++a)
        for (int t = 0; t <= END_ID; ++t) out->cell[a][t] = EMPTY_CELL;
    conflicts->count = 0;

    for (int p = 0; p < g->np; ++p) {
        const TokenSet *sel = &s->production[p];
        for (int t = 0; t <= END_ID; ++t) {
            if (!sel->has[t]) continue;
            if (t != END_ID && g->symbols[t].nonterminal) continue;   /* 列只含终结符与 $ */
            int a = g->prods[p].lhs;
            int old = out->cell[a][t];
            if (old == EMPTY_CELL) { out->cell[a][t] = p; continue; }
            if (old == p) continue;                                   /* 同一产生式重复占格 */
            if (conflicts->count >= MAX_PRODS) return LAB_LIMIT;
            Conflict *c = &conflicts->items[conflicts->count++];
            c->nonterminal = a;
            c->lookahead = t;
            c->old_production = old;
            c->new_production = p;
        }
    }
    return conflicts->count ? LAB_CONFLICT : LAB_OK;
}

static void print_stack(FILE *file, const Grammar *g, const int *stack, int top) {
    for (int i = 0; i <= top; ++i)
        fputs(stack[i] == END_ID ? "$" : g->symbols[stack[i]].name, file);
}

Status parse_ll1(const Grammar *g, const Table *table, const Tokens *tokens,
                 ParseResult *out, FILE *trace) {
    if (!g || !table || !tokens || !out) return LAB_INVALID;
    if (grammar_validate(g) != LAB_OK) return LAB_INVALID;
    if (tokens->count < 0 || tokens->count > MAX_TOKENS) return LAB_INVALID;
    out->accepted = false;
    out->position = 0;
    out->errors = 0;

    int stack[8192];
    int top = 0;
    stack[top++] = END_ID;
    stack[top++] = g->start;                       /* 栈底 → 栈顶：$, S */

    int pos = 0;
    for (;;) {
        int x = stack[top - 1];
        int a = pos < tokens->count ? tokens->ids[pos] : END_ID;   /* 尾部附逻辑 $ */
        if (trace) {
            fputs("stack ", trace);
            print_stack(trace, g, stack, top - 1);
            fputs("  input ", trace);
            for (int i = pos; i < tokens->count; ++i)
                fprintf(trace, "%s ", g->symbols[tokens->ids[i]].name);
            fputs("$", trace);
        }
        if (x == END_ID && a == END_ID) {          /* 双 $ 且无错才接受 */
            if (trace) fputs("  accept", trace);
            if (trace) fputc('\n', trace);
            out->accepted = out->errors == 0;
            out->position = pos;
            return LAB_OK;
        }
        if (top <= 0) {                            /* 栈底 $ 已被弹出，未到输入末尾 */
            if (trace) fputs("  stack exhausted", trace);
            out->errors++;
            out->position = pos;
            if (trace) fputc('\n', trace);
            return LAB_OK;
        }
        if (x != END_ID && !g->symbols[x].nonterminal) {   /* 栈顶是终结符 */
            if (x == a) {
                if (trace) fputs("  match", trace);
                top--;
                pos++;
            } else {
                if (trace) fputs("  mismatch", trace);
                out->errors++;
                out->position = pos;
                if (trace) fputc('\n', trace);
                return LAB_OK;
            }
        } else if (x == END_ID) {                  /* 栈顶为 $，输入仍未耗尽 */
            if (trace) fputs("  early end", trace);
            out->errors++;
            out->position = pos;
            if (trace) fputc('\n', trace);
            return LAB_OK;
        } else {                                   /* 栈顶是非终结符 */
            int p = table->cell[x][a];
            if (p == EMPTY_CELL) {
                if (trace) fputs("  no production", trace);
                out->errors++;
                out->position = pos;
                if (trace) fputc('\n', trace);
                return LAB_OK;
            }
            if (trace) {
                fputs("  use ", trace);
                print_production(trace, g, p);
            }
            top--;
            const Production *pr = &g->prods[p];
            for (int i = pr->len - 1; i >= 0; --i) stack[top++] = pr->rhs[i];  /* 逆序压栈，ε 不压 */
        }
        if (trace) fputc('\n', trace);
    }
}
