import std.fs.*
import std.io.*
import std.collection.*

// 统一阶段数据：Token 只描述原始词素及其 1-based 位置；Node 用标签和子节点表达 AST。
class Token {
    let kind: String
    let text: String
    let line: Int64
    let col: Int64
    init(kind: String, text: String, line: Int64, col: Int64) {
        this.kind = kind; this.text = text; this.line = line; this.col = col
    }
}
class Node {
    let tag: String
    let text: String
    let line: Int64
    let col: Int64
    let kids: ArrayList<Node>
    init(tag: String, text: String, line: Int64, col: Int64) {
        this.tag = tag; this.text = text; this.line = line; this.col = col
        this.kids = ArrayList<Node>()
    }
    func add(n: Node): Node { kids.add(n); return this }
}
class Ty {
    let base: String
    let dims: Array<Int64>
    let constant: Bool
    init(base: String, dims: Array<Int64>, constant: Bool) {
        this.base = base; this.dims = dims; this.constant = constant
    }
    func show(): String {
        var s = base
        for (d in dims) { s += if (d < 0) { "[]" } else { "[${d}]" } }
        return s
    }
}
class Instr {
    let op: String
    let result: String
    let args: Array<String>
    let typ: String
    let line: Int64
    init(op: String, result: String, args: Array<String>, typ: String, line: Int64) {
        this.op = op; this.result = result; this.args = args; this.typ = typ; this.line = line
    }
}
func fail(kind: String, line: Int64, col: Int64, reason: String): Nothing {
    throw IllegalArgumentException("${kind} at ${line}:${col}: ${reason}")
}
func digit(b: UInt8): Bool { b >= 48 && b <= 57 }
func alpha(b: UInt8): Bool { (b >= 65 && b <= 90) || (b >= 97 && b <= 122) || b == 95 }
func space(b: UInt8): Bool { b == 32 || b == 9 || b == 10 || b == 13 }
func word(b: UInt8): Bool { alpha(b) || digit(b) }
func textOf(b: Array<UInt8>, start: Int64, end: Int64): String { String.fromUtf8(b[start..end]) }
func scan(src: String): ArrayList<Token> {
    let b = src.toArray()
    let out = ArrayList<Token>()
    var i: Int64 = 0; var line: Int64 = 1; var col: Int64 = 1
    let keywords = ["const", "int", "float", "void", "if", "else", "while", "break", "continue", "return"]
    while (i < b.size) {
        let start = i; let ln = line; let cn = col
        let c = b[i]
        if (space(c)) { i++ }
        else if (c == 47 && i + 1 < b.size && b[i + 1] == 47) {
            i += 2; while (i < b.size && b[i] != 10) { i++ }
        } else if (c == 47 && i + 1 < b.size && b[i + 1] == 42) {
            i += 2
            while (i + 1 < b.size && !(b[i] == 42 && b[i + 1] == 47)) { i++ }
            if (i + 1 >= b.size) { fail("A", ln, cn, "未终止的块注释") }
            i += 2
        } else if (alpha(c)) {
            i++; while (i < b.size && word(b[i])) { i++ }
            let t = textOf(b, start, i)
            var kind = "IDENT"
            for (k in keywords) { if (k == t) { kind = k } }
            out.add(Token(kind, t, ln, cn))
        } else if (digit(c) || c == 46) {
            if (c == 46 && (i + 1 >= b.size || !digit(b[i + 1]))) { fail("A", ln, cn, "非法字符 .") }
            var hex = false; var dot = false; var exponent = false
            if (c == 48 && i + 1 < b.size && (b[i + 1] == 120 || b[i + 1] == 88)) {
                hex = true; i += 2
                while (i < b.size && (digit(b[i]) || (b[i] >= 65 && b[i] <= 70) || (b[i] >= 97 && b[i] <= 102))) { i++ }
            } else { while (i < b.size && digit(b[i])) { i++ } }
            if (i < b.size && b[i] == 46) {
                dot = true; i++
                while (i < b.size && (digit(b[i]) || (hex && ((b[i] >= 65 && b[i] <= 70) || (b[i] >= 97 && b[i] <= 102))))) { i++ }
            }
            if (i < b.size && ((hex && (b[i] == 112 || b[i] == 80)) || (!hex && (b[i] == 101 || b[i] == 69)))) {
                exponent = true; i++
                if (i < b.size && (b[i] == 43 || b[i] == 45)) { i++ }
                let expStart = i
                while (i < b.size && digit(b[i])) { i++ }
                if (expStart == i) { fail("A", ln, cn, "指数缺少数字") }
            }
            if (i < b.size && word(b[i])) { fail("A", ln, cn, "非法数值字面量") }
            let t = textOf(b, start, i)
            if ((hex && dot && !exponent) || (hex && t.size <= 2)) { fail("A", ln, cn, "非法十六进制数") }
            if (!dot && !exponent && !hex && t.size > 1 && c == 48) {
                for (v in t.toArray()) { if (v == 56 || v == 57) { fail("A", ln, cn, "非法八进制数") } }
            }
            let kind = if (dot || exponent) { "FLOAT_CONST" } else { "INT_CONST" }
            if (kind == "INT_CONST") { literal(Node("number", "${kind}|${t}", ln, cn)) }
            out.add(Token(kind, t, ln, cn))
        } else {
            i++
            var t = textOf(b, start, i)
            if (i < b.size) {
                let pair = textOf(b, start, i + 1)
                if (pair == "<=" || pair == ">=" || pair == "==" || pair == "!=" || pair == "&&" || pair == "||") {
                    i++; t = pair
                }
            }
            if (!("+-*/%!<>=;:,(){}[]".contains(t) || t == "<=" || t == ">=" || t == "==" || t == "!=" || t == "&&" || t == "||") || t == "&" || t == "|") { fail("A", ln, cn, "非法字符 ${t}") }
            out.add(Token(t, t, ln, cn))
        }
        // 位置增量按实际字节，SysY 标识符为 ASCII。
        var j = start
        while (j < i) {
            if (b[j] == 10) { line++; col = 1 } else { col++ }
            j++
        }
    }
    out.add(Token("EOF", "", line, col))
    return out
}

