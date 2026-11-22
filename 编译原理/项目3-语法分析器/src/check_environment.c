#include "lab.h"
#include <string.h>
int main(void) {
    Grammar g;grammar_init(&g);int a,t;
    if(symbol_add(&g,"S",true,&a)!=LAB_OK||symbol_add(&g,"id",false,&t)!=LAB_OK)return 1;
    g.start=a;
    if(production_add(&g,a,&t,1)!=LAB_OK||production_add(&g,a,NULL,0)!=LAB_OK||grammar_validate(&g)!=LAB_OK)return 2;
    if(g.np!=2||g.prods[1].len!=0)return 3;
    if(production_add(&g,a,&t,1)!=LAB_OK||g.np!=2)return 4;
    TokenSet x,y;set_clear(&x);set_clear(&y);if(!set_insert(&x,t)||set_insert(&x,t)||!set_union(&y,&x))return 5;
    char *words[]={"id"};Tokens tokens;
    if(tokens_read(&g,1,words,&tokens)!=LAB_OK||tokens.count!=1||tokens.ids[0]!=t)return 6;
    if(tokens_read(&g,0,NULL,&tokens)!=LAB_OK||tokens.count!=0)return 7;
    puts("auxiliary checks passed (core algorithms not tested)");return 0;
}
