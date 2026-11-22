# C 语言程序框架

## 文件分工

完整辅助代码：lab.h、regex_parser.c、automata.c、demo.c、check_environment.c、Makefile。
待完成任务：thompson.c（构造、闭包、move、NFA 模拟）、subset.c（确定化）、minimize.c（任选一种最小化）。LAB_TODO 是明确的未完成标记。

## 构建与运行

以下命令在 C/ 目录执行，代码块没有终端提示符，可以复制命令。

```sh
make
make check
./demo --nfa '(a|b)*abb' abb aabb ab abba ""
```

辅助自检不依赖核心模块，可以立即通过；未实现核心时，demo 将在标准错误输出 core task not implemented，退出码 3。不要将此解释为字符串拒绝。

完成后主例状态数为 14、5、4。每行输入后的三个值依次为 NFA、DFA、最小 DFA 的匹配结果：1 接受，0 拒绝。没有参数时显示用法。终端参数 "" 表示空串。

没有 make 时可逐条编译：

```sh
cc -std=c11 -Wall -Wextra -Wpedantic -Werror -O0 -g demo.c automata.c regex_parser.c thompson.c subset.c minimize.c -o demo
cc -std=c11 -Wall -Wextra -Wpedantic -Werror -O0 -g check_environment.c automata.c regex_parser.c -o check_environment
./check_environment
```

## 表示与契约

- Regex 使用后序存放的 AST，节点以整数下标关联，root 为根；left/right 未用时为 -1。解析不接受空文本、空白字符、转义或字符类。ε 的文本编码为 UTF-8。
- NFA 使用 head[state] 与 Edge.next 构成邻接链；边存储在数组中，以整数索引访问。EPSILON (-1) 仅用于边的 symbol 字段。
- StateSet.has[q] 取 0/1。集合先 set_clear，再 set_add；所有未使用位保持 0，确保 set_equal 正确。
- DFA 使用 alphabet 指定列，next[q][a] 是状态编号，NO_STATE (-1) 表示缺失转移。新状态和边通过辅助函数分配并检查返回值；输入结构应先 dfa_validate，再模拟。
- Subsets.sets[q] 表示 DFA 状态 q 对应的 NFA 状态集合；Groups.old_to_new[q] 给出原状态组号。不可达或被移除的拒绝类记 -1；空语言的可达原状态对应保留初态 0。
- 输出对象不能覆盖输入对象。辅助算法成功后再使用结果；LAB_OK 与 bool 匹配值分离。demo 对大型对象分配内存并统一释放；核心任务可沿用该存储管理方式。
- 教学容量为 AST 256 结点、NFA 256 状态和 1024 边、DFA 1024 状态、52 个 ASCII 字母。超限返回 LAB_LIMIT，不能越界或当作语言拒绝；可实现动态存储作为拓展。

## 分阶段调试

任务 2.1 完成后用 `./demo --nfa REGEX [WORD ...]`；任务 2.2 完成后用 `./demo --dfa REGEX [WORD ...]`；三个任务完成后用 `./demo REGEX [WORD ...]`。三种模式分别输出 1、2、3 列匹配值。可使用项目 1 的调试器观察状态数组、集合和边表。提交阶段测试入口、日志和完整构建说明。

## 无响应时的排查

本程序不读取标准输入，会打印阶段标记并自动退出。未实现核心算法时输出 `core task not implemented`，返回码为 3。

- 终端显示 `quote>`、`dquote>` 或 `>`：通常是引号未闭合。按 Ctrl+C 取消，使用英文半角直引号重输，不输入指南中的 `$` 提示符。
- 已出现阶段标记后停住：按 Ctrl+C，中断对应算法；检查闭包已访问标记、子集去重、划分收敛条件。
- 修改源码后执行 `make clean`、`make demo` 再试，避免运行其他目录的旧程序。
