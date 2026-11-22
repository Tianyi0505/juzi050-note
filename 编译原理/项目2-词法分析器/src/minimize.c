/* DFA 最小化：可达性裁剪 + 补全陷阱 + Moore 划分细化 + 剔除死状态。 */
#include "lab.h"
#include <stdlib.h>
#include <string.h>

Status minimize(const DFA *in, DFA *out, Groups *groups) {
    if (!in || !out || !groups) return LAB_INVALID;
    if (dfa_validate(in) != LAB_OK) return LAB_INVALID;
    dfa_init(out);
    out->alpha_count = in->alpha_count;
    for (int a = 0; a < in->alpha_count; ++a) out->alphabet[a] = in->alphabet[a];
    for (int q = 0; q < MAX_DFA; ++q) groups->old_to_new[q] = -1;

    int order[MAX_DFA], ridx[MAX_DFA];
    int rcount = 0;
    for (int q = 0; q < MAX_DFA; ++q) ridx[q] = -1;
    order[rcount] = in->start;
    ridx[in->start] = rcount++;
    for (int head = 0; head < rcount; ++head) {
        int q = order[head];
        for (int a = 0; a < in->alpha_count; ++a) {
            int t = in->next[q][a];
            if (t == NO_STATE || ridx[t] >= 0) continue;
            ridx[t] = rcount; order[rcount++] = t;
        }
    }

    /* 空语言：只保留一个非接受初态，全部可达原状态映射到它。 */
    bool has_final = false;
    for (int i = 0; i < rcount; ++i)
        if (in->final[order[i]]) has_final = true;
    if (!has_final) {
        for (int i = 0; i < rcount; ++i) groups->old_to_new[order[i]] = 0;
        out->start = 0;
        out->final[0] = 0;
        out->count = 1;
        return LAB_OK;
    }

    /* 补一个陷阱状态，使自动机完全化。 */
    int total = rcount + 1, trap = rcount;
    int cells = total * (in->alpha_count ? in->alpha_count : 1);
    int *tr = malloc((size_t)cells * sizeof *tr);
    int *part = malloc((size_t)total * sizeof *part);
    int *next = malloc((size_t)total * sizeof *next);
    int *sig = malloc((size_t)cells * sizeof *sig);
    int *gid = malloc((size_t)total * sizeof *gid);
    if (!tr || !part || !next || !sig || !gid) {
        free(tr); free(part); free(next); free(sig); free(gid);
        return LAB_LIMIT;
    }
    for (int i = 0; i < rcount; ++i) {
        int q = order[i];
        for (int a = 0; a < in->alpha_count; ++a) {
            int t = in->next[q][a];
            tr[i * in->alpha_count + a] = (t == NO_STATE) ? trap : ridx[t];
        }
    }
    for (int a = 0; a < in->alpha_count; ++a) tr[trap * in->alpha_count + a] = trap;

    /* 可接受态与能到达接受态的状态（live）；其余为死状态，最终整组删除。 */
    bool live[MAX_DFA];
    for (int i = 0; i < total; ++i) live[i] = false;
    for (int i = 0; i < total; ++i)
        if (i < rcount && in->final[order[i]]) live[i] = true;
    for (bool again = true; again;) {
        again = false;
        for (int i = 0; i < total; ++i) {
            if (live[i]) continue;
            for (int a = 0; a < in->alpha_count; ++a)
                if (live[tr[i * in->alpha_count + a]]) { live[i] = true; again = true; break; }
        }
    }
    for (int i = 0; i < total; ++i) live[i] = live[i] || (i < rcount && in->final[order[i]]);

    /* 初始划分：0 = 死状态，1 = 活且非接受，2 = 接受。 */
    int final_flag[MAX_DFA], gcount = 3;
    for (int i = 0; i < total; ++i) final_flag[i] = (i < rcount && in->final[order[i]]) ? 1 : 0;
    for (int i = 0; i < total; ++i)
        part[i] = !live[i] ? 0 : (final_flag[i] ? 2 : 1);

    bool changed = true;
    while (changed) {
        changed = false;
        for (int i = 0; i < total; ++i)
            for (int a = 0; a < in->alpha_count; ++a)
                sig[i * in->alpha_count + a] = part[tr[i * in->alpha_count + a]];
        int ng = 0;
        for (int g = 0; g < gcount; ++g) {
            int *reps = malloc((size_t)total * sizeof *reps);
            if (!reps) { free(tr); free(part); free(next); free(sig); free(gid); return LAB_LIMIT; }
            int nrep = 0;
            for (int i = 0; i < total; ++i) {
                if (part[i] != g) continue;
                int hit = -1;
                for (int r = 0; r < nrep; ++r)
                    if (memcmp(&sig[i * in->alpha_count], &sig[reps[r] * in->alpha_count],
                               (size_t)in->alpha_count * sizeof(int)) == 0) { hit = r; break; }
                if (hit < 0) { reps[nrep] = i; hit = nrep++; }
                next[i] = ng + hit;
            }
            free(reps);
            if (nrep > 1) changed = true;
            ng += nrep;
        }
        memcpy(part, next, (size_t)total * sizeof *part);
        gcount = ng;
    }

    /* 死状态组（组号 0 必为死状态）整体删除，其余组按组内最小下标重新编号。 */
    for (int i = 0; i < gcount; ++i) gid[i] = -1;
    int gorder[MAX_DFA], gn = 0;
    for (int i = 0; i < total; ++i) {
        int g = part[i];
        if (g == 0) continue;
        if (gid[g] < 0) gorder[gn++] = g;
        gid[g] = 0; /* 标记已入列 */
    }
    for (int k = 0; k < gn; ++k) gid[gorder[k]] = k;
    out->count = gn;
    for (int i = 0; i < total; ++i) {
        int g = part[i];
        if (g == 0) continue;
        out->final[gid[g]] = (unsigned char)final_flag[i];
        for (int a = 0; a < in->alpha_count; ++a) {
            int tg = part[tr[i * in->alpha_count + a]];
            out->next[gid[g]][a] = (tg == 0) ? NO_STATE : gid[tg];
        }
    }
    out->start = gid[part[0]];
    for (int q = 0; q < MAX_DFA; ++q)
        if (ridx[q] >= 0) groups->old_to_new[q] = (part[ridx[q]] == 0) ? -1 : gid[part[ridx[q]]];

    free(tr); free(part); free(next); free(sig); free(gid);
    return LAB_OK;
}
