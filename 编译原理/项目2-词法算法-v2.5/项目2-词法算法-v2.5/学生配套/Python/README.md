# Python 程序框架（可选）

你可以自主选择 Python 完成项目，评分与其他实现语言遵循同一任务要求。指南的 C 数据结构只是一种表示，可使用 Python 的集合、字典和队列。

完整辅助程序为 regex_parser.py、automata.py、demo.py、check_environment.py；thompson.py、subset.py、minimize.py 包含待实现部分。NotImplementedError 表示未完成，导入成功不代表核心算法正确。

在本目录执行：

```sh
python3 check_environment.py
python3 demo.py '(a|b)*abb' abb aabb ab abba ""
```

第一个命令只检查辅助代码；第二个命令需先完成核心模块。无参数时 demo 使用内置主例；输出 1/0 表示接受/拒绝。空串用终端参数 "" 表示。

需能解释集合去重、状态表示、闭包终止、缺失转移及等价类划分。允许使用标准库容器，不因减少代码行数扣分。请说明复用代码来源，提交自编边界测试，不能以运行给定程序代替核心任务。
