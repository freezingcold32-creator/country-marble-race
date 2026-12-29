import os
import time
import random
import subprocess
import threading
import pygame
import chess
import chess.engine
import pytchat
from flask import Flask

os.environ["SDL_VIDEODRIVER"] = "dummy"

WIDTH, HEIGHT = 1280, 720
FPS = 15
STREAM_URL = os.environ.get("STREAM_URL", "")
YT_VIDEO_ID = os.environ.get("YT_VIDEO_ID", "")
VOTE_SECONDS = 15

app = Flask(__name__)

@app.route("/")
def health():
    return "24/7 YouTube Chat vs Stockfish Live!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

board = chess.Board()
votes = {}
voters = set()
last_chatters = []
chat_wins = 0
bot_wins = 0
draws = 0
lock = threading.Lock()

def youtube_chat_listener():
    while True:
        if not YT_VIDEO_ID:
            time.sleep(10)
            continue
        try:
            chat = pytchat.create(video_id=YT_VIDEO_ID)
            while chat.is_alive():
                for c in chat.get().sync_items():
                    user = c.author.name
                    msg = c.message.strip()
                    if not msg:
                        continue
                    token = msg.lstrip("!").split()[0]
                    with lock:
                        if board.turn == chess.WHITE and user not in voters:
                            try:
                                move = board.parse_san(token)
                                san = board.san(move)
                                votes[san] = votes.get(san, 0) + 1
                                voters.add(user)
                                last_chatters.append(f"{user[:16]}: {san}")
                                if len(last_chatters) > 6:
                                    last_chatters.pop(0)
                            except Exception:
                                pass
                time.sleep(1)
        except Exception:
            time.sleep(5)

