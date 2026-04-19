from trie import Trie
from typing import List, Dict, Tuple, Any

BOARD_SIZE = 4

def get_dictionary(words_list: List[str]) -> Trie:
    dictionary = Trie()
    for word in words_list:
        word = word.strip().lower()
        if len(word) >= 3: # Usually word hunt minimum length is 3
            dictionary.insert(word)
    return dictionary

def get_neighbors(i: int, j: int):
    for delta_i in range(-1, 2, 1):
        for delta_j in range(-1, 2, 1):
            if delta_i == 0 and delta_j == 0:
                continue
            next_i = i + delta_i
            next_j = j + delta_j
            if 0 <= next_i < BOARD_SIZE and 0 <= next_j < BOARD_SIZE:
                yield (next_i, next_j)

def traverse(grid: List[List[str]], i: int, j: int, word: str, order: List[Tuple[int, int]], solutions: Dict[str, List[Tuple[int, int]]], pointer: Dict[str, Any]):
    char = grid[i][j].lower()
    if char not in pointer:
        return
        
    word += char
    order.append((i, j))
    
    pointer = pointer[char]

    if "*" in pointer:
        solutions[word] = list(order)
        # Not deleting the leaf here so overlapping paths can still find this word

    # Mark visited to prevent revisiting the same cell in the path
    grid[i][j] = ""
    for next_i, next_j in get_neighbors(i, j):
        if grid[next_i][next_j] != "" and grid[next_i][next_j].lower() in pointer:
            traverse(grid, next_i, next_j, word, order.copy(), solutions, pointer)
    # Unmark
    grid[i][j] = char

def solve(grid: List[List[str]], dictionary: Trie) -> Dict[str, List[Tuple[int, int]]]:
    solutions = {}
    for i in range(BOARD_SIZE):
        for j in range(BOARD_SIZE):
            if grid[i][j].lower() in dictionary.root:
                traverse(grid, i, j, "", [], solutions, dictionary.root)
    return solutions
