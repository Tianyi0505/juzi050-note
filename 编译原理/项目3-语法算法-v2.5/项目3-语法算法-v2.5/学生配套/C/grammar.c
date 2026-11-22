#include "lab.h"
#include <stdlib.h>
#include <string.h>
const char *status_name(Status s) {
    const char *names[]={"OK","invalid input","capacity exceeded","core task not implemented",
                         "outside supported scope","LL(1) conflict","syntax rejected"};
    return s>=LAB_OK && s<=LAB_REJECT ? names[s] : "unknown status";
}
void grammar_init(Grammar *g) { memset(g,0,sizeof *g); g->start=-1; }
int symbol_find(const Grammar *g,const char *name) {
    for(int i=0;i<g->ns;i++) if(strcmp(g->symbols[i].name,name)==0) return i;
    return -1;
}
Status symbol_add(Grammar *g,const char *name,bool nt,int *id) {
    if(!*name || strlen(name)>=MAX_NAME || strcmp(name,"ε")==0 || strcmp(name,"$")==0 ||
       strcmp(name,"|")==0 || strcmp(name,"->")==0) return LAB_INVALID;
    int old=symbol_find(g,name);
    if(old>=0) { if(g->symbols[old].nonterminal!=nt) return LAB_INVALID; *id=old; return LAB_OK; }
    if(g->ns>=MAX_SYMBOLS) return LAB_LIMIT;
    *id=g->ns++; strcpy(g->symbols[*id].name,name);g->symbols[*id].nonterminal=nt;return LAB_OK;
}
Status production_add(Grammar *g,int lhs,const int *rhs,int len) {
    if(lhs<0 || lhs>=g->ns || !g->symbols[lhs].nonterminal || len<0) return LAB_INVALID;
    if(len>MAX_RHS) return LAB_LIMIT;
    for(int i=0;i<len;i++) if(rhs[i]<0 || rhs[i]>=g->ns) return LAB_INVALID;
    for(int p=0;p<g->np;p++) {
        Production *q=&g->prods[p];
        if(q->lhs==lhs && q->len==len && (len==0 || memcmp(q->rhs,rhs,(size_t)len*sizeof(int))==0)) return LAB_OK;
    }
    if(g->np>=MAX_PRODS) return LAB_LIMIT;
    Production *p=&g->prods[g->np++];p->lhs=lhs;p->len=len;
    if(len) memcpy(p->rhs,rhs,(size_t)len*sizeof(int));return LAB_OK;
}
Status grammar_validate(const Grammar *g) {
    if(g->ns<1 || g->ns>MAX_SYMBOLS || g->np<0 || g->np>MAX_PRODS ||
       g->start<0 || g->start>=g->ns || !g->symbols[g->start].nonterminal) return LAB_INVALID;
    for(int i=0;i<g->np;i++) {
        const Production *p=&g->prods[i];
        if(p->lhs<0 || p->lhs>=g->ns || !g->symbols[p->lhs].nonterminal || p->len<0 || p->len>MAX_RHS) return LAB_INVALID;
        for(int j=0;j<p->len;j++) if(p->rhs[j]<0 || p->rhs[j]>=g->ns) return LAB_INVALID;
    }
    return LAB_OK;
}
static Status read_lines(FILE *file,Grammar *g) {
    char line[2048];bool rules=false;
    while(fgets(line,sizeof line,file)) {
        if(!strchr(line,'\n') && !feof(file)) return LAB_LIMIT;
        char *comment=strchr(line,'#');if(comment) *comment='\0';
        char *word=strtok(line," \t\r\n");if(!word) continue;
        if(word[0]=='%') {
            if(rules) return LAB_INVALID;
            if(strcmp(word,"%start")==0) {
                char *name=strtok(NULL," \t\r\n");if(!name || strtok(NULL," \t\r\n")) return LAB_INVALID;
                int a=symbol_find(g,name);if(a<0 || !g->symbols[a].nonterminal) return LAB_INVALID;g->start=a;
            } else {
                bool nt=strcmp(word,"%nonterm")==0;
                if(!nt && strcmp(word,"%token")!=0) return LAB_INVALID;
                while((word=strtok(NULL," \t\r\n"))) { int id;Status s=symbol_add(g,word,nt,&id);if(s!=LAB_OK)return s; }
            }
            continue;
        }
        rules=true;int a=symbol_find(g,word);
        word=strtok(NULL," \t\r\n");if(a<0 || !g->symbols[a].nonterminal || !word || strcmp(word,"->")!=0) return LAB_INVALID;
        int rhs[MAX_RHS],len=0;bool eps=false,any=false;
        for(;;) {
            word=strtok(NULL," \t\r\n");
            if(!word || strcmp(word,"|")==0) {
                if(!any) return LAB_INVALID;
                Status s=production_add(g,a,rhs,len);if(s!=LAB_OK)return s;
                if(!word) break;len=0;eps=false;any=false;
            } else if(strcmp(word,"ε")==0) {
                if(any) return LAB_INVALID;eps=true;any=true;
            } else {
                if(eps) return LAB_INVALID;
                int id=symbol_find(g,word);if(id<0) return LAB_INVALID;
                if(len>=MAX_RHS) return LAB_LIMIT;rhs[len++]=id;any=true;
            }
        }
    }
    return ferror(file) ? LAB_INVALID : grammar_validate(g);
}
Status grammar_read(const char *path,Grammar *out) {
    FILE *f=fopen(path,"r");if(!f) return LAB_INVALID;
    Grammar *tmp=malloc(sizeof *tmp);if(!tmp) {fclose(f);return LAB_LIMIT;}
    grammar_init(tmp);Status s=read_lines(f,tmp);fclose(f);
    if(s==LAB_OK) *out=*tmp;free(tmp);return s;
}
void print_production(FILE *file,const Grammar *g,int index) {
    const Production *p=&g->prods[index];fprintf(file,"%s ->",g->symbols[p->lhs].name);
    if(!p->len) fputs(" ε",file);
    for(int j=0;j<p->len;j++) fprintf(file," %s",g->symbols[p->rhs[j]].name);
}
void grammar_write(FILE *file,const Grammar *g) {
    fputs("%nonterm",file);for(int i=0;i<g->ns;i++)if(g->symbols[i].nonterminal)fprintf(file," %s",g->symbols[i].name);
    fputs("\n%token",file);for(int i=0;i<g->ns;i++)if(!g->symbols[i].nonterminal)fprintf(file," %s",g->symbols[i].name);
    fprintf(file,"\n%%start %s\n",g->symbols[g->start].name);
    for(int p=0;p<g->np;p++){print_production(file,g,p);fputc('\n',file);}
}
void set_clear(TokenSet *s) {memset(s,0,sizeof *s);}
bool set_insert(TokenSet *s,int t) {if(t<0 || t>END_ID)return false;bool changed=!s->has[t];s->has[t]=1;return changed;}
bool set_union(TokenSet *out,const TokenSet *in) {
    bool changed=false;for(int i=0;i<=END_ID;i++)if(in->has[i])changed=set_insert(out,i)||changed;return changed;
}
void set_print(FILE *file,const Grammar *g,const TokenSet *s) {
    bool comma=false;fputc('{',file);
    for(int t=0;t<=END_ID;t++)if(s->has[t]) {
        if(comma)fputs(", ",file);fputs(t==END_ID?"$":g->symbols[t].name,file);comma=true;
    }
    fputc('}',file);
}
Status tokens_read(const Grammar *g,int argc,char **argv,Tokens *out) {
    if(argc<0 || argc>MAX_TOKENS)return LAB_LIMIT;out->count=0;
    for(int i=0;i<argc;i++) {
        int t=symbol_find(g,argv[i]);if(t<0 || g->symbols[t].nonterminal)return LAB_INVALID;
        out->ids[out->count++]=t;
    }
    return LAB_OK;
}
