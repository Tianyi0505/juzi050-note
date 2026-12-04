import std.collection.*
import std.convert.*

// 类型化的非执行三地址码。每条指令记载操作码、结果、参数、结果类型和源行。
class Sym {
    let name: String
    let typ: Ty
    let storage: String
    let isFunction: Bool
    let params: ArrayList<Ty>
    let level: Int64
    var constValue: String = ""
    init(name: String, typ: Ty, storage: String, isFunction: Bool, params: ArrayList<Ty>, level: Int64) {
        this.name = name; this.typ = typ; this.storage = storage; this.isFunction = isFunction
        this.params = params; this.level = level
    }
}
class Value {
    let place: String
    let typ: Ty
    init(place: String, typ: Ty) { this.place = place; this.typ = typ }
}
func scalar(base: String): Ty { Ty(base, Array<Int64>(), false) }
func splitName(s: String): Array<String> { s.split("|") }
func integerLiteral(s: String, n: Node): Int64 {
    try {
        if (s.startsWith("0x") || s.startsWith("0X")) { return Int64.parse(s[2..s.size], radix: 16) }
        if (s.size > 1 && s.startsWith("0")) { return Int64.parse(s[1..s.size], radix: 8) }
        return Int64.parse(s)
    } catch (e: Exception) { fail("A", n.line, n.col, "无效或越界整数 ${s}") }
}
func hexFloat(s: String, line: Int64, col: Int64): Float32 {
    let raw = s.toArray()
    var i: Int64 = 2
    var mantissa: Float64 = 0.0
    var radixPoint: Bool = false
    var scale: Float64 = 1.0
    while (i < raw.size && raw[i] != 112 && raw[i] != 80) {
        if (raw[i] == 46) { radixPoint = true; i++; continue }
        let c = raw[i]
        let d: Int64 = if (digit(c)) { Int64(c - 48) } else if (c >= 65 && c <= 70) { Int64(c - 65) + 10 } else { Int64(c - 97) + 10 }
        if (radixPoint) { scale /= 16.0; mantissa += Float64(d) * scale }
        else { mantissa = mantissa * 16.0 + Float64(d) }
        i++
    }
    i++
    let exponentText = s[i..s.size]
    let exponent = Int64.parse(if (exponentText.startsWith("+")) { exponentText[1..exponentText.size] } else { exponentText })
    if (exponent > 1024 || exponent < -1024) { fail("A", line, col, "十六进制浮点指数超出实现范围 ±1024") }
    var value = mantissa
    if (exponent >= 0) { for (_ in 0..exponent) { value *= 2.0 } }
    else { for (_ in 0..-exponent) { value /= 2.0 } }
    return Float32(value)
}
func literal(n: Node): String {
    let parts = splitName(n.text)
    if (parts[0] == "INT_CONST") {
        let v = integerLiteral(parts[1], n)
        if (v > 4294967295) { fail("A", n.line, n.col, "整数超出32位") }
        return "${v}"
    }
    try {
        if (parts[1].startsWith("0x") || parts[1].startsWith("0X")) { return "${hexFloat(parts[1], n.line, n.col)}" }
        return "${Float32(Float64.parse(parts[1]))}"
    } catch (e: Exception) { fail("A", n.line, n.col, "无效浮点数 ${parts[1]}") }
}
class Analyzer {
    let symbols = ArrayList<Sym>()
    let instructions = ArrayList<Instr>()
    let scopes = ArrayList<Int64>()
    let loops = ArrayList<Array<String>>()
    var level: Int64 = 0
    var serial: Int64 = 0
    var currentReturn = ""
    init() {
        scope()
        builtin("getint", "int", []); builtin("getch", "int", []); builtin("getfloat", "float", [])
        builtin("getarray", "int", ["int[]"]); builtin("getfarray", "int", ["float[]"])
        builtin("putint", "void", ["int"]); builtin("putch", "void", ["int"])
        builtin("putfloat", "void", ["float"])
        builtin("putarray", "void", ["int", "int[]"])
        builtin("putfarray", "void", ["int", "float[]"])
        builtin("starttime", "void", []); builtin("stoptime", "void", [])
    }
    func builtin(name: String, ret: String, params: Array<String>) {
        let types = ArrayList<Ty>()
        for (p in params) {
            if (p.endsWith("[]")) { types.add(Ty(p[0..p.size - 2], [-1], false)) }
            else { types.add(scalar(p)) }
        }
        symbols.add(Sym(name, scalar(ret), "@${name}", true, types, level))
    }
    func scope() { scopes.add(symbols.size); level++ }
    func popScope() {
        let begin = scopes[scopes.size - 1]
        while (symbols.size > begin) { symbols.remove(at: symbols.size - 1) }
        scopes.remove(at: scopes.size - 1); level--
    }
    func unique(prefix: String): String { serial++; return "${prefix}${serial}" }
    func lookup(name: String, n: Node, call: Bool): Sym {
        var j = symbols.size
        while (j > 0) { j--; if (symbols[j].name == name) { return symbols[j] } }
        fail(if (call) { "3" } else { "1" }, n.line, n.col, "未声明的标识符 ${name}")
    }
    func declare(name: String, typ: Ty, n: Node, constant: Bool, isFn: Bool, params: ArrayList<Ty>): Sym {
        var j = symbols.size
        while (j > scopes[scopes.size - 1]) { j--; if (symbols[j].name == name) {
            fail(if (isFn) { "4" } else { "2" }, n.line, n.col, "重复定义 ${name}")
        } }
        let storage = if (level == 1) { "@${name}" } else { unique("%s") + "_${name}" }
        let sym = Sym(name, typ, storage, isFn, params, level)
        symbols.add(sym); return sym
    }
    func emit(op: String, result: String, args: Array<String>, typ: String, n: Node): String {
        instructions.add(Instr(op, result, args, typ, n.line)); return result
    }
    func temporary(op: String, args: Array<String>, typ: String, n: Node): String {
        emit(op, unique("%t"), args, typ, n)
    }
    func constant(n: Node): Int64 {
        if (n.tag == "number") {
            if (splitName(n.text)[0] != "INT_CONST") { fail("13", n.line, n.col, "数组维度必须为整数") }
            return integerLiteral(splitName(n.text)[1], n)
        }
        if (n.tag == "var" && n.kids.size == 0) {
            let sym = lookup(n.text, n, false)
            if (sym.constValue != "" && sym.typ.base == "int" && sym.typ.dims.size == 0) { return Int64.parse(sym.constValue) }
        }
        if (n.tag == "unary") {
            let value = constant(n.kids[0]); if (n.text == "-") { return -value }
            if (n.text == "!") { return if (value == 0) { 1 } else { 0 } }
            return value
        }
        if (n.tag == "binary") {
            let lhs = constant(n.kids[0]); let rhs = constant(n.kids[1])
            if (n.text == "+") { return lhs + rhs }; if (n.text == "-") { return lhs - rhs }
            if (n.text == "*") { return lhs * rhs }
            if (n.text == "/" || n.text == "%") {
                if (rhs == 0) { fail("13", n.line, n.col, "常量表达式除以零") }
                return if (n.text == "/") { lhs / rhs } else { lhs % rhs }
            }
        }
        fail("13", n.line, n.col, "必须为整型常量表达式")
    }
    func typeOf(base: String, dims: Node, constantFlag: Bool): Ty {
        let shapes = ArrayList<Int64>()
        for (dim in dims.kids) {
            if (dim.tag == "unknown") { shapes.add(-1) }
            else {
                let v = constant(dim)
                if (v < 1 || v > 1000000) { fail("13", dim.line, dim.col, "数组维度非法或过大") }
                shapes.add(v)
            }
        }
        return Ty(base, shapes.toArray(), constantFlag)
    }
    func analyze(root: Node): String {
        // 先处理全局对象，再登记所有函数签名。函数体可以前向调用与递归。
        for (item in root.kids) { if (item.tag == "decl") { declaration(item) } }
        for (item in root.kids) {
            if (item.tag == "function") {
                let parts = splitName(item.text)
                let params = ArrayList<Ty>()
                for (p in item.kids[0].kids) {
                    let ps = splitName(p.text)
                    params.add(typeOf(ps[0], p.kids[0], false))
                }
                declare(parts[1], scalar(parts[0]), item, false, true, params)
            }
        }
        for (item in root.kids) { if (item.tag == "function") { functionBody(item) } }
        var out = "# 类型化非执行IR（不执行SysY程序）\n"
        for (inst in instructions) {
            out += "${inst.line}: ${inst.result} = ${inst.op} "
            for (a in inst.args) { out += "${a} " }
            out += ": ${inst.typ}\n"
        }
        return out
    }
    func declaration(n: Node) {
        let parts = splitName(n.text)
        let constantFlag = parts[2] == "true"
        let typ = typeOf(parts[0], n.kids[0], constantFlag)
        let sym = declare(parts[1], typ, n, constantFlag, false, ArrayList<Ty>())
        emit("alloc", sym.storage, [], typ.show(), n)
        if (n.kids.size > 1) {
            if (typ.dims.size == 0 && n.kids[1].tag == "init") {
                if (n.kids[1].kids.size != 1) { fail("13", n.line, n.col, "标量初始化项数量错误") }
                assignInit(sym.storage, typ, n.kids[1].kids[0], n)
            } else if (typ.dims.size == 0) { assignInit(sym.storage, typ, n.kids[1], n) }
            else { initArray(sym, n.kids[1]) }
            if (constantFlag && typ.dims.size == 0 && n.kids[1].tag != "init" && typ.base == "int") {
                sym.constValue = "${constant(n.kids[1])}"
            }
        } else if (constantFlag) { fail("13", n.line, n.col, "const 必须初始化") }
    }
    func initArray(sym: Sym, n: Node) {
        var capacity: Int64 = 1
        for (dim in sym.typ.dims) { capacity *= dim }
        if (capacity > 100000) { fail("13", n.line, n.col, "数组初始化过大") }
        let entries = ArrayList<Node>()
        for (_ in 0..capacity) { entries.add(Node("zero", "", n.line, n.col)) }
        fillArray(n, sym.typ.dims, 0, 0, capacity, entries)
        for (index in 0..capacity) {
            let entry = entries[index]
            let address = temporary("addr", [sym.storage, "${index * 4}"], "ptr<${sym.typ.base}>", entry)
            if (entry.tag == "zero") {
                emit("store", "", [address, if (sym.typ.base == "float") { "0.0" } else { "0" }], sym.typ.base, entry)
            } else { assignInit(address, scalar(sym.typ.base), entry, entry) }
        }
    }
    func fillArray(n: Node, dims: Array<Int64>, depth: Int64, start: Int64, limit: Int64, entries: ArrayList<Node>): Unit {
        if (n.tag != "init") {
            if (start >= limit) { fail("13", n.line, n.col, "数组初始化项过多") }
            entries[start] = n; return
        }
        var at = start
        for (child in n.kids) {
            if (child.tag == "init" && depth + 1 < dims.size) {
                var width: Int64 = 1
                for (j in (depth + 1)..dims.size) { width *= dims[j] }
                at = start + ((at - start + width - 1) / width) * width
                if (at + width > limit) { fail("13", child.line, child.col, "子数组初始化项过多") }
                fillArray(child, dims, depth + 1, at, at + width, entries)
                at += width
            } else if (child.tag == "init") {
                fillArray(child, dims, depth, at, limit, entries); at++
            } else {
                if (at >= limit) { fail("13", child.line, child.col, "数组初始化项过多") }
                entries[at] = child; at++
            }
        }
    }
    func assignInit(storage: String, typ: Ty, n: Node, site: Node) {
        let v = convert(expression(n), typ.base, site)
        emit("store", "", [storage, v.place], typ.base, site)
    }
    func functionBody(n: Node) {
        let parts = splitName(n.text); let sig = lookup(parts[1], n, true)
        currentReturn = parts[0]
        emit("function", parts[1], [], parts[0], n)
        scope()
        for (i in 0..n.kids[0].kids.size) {
            let p = n.kids[0].kids[i]; let details = splitName(p.text)
            let sym = declare(details[1], sig.params[i], p, false, false, ArrayList<Ty>())
            emit("param", sym.storage, [], sym.typ.show(), p)
        }
        block(n.kids[1], false)
        if (currentReturn == "void") { emit("return", "", [], "void", n) }
        else { emit("return", "", [if (currentReturn == "int") { "0" } else { "0.0" }], currentReturn, n) }
        popScope(); emit("endfunction", parts[1], [], "", n)
    }
    func block(n: Node, nested: Bool): Unit {
        if (nested) { scope() }
        for (kid in n.kids) { if (kid.tag == "decl") { declaration(kid) } else { statement(kid) } }
        if (nested) { popScope() }
    }
    func statement(n: Node): Unit {
        if (n.tag == "block") { block(n, true); return }
        if (n.tag == "empty") { return }
        if (n.tag == "exprstmt") { expression(n.kids[0]); return }
        if (n.tag == "assign") {
            let addr = address(n.kids[0]); let sym = lookup(n.kids[0].text, n.kids[0], false)
            if (sym.typ.constant) { fail("13", n.line, n.col, "不能修改常量") }
            if (addr.typ.dims.size > 0) { fail("12", n.line, n.col, "不能给数组赋值") }
            assignInit(addr.place, addr.typ, n.kids[1], n); return
        }
        if (n.tag == "return") {
            if (n.kids.size == 0) {
                if (currentReturn != "void") { fail("10", n.line, n.col, "非void函数缺少返回值") }
                emit("return", "", [], "void", n)
            } else {
                if (currentReturn == "void") { fail("10", n.line, n.col, "void函数不能返回值") }
                let v = convert(expression(n.kids[0]), currentReturn, n)
                emit("return", "", [v.place], currentReturn, n)
            }
            return
        }
        if (n.tag == "break" || n.tag == "continue") {
            if (loops.size == 0) { fail("13", n.line, n.col, "循环控制语句必须在循环内") }
            emit("jump", "", [loops[loops.size - 1][if (n.tag == "break") { 1 } else { 0 }]], "", n)
            return
        }
        if (n.tag == "if") {
            let yes = unique("L"); let no = unique("L"); let end = unique("L")
            condition(n.kids[0], yes, no)
            emit("label", yes, [], "", n); statement(n.kids[1]); emit("jump", "", [end], "", n)
            emit("label", no, [], "", n)
            if (n.kids.size > 2) { statement(n.kids[2]) }
            emit("label", end, [], "", n); return
        }
        if (n.tag == "while") {
            let start = unique("L"); let body = unique("L"); let end = unique("L")
            emit("label", start, [], "", n); condition(n.kids[0], body, end)
            emit("label", body, [], "", n); loops.add([start, end]); statement(n.kids[1])
            loops.remove(at: loops.size - 1)
            emit("jump", "", [start], "", n); emit("label", end, [], "", n); return
        }
        fail("13", n.line, n.col, "未识别语句")
    }
    func condition(n: Node, yes: String, no: String): Unit {
        if (n.tag == "binary" && (n.text == "&&" || n.text == "||")) {
            let mid = unique("L")
            if (n.text == "&&") {
                condition(n.kids[0], mid, no); emit("label", mid, [], "", n)
                condition(n.kids[1], yes, no)
            } else {
                condition(n.kids[0], yes, mid); emit("label", mid, [], "", n)
                condition(n.kids[1], yes, no)
            }
            return
        }
        let v = expression(n)
        if (v.typ.dims.size > 0 || v.typ.base == "void") { fail("11", n.line, n.col, "条件必须为数值") }
        emit("branch", "", [v.place, yes, no], v.typ.base, n)
    }
    func address(n: Node): Value {
        let sym = lookup(n.text, n, false)
        if (sym.isFunction) { fail("6", n.line, n.col, "函数名不能作变量") }
        if (n.kids.size > sym.typ.dims.size) { fail("8", n.line, n.col, "下标过多或非数组") }
        var storage = sym.storage; var offset = ""
        for (i in 0..n.kids.size) {
            let index = expression(n.kids[i])
            if (index.typ.base != "int" || index.typ.dims.size > 0) { fail("7", n.kids[i].line, n.kids[i].col, "数组下标必须为int") }
            var stride: Int64 = 4
            for (j in (i + 1)..sym.typ.dims.size) { stride *= sym.typ.dims[j] }
            let term = temporary("binary *", [index.place, "${stride}"], "int", n)
            offset = if (offset == "") { term } else { temporary("binary +", [offset, term], "int", n) }
        }
        let remaining = ArrayList<Int64>()
        for (j in n.kids.size..sym.typ.dims.size) { remaining.add(sym.typ.dims[j]) }
        let typ = Ty(sym.typ.base, remaining.toArray(), sym.typ.constant)
        if (offset != "") { storage = temporary("addr", [storage, offset], "ptr<${typ.show()}>", n) }
        return Value(storage, typ)
    }
    func convert(v: Value, target: String, n: Node): Value {
        if (v.typ.dims.size > 0 || v.typ.base == "void") { fail("12", n.line, n.col, "不能转换数组或void") }
        if (v.typ.base == target) { return v }
        return Value(temporary("convert", [if (target == "float") { "i2f" } else { "f2i" }, v.place], target, n), scalar(target))
    }
    func expression(n: Node): Value {
        if (n.tag == "number") {
            let base = if (splitName(n.text)[0] == "INT_CONST") { "int" } else { "float" }
            return Value(literal(n), scalar(base))
        }
        if (n.tag == "var") {
            let v = address(n)
            if (v.typ.dims.size > 0) { return v }
            return Value(temporary("load", [v.place], v.typ.base, n), scalar(v.typ.base))
        }
        if (n.tag == "call") {
            let sym = lookup(n.text, n, true)
            if (!sym.isFunction) { fail("5", n.line, n.col, "变量不可调用") }
            if (n.kids.size != sym.params.size) { fail("9", n.line, n.col, "实参数量不匹配") }
            let args = ArrayList<String>()
            args.add(sym.name)
            for (i in 0..n.kids.size) {
                let v = expression(n.kids[i]); let p = sym.params[i]
                if (p.dims.size > 0) {
                    if (v.typ.dims.size != p.dims.size || v.typ.base != p.base) { fail("9", n.line, n.col, "数组实参类型不匹配") }
                    for (j in 1..p.dims.size) {
                        if (p.dims[j] != v.typ.dims[j]) { fail("9", n.line, n.col, "数组后续维度不匹配") }
                    }
                    args.add(v.place)
                } else {
                    if (v.typ.dims.size > 0 || v.typ.base == "void") { fail("9", n.line, n.col, "标量实参类型不匹配") }
                    args.add(convert(v, p.base, n).place)
                }
            }
            let storage = if (sym.typ.base == "void") { "" } else { unique("%t") }
            return Value(emit("call", storage, args.toArray(), sym.typ.base, n), sym.typ)
        }
        if (n.tag == "unary") {
            let v = expression(n.kids[0])
            if (v.typ.dims.size > 0 || v.typ.base == "void") { fail("11", n.line, n.col, "一元运算要求数值") }
            let base = if (n.text == "!") { "int" } else { v.typ.base }
            return Value(temporary("unary ${n.text}", [v.place], base, n), scalar(base))
        }
        if (n.tag == "binary") {
            if (n.text == "&&" || n.text == "||") { fail("11", n.line, n.col, "逻辑运算只能用于条件") }
            let left = expression(n.kids[0]); let right = expression(n.kids[1])
            if (left.typ.dims.size > 0 || right.typ.dims.size > 0 || left.typ.base == "void" || right.typ.base == "void") {
                fail("11", n.line, n.col, "运算需要标量数值")
            }
            if (n.text == "%" && (left.typ.base != "int" || right.typ.base != "int")) { fail("11", n.line, n.col, "%只接受int") }
            let promoted = if (left.typ.base == "float" || right.typ.base == "float") { "float" } else { "int" }
            let a = convert(left, promoted, n); let b = convert(right, promoted, n)
            let comparison = n.text == "<" || n.text == "<=" || n.text == ">" || n.text == ">=" || n.text == "==" || n.text == "!="
            let resultType = if (comparison) { "int" } else { promoted }
            let opcode = if (comparison) { "compare ${n.text}" } else { "binary ${n.text}" }
            return Value(temporary(opcode, [a.place, b.place], resultType, n), scalar(resultType))
        }
        fail("13", n.line, n.col, "未知表达式")
    }
}
