# C 语言配套

完整辅助模块是 lab.h、grammar.c、demo.c、check_environment.c 和 Makefile。四个核心文件保留 LAB_TODO；请依据指南自行实现，不以编译成功或辅助自检通过作为算法完成依据。未实现的入口会立即输出 core task not implemented 并以状态 3 退出。

在本目录执行（代码块没有提示符，可以复制）：

```sh
make
make check
./lab check ../文法/33-5.g
./lab direct ../文法/31-1.g E
./lab leftrec ../文法/31-3.g
./lab factor ../文法/32-3.g
./lab sets ../文法/33-2.g
./lab ll1 ../文法/34-1.g id + id '*' id
./lab ll1 ../文法/34-2.g
```

最后一行表示空句子，不传入空字符串参数，也不传入 `$`。每个命令行参数是完整 token。'*' 和括号等 shell 元字符需用英文直引号保护；id+id 不会由本入口自动分词。程序不读取键盘输入；正常完成后自动退出。

- direct：任务 3.1 的指定非终结符直接消去，保留空语言语义。
- leftrec：任务 3.1 的有前提间接消去，按 %nonterm 声明顺序。
- factor：任务 3.2；无需等待集合或分析器完成。
- sets：任务 3.3，计算并打印 FIRST/FOLLOW/SELECT；不依赖前两个变换。
- ll1：任务 3.4，使用任务 3.3 的结果先建表、检查冲突，再运行无冲突分析器。

返回码：0 成功；1 输入非法；2 容量超限；3 待实现；4 超出范围；5 LL(1) 冲突；6 语法拒绝。算法接口的 Status 与 ParseResult.accepted 分离：语法拒绝本身可成功完成分析，由入口映射为 6。

输入文件先声明 %nonterm、%token、%start，后写产生式。符号/箭头/分支均用空格分隔；ε 独占候选式，内部 len=0。无候选式的非终结符仍可声明，省略其产生式行；不应使用 ε 表示空语言。不要在产生式内使用保留的 $、|、->。文件 # 后为注释。所有符号都需声明，未知符号报错；多行相同左部会合并，完全相同的产生式去重。

输入输出对象不得重叠，只有 LAB_OK 时读取输出。新增符号、产生式、右部、栈、冲突记录都要检查容量；冲突记录超限应返回 LAB_LIMIT，不得越界或静默丢弃冲突。Grammar 输入不能被原地破坏。辅助 grammar_read 仅在成功时赋值输出；grammar_write 输出可再次读取。

不提供平台相关的预编译程序。没有 make 时可执行：

```sh
cc -std=c11 -Wall -Wextra -Wpedantic -Werror -O0 -g demo.c grammar.c leftrec.c leftfactor.c firstfollow.c ll1.c -o lab
cc -std=c11 -Wall -Wextra -Wpedantic -Werror -O0 -g check_environment.c grammar.c -o check_environment
./check_environment
```

若“无响应”，先 Ctrl+C；quote>/dquote> 往往表示引号未配对。算法执行后停住，则检查集合单调增长、产生式去重、栈和输入推进。修改后重新 make；不要把超时或保护上限视为正确的语法拒绝。