class Parser {
    let tokens: ArrayList<Token>
    var pos: Int64 = 0
    init(tokens: ArrayList<Token>) { this.tokens = tokens }
    func now(): Token { tokens[pos] }
    func look(n: Int64): String { if (pos + n >= tokens.size) { return "EOF" }; return tokens[pos + n].kind }
    func take(kind: String): Token {
        let t = now()
        if (kind != "" && t.kind != kind) { fail("B", t.line, t.col, "预期 ${kind}，实际 ${t.kind}") }
        pos++; return t
    }
    func accept(kind: String): Bool { if (now().kind == kind) { take(kind); return true }; return false }
    func n(tag: String, t: Token, text: String): Node { Node(tag, text, t.line, t.col) }
    func parse(): Node {
        let root = Node("program", "", 1, 1)
        while (now().kind != "EOF") {
            if (now().kind == "const" || ((now().kind == "int" || now().kind == "float") && look(2) != "(")) {
                let d = decl(); for (item in d.kids) { root.add(item) }
            } else { root.add(functionDef()) }
        }
        return root
    }
    func dims(param: Bool): Node {
        let result = Node("dims", "", now().line, now().col)
        while (accept("[")) {
            if (param && result.kids.size == 0) { result.add(Node("unknown", "", now().line, now().col)) }
            else { result.add(expr()) }
            take("]")
        }
        return result
    }
    func decl(): Node {
        let start = now(); let constant = accept("const")
        let base = take("")
        if (base.kind != "int" && base.kind != "float") { fail("B", base.line, base.col, "声明类型必须为 int 或 float") }
        let group = n("decls", start, "")
        while (true) {
            let name = take("IDENT")
            let d = n("decl", name, "${base.kind}|${name.text}|${constant}")
            d.add(dims(false))
            if (accept("=")) { d.add(initializer()) }
            else if (constant) { fail("B", name.line, name.col, "const 必须初始化") }
            group.add(d)
            if (!accept(",")) { break }
        }
        take(";"); return group
    }
    func initializer(): Node {
        let start = now()
        if (accept("{")) {
            let listNode = n("init", start, "")
            if (now().kind != "}") {
                listNode.add(initializer())
                while (accept(",") && now().kind != "}") { listNode.add(initializer()) }
            }
            take("}"); return listNode
        }
        return expr()
    }
    func functionDef(): Node {
        let ret = take("")
        if (ret.kind != "void" && ret.kind != "int" && ret.kind != "float") { fail("B", ret.line, ret.col, "函数返回类型错误") }
        let name = take("IDENT"); take("(")
        let fn = n("function", name, "${ret.kind}|${name.text}")
        let params = n("params", name, "")
        if (now().kind != ")") {
            while (true) {
                let base = take("")
                if (base.kind != "int" && base.kind != "float") { fail("B", base.line, base.col, "参数类型错误") }
                let p = take("IDENT")
                params.add(n("param", p, "${base.kind}|${p.text}").add(dims(true)))
                if (!accept(",")) { break }
            }
        }
        fn.add(params); take(")"); fn.add(block()); return fn
    }
    func block(): Node {
        let t = take("{"); let result = n("block", t, "")
        while (now().kind != "}") {
            if (now().kind == "EOF") { take("}") }
            if (now().kind == "const" || now().kind == "int" || now().kind == "float") {
                let d = decl(); for (item in d.kids) { result.add(item) }
            } else { result.add(stmt()) }
        }
        take("}"); return result
    }
    func stmt(): Node {
        let t = now()
        if (t.kind == "{") { return block() }
        if (accept("if")) {
            take("("); let cond = condition(); take(")")
            let result = n("if", t, "").add(cond).add(stmt())
            if (accept("else")) { result.add(stmt()) }
            return result
        }
        if (accept("while")) { take("("); let cond = condition(); take(")"); return n("while", t, "").add(cond).add(stmt()) }
        if (t.kind == "break" || t.kind == "continue") { take(""); take(";"); return n(t.kind, t, "") }
        if (accept("return")) {
            let r = n("return", t, "")
            if (now().kind != ";") { r.add(expr()) }
            take(";"); return r
        }
        if (accept(";")) { return n("empty", t, "") }
        let left = expr()
        if (accept("=")) {
            if (left.tag != "var") { fail("B", left.line, left.col, "赋值左侧必须是左值") }
            let right = expr(); take(";"); return n("assign", t, "").add(left).add(right)
        }
        take(";"); return n("exprstmt", t, "").add(left)
    }
    func precedence(k: String): Int64 {
        if (k == "||") { return 1 }; if (k == "&&") { return 2 }
        if (k == "==" || k == "!=") { return 3 }
        if (k == "<" || k == "<=" || k == ">" || k == ">=") { return 4 }
        if (k == "+" || k == "-") { return 5 }
        if (k == "*" || k == "/" || k == "%") { return 6 }
        return 0
    }
    func expr(): Node { binary(5, false) }
    func condition(): Node { binary(1, true) }
    func binary(minimum: Int64, cond: Bool): Node {
        var lhs = unary(cond)
        while (precedence(now().kind) >= minimum) {
            let op = take(""); let rhs = binary(precedence(op.kind) + 1, cond)
            lhs = n("binary", op, op.kind).add(lhs).add(rhs)
        }
        return lhs
    }
    func unary(cond: Bool): Node {
        let t = now()
        if (t.kind == "+" || t.kind == "-" || t.kind == "!") {
            take(""); return n("unary", t, t.kind).add(unary(cond))
        }
        if (accept("(")) {
            let v = if (cond) { condition() } else { expr() }
            take(")"); return v
        }
        if (t.kind == "INT_CONST" || t.kind == "FLOAT_CONST") { take(""); return n("number", t, "${t.kind}|${t.text}") }
        let name = take("IDENT")
        if (accept("(")) {
            let call = n("call", name, name.text)
            if (now().kind != ")") {
                call.add(expr()); while (accept(",")) { call.add(expr()) }
            }
            take(")"); return call
        }
        let v = n("var", name, name.text)
        while (accept("[")) { v.add(expr()); take("]") }
        return v
    }
}

func tree(n: Node, indent: String): String {
    var s = "${indent}${n.tag} ${n.text} @${n.line}:${n.col}\n"
    for (kid in n.kids) { s += tree(kid, indent + "  ") }
    return s
}
main(args: Array<String>): Int64 {
    if (args.size < 1 || args.size > 2) {
        eprintln("用法: frontend.exe <source.sy> [tokens|ast|ir]")
        return 2
    }
    let stage = if (args.size == 2) { args[1] } else { "ir" }
    if (stage != "tokens" && stage != "ast" && stage != "ir") { eprintln("阶段必须是 tokens/ast/ir"); return 2 }
    try {
        let file = File(Path(args[0]), Read)
        let source = String.fromUtf8(readToEnd(file))
        file.close()
        let tokens = scan(source)
        if (stage == "tokens") {
            for (t in tokens) { println("${t.kind}\t${t.text}\t${t.line}:${t.col}") }
        } else {
            let ast = Parser(tokens).parse()
            if (stage == "ast") { print(tree(ast, "")) }
            else { print(Analyzer().analyze(ast)) }
        }
        return 0
    } catch (e: Exception) {
        eprintln("${e}")
        return 1
    }
}
