/* Complete auxiliary parser: ASCII letters, UTF-8 epsilon, |, concatenation, *, (). */
#include "lab.h"
#include <stddef.h>
#include <string.h>
typedef struct { const unsigned char *p; Regex *r; Status status; int depth; } Parser;
static bool letter(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}
static int node(Parser *p, RxKind kind, int ch, int left, int right) {
    if (p->status != LAB_OK) return -1;
    if (p->r->count == MAX_AST) { p->status = LAB_LIMIT; return -1; }
    int id = p->r->count++;
    p->r->nodes[id] = (RxNode){kind, ch, left, right};
    return id;
}
static int parse_or(Parser *p);
static int atom(Parser *p) {
    if (p->status != LAB_OK) return -1;
    if (*p->p == '(') {
        if (++p->depth > MAX_AST) { p->status = LAB_LIMIT; return -1; }
        ++p->p; int id = parse_or(p);
        if (p->status == LAB_OK && *p->p != ')') p->status = LAB_INVALID;
        if (p->status == LAB_OK) ++p->p;
        --p->depth; return id;
    }
    if (p->p[0] == 0xce && p->p[1] == 0xb5) {
        p->p += 2; return node(p, RX_EPS, 0, -1, -1);
    }
    if (letter(*p->p)) {
        int c = *p->p++; return node(p, RX_CHAR, c, -1, -1);
    }
    p->status = LAB_INVALID; return -1;
}
static int repeat(Parser *p) {
    int id = atom(p);
    while (p->status == LAB_OK && *p->p == '*') {
        ++p->p; id = node(p, RX_STAR, 0, id, -1);
    }
    return id;
}
static int concat(Parser *p) {
    int id = repeat(p);
    while (p->status == LAB_OK && *p->p && *p->p != '|' && *p->p != ')') {
        int rhs = repeat(p); id = node(p, RX_CAT, 0, id, rhs);
    }
    return id;
}
static int parse_or(Parser *p) {
    int id = concat(p);
    while (p->status == LAB_OK && *p->p == '|') {
        ++p->p; int rhs = concat(p); id = node(p, RX_OR, 0, id, rhs);
    }
    return id;
}
Status regex_parse(const char *text, Regex *out) {
    if (!text || !out) return LAB_INVALID;
    memset(out, 0, sizeof *out); out->root = -1;
    Parser p = {(const unsigned char *)text, out, LAB_OK, 0};
    int root = parse_or(&p);
    if (p.status == LAB_OK && *p.p) p.status = LAB_INVALID;
    if (p.status != LAB_OK) return p.status;
    out->root = root;
    for (int c = 'A'; c <= 'z'; ++c) {
        bool used = false;
        for (int i = 0; i < out->count; ++i)
            if (out->nodes[i].kind == RX_CHAR && out->nodes[i].ch == c) used = true;
        if (used) out->alphabet[out->alpha_count++] = (unsigned char)c;
    }
    return LAB_OK;
}
