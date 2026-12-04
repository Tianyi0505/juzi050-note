# SysY2022 前端（Python 3）

本目录为项目 4 的 **4.2 词法、4.3 语法、4.4 语义与自定义 IR** 实现；没有后端、目标程序、IR 解释器或标准输出比较。手写扫描器和递归下降语法分析器，不调用宿主 `gcc` 编译 SysY。运行环境：本次实测为 **Python 3.14.6**，仅使用标准库；代码需要 Python **3.10+**（联合类型注解）。无需安装第三方包。

## 运行

从项目根目录运行（Windows PowerShell 中可直接使用 `/` 路径）：

```powershell
python 实现/cli.py 学生配套/testbench/testcases/student/float_array.sy --stage tokens -o 实现/tokens.json
python 实现/cli.py 学生配套/testbench/testcases/student/float_array.sy --stage ast -o 实现/ast.json
python 实现/cli.py 学生配套/testbench/testcases/student/float_array.sy --stage ir --check-ir -o 实现/float_array.ir.json
python 实现/test_frontend.py --json 实现/test-results.json
```

不加 `-o` 则将 UTF-8 JSON 输出到标准输出。命令行退出码 0 表示完成本阶段；词法/语法/语义错误在标准错误打印路径及 `A/B/1..13 at 行:列`，退出码 1。`--check-ir` 仅在 `--stage ir` 有效；语义分析生成 IR 时也执行一次结构检查。`tokens`、`ast` 阶段不会做语义检查。CLI 可用 `python 实现/cli.py -h` 查看选项。

## 数据形状与阶段

| 模块 | 输入 → 输出 | 约定 |
| --- | --- | --- |
| `lexer.py` | 源码 → `list[Token(kind,text,value,line,column)]` | 行列从 1 开始；末尾 EOF；注释跳过，数值按 32 位转换。 |
| `parser.py` | Token → `Node(tag,line,column,data)` | 结构化 `data` 保存声明、函数、块、表达式、控制流；`Exp=AddExp`、`Cond=LOrExp`。 |
| `semantic.py` | AST → `Module` | `Symbol(name,type,storage,const,constant,function,params)` 和作用域栈；`Type(base,dims)`，`dims` 首维 `None` 表示数组形参。 |
| `ir.py` | `Module(globals,functions,externals)` | 函数有 `name/returns/params/instructions`；每条 `Instruction(op,args,result,type)`；临时量 `%tN`、局部对象 `%sN_name`、全局对象 `@name`。 |
| `cli.py` | 源文件 → JSON | `--stage tokens/ast/ir`；`--check-ir` 检查非 SSA 三地址 IR 的主要类型、定义先于使用、标签跳转与调用签名。 |

IR 的 `alloc` 声明局部存储，`load/store` 读写，`addr` 计算数组元素地址（步长以 4 字节计算），`binary/unary/compare/convert` 处理运算及类型转换，`branch/jump/label` 表示控制流，`call/return` 表示调用/返回。短路 `&&/||` 在条件上下文转换为带中间标签的条件分支，不先计算右操作数；数组初始化按维度边界行优先展开，缺项显式补零。`verify` 是**结构检查而非执行验证**：检查合法操作码、主要操作数/结果类型、函数调用参数/返回类型、未定义临时量、唯一标签、分支目标和返回类型。不会证明控制流可达、运行结果、内存安全或与正式判题器等价。

## 实际覆盖与测试

`test_frontend.py` 直接调用本实现的词法、语法、语义分析和 IR 检查，不使用宿主 C 编译器判定测试通过。可重复运行，摘要及每例结果写入 [`test-results.json`](<test-results.json>)。**本次实测**：课程公开正例 **10/10**（`学生配套/testbench/testcases/student/*.sy`）、原创用例 **6/6**（`原创用例/*.sy`，包括含 `%` 的 `branch_loop.sy`）、脚本补充正例 **9/9**、负例 **21/21**（语义错误类别 1–13 各至少一项以及 A/B）、故意构造的畸形 IR **5/5** 被拒绝。正例的“通过”仅表示成功生成并结构检查 IR，不表示执行结果与参考输出一致。

覆盖数值字面量（十/八/十六进制整数、科学计数法十进制与十六进制浮点）、局部/全局声明、常量、嵌套作用域、整数与浮点混算、函数前向引用及递归、数组形参与多维初始化、数组下标、if/else、while、break/continue、条件短路与内置 I/O 函数签名。错误诊断分词法 A、语法 B、语义 1–13，测试仅是代表输入，**不等于逐条语义规则的穷尽性证明**。

## 已知边界

- 不生成可执行代码、不运行 IR；不能验证程序输出、完整控制流或与 GCC 对比。`verify` 的类型核验只覆盖主要指令，不提供完全形式化类型系统。
- 浮点字面量与常量折叠采用 Python `struct` 近似 float32；浮点中间计算、溢出和边缘舍入未做跨平台一致性证明。Python 对任意精度整数的处理与 SysY 的有符号 32 位边界仅在部分阶段折回，不能据此断言所有溢出场景正确。
- 数组初始化、循环分支、多维数组参数通过上述有限样例前端检查，未对任意嵌套花括号、极大数组、深层递归语法或所有异常路径做全覆盖验证。
- 没有实现 `printf`、字符串字面量、指针或非 SysY2022 扩展语法。尚无 IR 优化、SSA 化、控制流图完整性检查。
