from dataclasses import dataclass
@dataclass
class DFA:
    alphabet: tuple
    states: set
    start: int
    accept: set
    trans: dict
    def match(self, word):
        state = self.start
        for char in word:
            if char not in self.alphabet or (state, char) not in self.trans:
                return False
            state = self.trans[(state, char)]
        return state in self.accept