def draw_board(screen, font_piece, font_coord, time_left):
    screen.fill((22, 25, 34))
    sq_size = 76
    ox, oy = 60, 56
    light_sq = (235, 236, 208)
    dark_sq = (119, 149, 86)
    last_move = board.peek() if board.move_stack else None

    for rank in range(8):
        for file in range(8):
            sq = chess.square(file, 7 - rank)
            x = ox + file * sq_size
            y = oy + rank * sq_size
            col = light_sq if (rank + file) % 2 == 0 else dark_sq
            if last_move and sq in (last_move.from_square, last_move.to_square):
                col = (245, 246, 130) if (rank + file) % 2 == 0 else (185, 202, 67)
            pygame.draw.rect(screen, col, (x, y, sq_size, sq_size))

            piece = board.piece_at(sq)
            if piece:
                sym = piece.symbol()
                is_white = piece.color == chess.WHITE
                cx, cy = x + sq_size // 2, y + sq_size // 2
                bg_c = (250, 250, 250) if is_white else (30, 32, 38)
                border_c = (40, 40, 40) if is_white else (220, 220, 220)
                txt_c = (20, 20, 25) if is_white else (245, 245, 250)
                pygame.draw.circle(screen, bg_c, (cx, cy), 28)
                pygame.draw.circle(screen, border_c, (cx, cy), 28, 3)
                lbl = font_piece.render(sym.upper(), True, txt_c)
                screen.blit(lbl, (cx - lbl.get_width() // 2, cy - lbl.get_height() // 2))

            if file == 0:
                r_lbl = font_coord.render(str(8 - rank), True, (180, 185, 200))
                screen.blit(r_lbl, (ox - 24, y + 26))
            if rank == 7:
                f_lbl = font_coord.render("abcdefgh"[file], True, (180, 185, 200))
                screen.blit(f_lbl, (x + 30, oy + 8 * sq_size + 8))

    sx = 710
    pygame.draw.rect(screen, (30, 34, 46), (sx, 40, 520, 640), border_radius=12)

    title = pygame.font.SysFont("Arial", 28, bold=True).render("YOUTUBE CHAT vs STOCKFISH", True, (255, 215, 0))
    screen.blit(title, (sx + 25, 60))

    score_txt = font_coord.render(f"CHAT: {chat_wins}   |   BOT: {bot_wins}   |   DRAWS: {draws}", True, (220, 230, 245))
    screen.blit(score_txt, (sx + 25, 108))

    timer_col = (0, 255, 140) if board.turn == chess.WHITE else (255, 110, 110)
    turn_str = f"YOUR TURN (WHITE): {max(0, int(time_left))}s" if board.turn == chess.WHITE else "STOCKFISH THINKING..."
    t_lbl = pygame.font.SysFont("Arial", 24, bold=True).render(turn_str, True, timer_col)
    screen.blit(t_lbl, (sx + 25, 152))

    hint = font_coord.render("Type any move in chat: e4, Nf3, Bc4, O-O", True, (160, 175, 200))
    screen.blit(hint, (sx + 25, 190))

    v_title = pygame.font.SysFont("Arial", 20, bold=True).render("LIVE CHAT VOTES:", True, (120, 200, 255))
    screen.blit(v_title, (sx + 25, 235))

    sorted_v = sorted(votes.items(), key=lambda x: x[1], reverse=True)[:5]
    if not sorted_v:
        none_lbl = font_coord.render("Waiting for chat votes (auto-move if 0)...", True, (140, 150, 170))
        screen.blit(none_lbl, (sx + 25, 270))
    else:
        for i, (m_san, cnt) in enumerate(sorted_v):
            bar_y = 270 + i * 36
            pygame.draw.rect(screen, (50, 130, 240), (sx + 25, bar_y, min(320, 60 + cnt * 40), 28), border_radius=6)
            m_lbl = font_coord.render(f"{m_san}  ({cnt} votes)", True, (255, 255, 255))
            screen.blit(m_lbl, (sx + 35, bar_y + 3))

    c_title = pygame.font.SysFont("Arial", 20, bold=True).render("RECENT VOTERS:", True, (120, 255, 170))
    screen.blit(c_title, (sx + 25, 470))
    for i, entry in enumerate(last_chatters):
        c_lbl = font_coord.render(entry, True, (230, 235, 245))
        screen.blit(c_lbl, (sx + 25, 505 + i * 26))

def run_stream():
    global board, votes, voters, chat_wins, bot_wins, draws
    pygame.init()
    screen = pygame.Surface((WIDTH, HEIGHT))
    font_piece = pygame.font.SysFont("Arial", 32, bold=True)
    font_coord = pygame.font.SysFont("Arial", 18, bold=True)

    engine = chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish")
    engine.configure({"UCI_LimitStrength": True, "UCI_Elo": 1350})

    ffmpeg_proc = None
    if STREAM_URL:
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
            "-i", "-",
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
            "-b:v", "2500k", "-maxrate", "2500k", "-bufsize", "5000k",
            "-pix_fmt", "yuv420p", "-g", str(FPS * 2),
            "-c:a", "aac", "-b:a", "128k",
            "-f", "flv", STREAM_URL
        ]
        ffmpeg_proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    clock = pygame.time.Clock()
    turn_start = time.time()

    while True:
        with lock:
            if board.is_game_over():
                res = board.result()
                if res == "1-0":
                    chat_wins += 1
                elif res == "0-1":
                    bot_wins += 1
                else:
                    draws += 1
                board.reset()
                votes.clear()
                voters.clear()
                turn_start = time.time()

            elapsed = time.time() - turn_start
            time_left = VOTE_SECONDS - elapsed

            if board.turn == chess.WHITE and time_left <= 0:
                if votes:
                    best_san = max(votes.items(), key=lambda x: x[1])[0]
                    move = board.parse_san(best_san)
                else:
                    move = random.choice(list(board.legal_moves))
                board.push(move)
                votes.clear()
                voters.clear()

            elif board.turn == chess.BLACK and not board.is_game_over():
                result = engine.play(board, chess.engine.Limit(time=0.4))
                board.push(result.move)
                turn_start = time.time()

            draw_board(screen, font_piece, font_coord, time_left)

        if ffmpeg_proc and ffmpeg_proc.stdin:
            try:
                ffmpeg_proc.stdin.write(pygame.image.tostring(screen, "RGB"))
            except BrokenPipeError:
                break

        clock.tick(FPS)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    threading.Thread(target=youtube_chat_listener, daemon=True).start()
    run_stream()
