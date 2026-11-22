#include "lab.h"
#include <stdlib.h>
#include <string.h>
int main(int argc,char **argv) {
    if(argc<3) {fputs("usage: ./lab check|direct|leftrec|factor|sets|ll1 FILE [NT|TOKEN ...]\n",stderr);return LAB_INVALID;}
    Grammar *g=malloc(sizeof *g),*out=malloc(sizeof *out);
    First *f=calloc(1,sizeof *f);Follow *fo=calloc(1,sizeof *fo);Select *s=calloc(1,sizeof *s);
    Table *m=malloc(sizeof *m);Conflicts *c=calloc(1,sizeof *c);
    Status status=LAB_LIMIT;
    if(!g||!out||!f||!fo||!s||!m||!c)goto done;
    status=grammar_read(argv[2],g);if(status!=LAB_OK)goto done;
    if(strcmp(argv[1],"check")==0) {grammar_write(stdout,g);goto done;}
    if(strcmp(argv[1],"direct")==0) {
        if(argc!=4){status=LAB_INVALID;goto done;}
        int a=symbol_find(g,argv[3]);if(a<0||!g->symbols[a].nonterminal){status=LAB_INVALID;goto done;}
        status=eliminate_direct(g,a,out);
    } else if(strcmp(argv[1],"leftrec")==0)status=eliminate_left_recursion(g,out);
    else if(strcmp(argv[1],"factor")==0)status=left_factor(g,out);
    else if(strcmp(argv[1],"sets")==0||strcmp(argv[1],"ll1")==0) {
        status=compute_first(g,f);if(status==LAB_OK)status=compute_follow(g,f,fo);
        if(status==LAB_OK)status=compute_select(g,f,fo,s);
        if(status!=LAB_OK)goto done;
        if(strcmp(argv[1],"sets")==0) {
            for(int a=0;a<g->ns;a++)if(g->symbols[a].nonterminal) {
                printf("FIRST(%s)=",g->symbols[a].name);set_print(stdout,g,&f->symbol[a].terminals);
                if(f->symbol[a].nullable)fputs(" + epsilon",stdout);
                printf(" FOLLOW(%s)=",g->symbols[a].name);set_print(stdout,g,&fo->symbol[a]);putchar('\n');
            }
            for(int p=0;p<g->np;p++){printf("SELECT[%d]=",p);set_print(stdout,g,&s->production[p]);putchar('\n');}
            goto done;
        }
        status=build_table(g,s,m,c);
        if(status==LAB_CONFLICT) {
            for(int i=0;i<c->count;i++) {
                Conflict x=c->items[i];fprintf(stderr,"conflict [%s,%s]: P%d vs P%d\n",g->symbols[x.nonterminal].name,
                    x.lookahead==END_ID?"$":g->symbols[x.lookahead].name,x.old_production,x.new_production);
            }
            goto done;
        }
        if(status!=LAB_OK)goto done;
        Tokens tokens;ParseResult result;status=tokens_read(g,argc-3,argv+3,&tokens);
        if(status==LAB_OK)status=parse_ll1(g,m,&tokens,&result,stdout);
        if(status==LAB_OK){puts(result.accepted?"ACCEPT":"REJECT");if(!result.accepted)status=LAB_REJECT;}
        goto done;
    } else {status=LAB_INVALID;goto done;}
    if(status==LAB_OK){status=grammar_validate(out);if(status==LAB_OK)grammar_write(stdout,out);}
 done:
    if(status!=LAB_OK)fprintf(stderr,"%s\n",status_name(status));
    free(g);free(out);free(f);free(fo);free(s);free(m);free(c);return (int)status;
}
