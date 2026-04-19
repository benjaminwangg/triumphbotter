class Trie:
    def __init__(self):
        self.root = {}
        self.delimiter = "*"

    def insert(self, word: str) -> None:
        pointer = self.root
        word += self.delimiter
        for char in word:
            if char not in pointer:
                pointer[char] = {}
            pointer = pointer[char]
