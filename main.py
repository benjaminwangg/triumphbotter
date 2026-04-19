import cv2
import numpy as np
import mss
import urllib.request
import os
import base64
from openai import OpenAI
from solver import solve, get_dictionary

# ── API ───────────────────────────────────────────────────────────────────────
client = OpenAI(api_key="") #PUTCODEHERE

# ── Dictionary ────────────────────────────────────────────────────────────────
ENABLE_FILE = "enable1.txt"
COMMON_FILE = "common_words.txt"

if not os.path.exists(ENABLE_FILE):
    print("Downloading ENABLE word list...")
    urllib.request.urlretrieve("https://raw.githubusercontent.com/dolph/dictionary/master/enable1.txt", ENABLE_FILE)

if not os.path.exists(COMMON_FILE):
    print("Downloading common words list...")
    urllib.request.urlretrieve("https://raw.githubusercontent.com/first20hours/google-10000-english/master/20k.txt", COMMON_FILE)

print("Building dictionary...")
with open(COMMON_FILE) as f:
    common = {w.strip().lower() for w in f if w.strip().isalpha()}
with open(ENABLE_FILE) as f:
    enable = {w.strip().lower() for w in f if w.strip().isalpha()}
filtered_words = [w for w in enable if w in common or len(w) == 3]
print(f"  {len(enable):,} → {len(filtered_words):,} words after filtering\n")
dictionary_trie = get_dictionary(filtered_words)

# ── Screen config ─────────────────────────────────────────────────────────────
SCREEN_X, SCREEN_Y, SCREEN_W, SCREEN_H = 34, 366, 300, 300
CELL_SIZE = min(SCREEN_W, SCREEN_H) // 4


# ── Screen capture ────────────────────────────────────────────────────────────

def capture_grid():
    with mss.mss() as sct:
        shot = sct.grab({"left": SCREEN_X, "top": SCREEN_Y,
                         "width": SCREEN_W, "height": SCREEN_H})
        return cv2.cvtColor(np.array(shot), cv2.COLOR_BGRA2BGR)


# ── OCR ───────────────────────────────────────────────────────────────────────

def read_board_gpt(grid_img):
    _, buf = cv2.imencode(".png", grid_img)
    b64 = base64.b64encode(buf).decode("utf-8")
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": [
            {"type": "image_url",
             "image_url": {"url": f"data:image/png;base64,{b64}"}},
            {"type": "text", "text": (
                "This is a 4x4 Word Hunt game grid. "
                "Read the 16 letters left-to-right, top-to-bottom. "
                "Reply with ONLY the 16 uppercase letters separated by spaces. "
                "Example: A B C D E F G H I J K L M N O P"
            )},
        ]}],
        max_tokens=50,
    )
    raw = response.choices[0].message.content.strip().upper()
    letters = [c for c in raw.split() if c.isalpha() and len(c) == 1]
    if len(letters) != 16:
        print(f"  !! GPT unexpected output: {raw!r}")
        letters = (letters + ["?"] * 16)[:16]
    return [letters[r*4:(r+1)*4] for r in range(4)]


# ── Drawing ───────────────────────────────────────────────────────────────────

