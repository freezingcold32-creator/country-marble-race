import os
import math
import random
import subprocess
import threading
import pygame
import pymunk
from flask import Flask

os.environ["SDL_VIDEODRIVER"] = "dummy"

WIDTH, HEIGHT = 1280, 720
FPS = 30
STREAM_URL = os.environ.get("STREAM_URL", "")

COUNTRIES = [
    ("USA", [(178, 34, 52), (255, 255, 255), (60, 59, 110)]),
    ("BRA", [(0, 156, 59), (255, 223, 0), (0, 39, 118)]),
    ("JPN", [(255, 255, 255), (188, 0, 45)]),
    ("GER", [(0, 0, 0), (221, 0, 0), (255, 206, 0)]),
    ("FRA", [(0, 35, 149), (255, 255, 255), (237, 41, 57)]),
    ("MEX", [(0, 104, 71), (255, 255, 255), (206, 17, 38)]),
    ("UK", [(1, 33, 105), (255, 255, 255), (200, 16, 46)]),
    ("IND", [(255, 153, 51), (255, 255, 255), (19, 136, 8)]),
    ("CAN", [(255, 0, 0), (255, 255, 255), (255, 0, 0)]),
    ("KOR", [(255, 255, 255), (205, 46, 58), (0, 71, 160)]),
    ("ARG", [(116, 172, 223), (255, 255, 255), (116, 172, 223)]),
    ("ITA", [(0, 146, 70), (255, 255, 255), (206, 43, 55)]),
]

app = Flask(__name__)

@app.route("/")
def health():
    return "24/7 Country Marble Race Live!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def create_3d_marble(radius, colors):
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    stripe_h = (radius * 2) / len(colors)
    for y in range(radius * 2):
        for x in range(radius * 2):
            dx = x - radius
            dy = y - radius
            dist = math.hypot(dx, dy)
            if dist <= radius:
                nx, ny = dx / radius, dy / radius
                        light = max(0.25, nx * -0.4 + ny * -0.5 + nz * 0.85)
                spec = pow(max(0, nx * -0.5 + ny * -0.6 + nz * 0.7), 18) * 180
                base_col = colors[min(len(colors) - 1, int(y // stripe_h))]
                r = min(255, int(base_col[0] * light + spec))
                g = min(255, int(base_col[1] * light + spec))
                b = min(255, int(base_col[2] * light + spec))
                surf.set_at((x, y), (r, g, b, 255))
    return surf

def run_stream():
    pygame.init()
    screen = pygame.Surface((WIDTH, HEIGHT))
    font_lg = pygame.font.SysFont("Arial", 32, bold=True)
    font_sm = pygame.font.SysFont("Arial", 18, bold=True)

    marble_sprites = {c[0]: create_3d_marble(20, c[1]) for c in COUNTRIES}
    wins = {c[0]: 0 for c in COUNTRIES}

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

    while True:
        space = pymunk.Space()
        space.gravity = (0, 650)

        walls = [
            ((120, 40), (120, 620)),
            ((860, 40), (860, 620)),
            ((120, 620), (430, 690)),
            ((860, 620), (550, 690)),
        ]
        for p1, p2 in walls:
            seg = pymunk.Segment(space.static_body, p1, p2, 8)
            seg.elasticity = 0.75
            seg.friction = 0.1
            space.add(seg)

        pegs = []
        for row in range(5):
            y = 160 + row * 95
            cols = 6 if row % 2 == 0 else 5
            offset = 190 if row % 2 == 0 else 245
            for col in range(cols):
                x = offset + col * 115 + random.randint(-15, 15)
                peg = pymunk.Circle(space.static_body, 12, (x, y))
                peg.elasticity = 0.85
                space.add(peg)
                pegs.append((x, y))

        marbles = []
        shuffled = COUNTRIES[:]
        random.shuffle(shuffled)
        for i, (code, _) in enumerate(shuffled):
            mass = 1
            radius = 20
            moment = pymunk.moment_for_circle(mass, 0, radius)
            body = pymunk.Body(mass, moment)
            body.position = (180 + (i % 6) * 110 + random.randint(-10, 10), 60 + (i // 6) * 45)
            shape = pymunk.Circle(body, radius)
            shape.elasticity = 0.75
            shape.friction = 0.05
            space.add(body, shape)
            marbles.append((code, body))

        winner = None
        race_frames = 0

        while not winner and race_frames < FPS * 45:
            space.step(1.0 / FPS)
            race_frames += 1

            screen.fill((18, 22, 34))
            pygame.draw.rect(screen, (28, 34, 52), (120, 40, 740, 650), border_radius=12)

            for p1, p2 in walls:
                pygame.draw.line(screen, (90, 170, 255), p1, p2, 10)
            pygame.draw.line(screen, (0, 255, 130), (430, 690), (550, 690), 8)

            for px, py in pegs:
                pygame.draw.circle(screen, (10, 12, 20), (px + 4, py + 5), 12)
                pygame.draw.circle(screen, (220, 230, 250), (px, py), 12)
                pygame.draw.circle(screen, (255, 255, 255), (px - 4, py - 4), 4)

            for code, body in marbles:
                bx, by = int(body.position.x), int(body.position.y)
                pygame.draw.circle(screen, (10, 12, 20), (bx + 5, by + 6), 20)
                rotated = pygame.transform.rotate(marble_sprites[code], -math.degrees(body.angle))
                rect = rotated.get_rect(center=(bx, by))
                screen.blit(rotated, rect)
                lbl = font_sm.render(code, True, (255, 255, 255))
                screen.blit(lbl, (bx - lbl.get_width() // 2, by - 34))

                if by >= 680 and not winner:
                    winner = code
                    wins[code] += 1

            pygame.draw.rect(screen, (25, 30, 46), (890, 40, 360, 650), border_radius=12)
            title = font_lg.render("WORLD CUP 24/7", True, (255, 215, 0))
            screen.blit(title, (935, 65))

            sorted_wins = sorted(wins.items(), key=lambda x: x[1], reverse=True)
            for idx, (c_code, count) in enumerate(sorted_wins):
                row_y = 130 + idx * 42
                txt = font_sm.render(f"#{idx+1}  {c_code}  -  {count} WINS", True, (235, 240, 255))
                screen.blit(txt, (925, row_y))

            if winner:
                banner = font_lg.render(f"WINNER: {winner}!", True, (0, 255, 130))
                screen.blit(banner, (380, 320))

            if ffmpeg_proc and ffmpeg_proc.stdin:
                try:
                    ffmpeg_proc.stdin.write(pygame.image.tostring(screen, "RGB"))
                except BrokenPipeError:
                    break

            clock.tick(FPS)

        for _ in range(FPS * 3):
            if ffmpeg_proc and ffmpeg_proc.stdin:
                try:
                    ffmpeg_proc.stdin.write(pygame.image.tostring(screen, "RGB"))
                except BrokenPipeError:
                    break
            clock.tick(FPS)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    run_stream()
