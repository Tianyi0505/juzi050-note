class NFA:
    def __init__(self):
        self.edges = []  # edges[s] 中每项为 (目标状态, 字符)；None 表示 ε。
        self.start = self.accept = None
    def build(self, tree):
        # 完成五条构造规则与 AST 递归，每次清空旧边表，返回 self。
        raise NotImplementedError('请完成 Thompson 构造')
    def closure(self, states):
        # 返回 frozenset，注意 ε 环终止条件。
        raise NotImplementedError('请完成 ε 闭包')
    def move(self, states, char):
        raise NotImplementedError('请完成 move')
    def match(self, word):
        current = self.closure({self.start})
        for char in word:
            current = self.closure(self.move(current, char))
        return self.accept in current