def draw_path(grid_img, word, path):
    scale = 3
    out = cv2.resize(grid_img, (SCREEN_W * scale, SCREEN_H * scale),
                     interpolation=cv2.INTER_NEAREST)
    cs = CELL_SIZE * scale

    pts = [(col * cs + cs // 2, row * cs + cs // 2) for row, col in path]

    for i in range(len(pts) - 1):
        cv2.line(out, pts[i], pts[i+1], (0, 220, 255), 4)

    for i, (px, py) in enumerate(pts):
        r = cs // 3
        cv2.circle(out, (px, py), r, (0, 220, 255), -1)
        cv2.circle(out, (px, py), r, (0, 0, 0), 2)
        label = str(i + 1)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
        cv2.putText(out, label, (px - tw//2, py + th//2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)

    cv2.rectangle(out, (0, 0), (out.shape[1], 40), (20, 20, 20), -1)
    cv2.putText(out, f"  {word.upper()}   ({len(word)} letters)",
                (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (0, 220, 255), 2)
    return out


def make_words_panel(sorted_sol, panel_w=340):
    ROW_H   = 30
    N_WORDS = 30
    panel_h = 50 + ROW_H * N_WORDS
    panel = np.full((panel_h, panel_w, 3), (28, 28, 28), dtype=np.uint8)

    cv2.rectangle(panel, (0, 0), (panel_w, 44), (45, 45, 45), -1)
    cv2.putText(panel, f"WORDS FOUND: {len(sorted_sol)}",
                (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 220, 255), 2)

    for i, (word, _) in enumerate(sorted_sol[:N_WORDS]):
        y = 50 + i * ROW_H
        if i % 2 == 0:
            cv2.rectangle(panel, (0, y - 2), (panel_w, y + ROW_H - 4), (38, 38, 38), -1)
        color = (0, 215, 255) if i < 3 else (195, 195, 195)
        cv2.putText(panel, f"  {i+1:2}. {word.upper()}",
                    (6, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 1)
        cv2.putText(panel, str(len(word)),
                    (panel_w - 28, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (90, 90, 90), 1)

    return panel


# ── Main loop ─────────────────────────────────────────────────────────────────

def run():
    print("="*50)
    print("  Triumph Botter")
    print(f"  Grid: x={SCREEN_X} y={SCREEN_Y} {SCREEN_W}x{SCREEN_H}px")
    print("  s = scan    q = quit")
    print("="*50 + "\n")

    PREV_WIN  = "Triumph Botter  |  s=scan  q=quit"
    PATH_WIN  = "Best Word Path"
    WORDS_WIN = "Words Found"

    blank_path = np.full((SCREEN_H * 3 + 42, SCREEN_W * 3, 3), 28, dtype=np.uint8)
    cv2.putText(blank_path, "Press 's' to scan",
                (30, blank_path.shape[0] // 2),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (80, 80, 80), 2)

    cv2.imshow(PATH_WIN,  blank_path)
    cv2.imshow(WORDS_WIN, make_words_panel([]))

    while True:
        grid_img = capture_grid()

        preview = cv2.resize(grid_img, (SCREEN_W * 2, SCREEN_H * 2),
                             interpolation=cv2.INTER_NEAREST)
        cs2 = CELL_SIZE * 2
        for r in range(4):
            for c in range(4):
                cv2.rectangle(preview, (c*cs2, r*cs2), ((c+1)*cs2, (r+1)*cs2),
                               (80, 80, 220), 2)

        cv2.imshow(PREV_WIN, preview)
        key = cv2.waitKey(50) & 0xFF

        if key == ord('q'):
            break

        elif key == ord('s'):
            scanning = blank_path.copy()
            cv2.putText(scanning, "Scanning...",
                        (20, scanning.shape[0] // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 200, 255), 2)
            cv2.imshow(PATH_WIN, scanning)
            cv2.waitKey(1)

            grid_img  = capture_grid()
            board     = read_board_gpt(grid_img)

            print("\n>> Board:")
            for row in board:
                print("   " + " | ".join(row))

            solutions  = solve(board, dictionary_trie)
            sorted_sol = sorted(solutions.items(), key=lambda x: len(x[0]), reverse=True)

            print(f">> {len(solutions)} words. Top 5:")
            for i, (w, _) in enumerate(sorted_sol[:5]):
                print(f"   {i+1}. {w.upper()}")

            path_img  = draw_path(grid_img, *sorted_sol[0]) if sorted_sol else blank_path.copy()
            words_img = make_words_panel(sorted_sol)

            cv2.imshow(PATH_WIN,  path_img)
            cv2.imshow(WORDS_WIN, words_img)

    cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
