"""Космический рейд: вертикальный шутер на pygame."""
import math
import random
import sys

import pygame
from pygame import Vector2 as V

WIDTH, HEIGHT, FPS = 480, 720, 60
WHITE, YELLOW, RED = (240, 240, 240), (255, 220, 60), (240, 70, 80)
BLUE, GREEN, PURPLE = (70, 170, 255), (80, 230, 130), (190, 100, 255)
ORANGE, CYAN = (255, 150, 50), (80, 240, 240)

# тип врага: здоровье, радиус, скорость, пауза стрельбы, цвет, очки
ENEMIES = {
    "scout": (2, 16, 2.6, 100, ORANGE, 10),
    "hunter": (5, 20, 1.6, 80, PURPLE, 25),
    "tank": (12, 28, 1.0, 120, RED, 50),
    "boss": (150, 60, 1.0, 45, RED, 500),
}
# бонус: буква и цвет
BONUSES = {
    "weapon": ("W", YELLOW), "rapid": ("F", ORANGE), "shield": ("S", CYAN),
    "life": ("+", GREEN), "bomb": ("B", RED), "magnet": ("M", PURPLE),
}


class Enemy:
    def __init__(self, kind, level):
        hp, self.r, self.speed, self.delay, self.color, self.score = ENEMIES[kind]
        self.kind = kind
        self.hp = self.max_hp = hp + (level * 40 if kind == "boss" else level // 2)
        x = WIDTH / 2 if kind == "boss" else random.randint(40, WIDTH - 40)
        self.pos = V(x, -self.r)
        self.timer = random.randint(30, self.delay)
        self.age = 0

    def update(self, target, shots):
        self.age += 1
        if self.kind == "boss":
            self.pos.y = min(130, self.pos.y + self.speed)
            self.pos.x = WIDTH / 2 + math.sin(self.age / 70) * 160
        else:
            self.pos.y += self.speed
            if self.kind == "hunter":
                self.pos.x += math.sin(self.age / 30) * 2.5
        self.timer -= 1
        if self.timer > 0 or self.pos.y < 0:
            return
        self.timer = self.delay
        aim = target - self.pos
        aim = aim.normalize() if aim.length() else V(0, 1)
        if self.kind == "scout":
            angles, direction = [0], V(0, 1)
        elif self.kind == "hunter":
            angles, direction = [0], aim
        elif self.kind == "tank":
            angles, direction = [-20, 0, 20], V(0, 1)
        elif (self.age // 200) % 2:  # босс: кольцо
            angles, direction = range(0, 360, 24), V(0, 1)
        else:                        # босс: веер в игрока
            angles, direction = [-24, -12, 0, 12, 24], aim
        for angle in angles:
            shots.append([V(self.pos), direction.rotate(angle) * 4.5])

    def draw(self, screen):
        p, r = self.pos, self.r
        hull = [p + (0, r), p + (-r, -r * 0.6), p + (0, -r * 0.2), p + (r, -r * 0.6)]
        pygame.draw.polygon(screen, self.color, hull)
        pygame.draw.polygon(screen, WHITE, hull, 2)
        pygame.draw.circle(screen, YELLOW, p + (0, r * 0.15), r // 5)
        if self.hp < self.max_hp:
            pygame.draw.rect(screen, RED, (p.x - r, p.y - r - 8, r * 2, 4))
            pygame.draw.rect(screen, GREEN, (p.x - r, p.y - r - 8, r * 2 * self.hp / self.max_hp, 4))


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Космический рейд")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial,dejavusans", 20, bold=True)
        self.big = pygame.font.SysFont("arial,dejavusans", 44, bold=True)
        self.stars = [[random.randrange(WIDTH), random.randrange(HEIGHT), random.randint(1, 3)] for _ in range(100)]
        self.best = 0
        self.reset()

    def reset(self):
        self.pos = V(WIDTH / 2, HEIGHT - 80)
        self.lives, self.weapon, self.bombs = 3, 1, 2
        self.rapid = self.shield = self.magnet = self.safe = 0
        self.bullets, self.shots, self.enemies = [], [], []
        self.items, self.sparks = [], []
        self.score = self.crystals = self.frame = self.flash = self.bosses = 0
        self.state = "play"

    def explode(self, pos, color, count):
        for _ in range(count):
            speed = V(random.uniform(1, 5), 0).rotate(random.uniform(0, 360))
            self.sparks.append([V(pos), speed, random.randint(15, 35), color])

    def damage(self, enemy, amount):
        enemy.hp -= amount
        if enemy.hp > 0 or enemy not in self.enemies:
            return
        self.enemies.remove(enemy)
        self.score += enemy.score
        self.explode(enemy.pos, enemy.color, enemy.r)
        for _ in range(enemy.score // 10 if enemy.kind != "boss" else 25):
            self.items.append(["crystal", enemy.pos + (random.randint(-30, 30), random.randint(-30, 30))])
        if enemy.kind == "boss" or random.random() < 0.15:
            self.items.append([random.choice(list(BONUSES)), V(enemy.pos)])

    def hit_player(self):
        if self.safe:
            return
        if self.shield:
            self.shield = 0
        else:
            self.lives -= 1
            self.weapon = max(1, self.weapon - 1)
        self.safe = 90
        self.explode(self.pos, BLUE, 25)
        if self.lives <= 0:
            self.best = max(self.best, self.score)
            self.state = "over"

    def bomb(self):
        if not self.bombs:
            return
        self.bombs -= 1
        self.flash = 15
        self.shots.clear()
        for enemy in self.enemies[:]:
            self.damage(enemy, 25)

    def collect(self, kind):
        if kind == "crystal":
            self.crystals += 1
            self.score += 2
            if self.crystals % 50 == 0:  # за 50 кристаллов дают жизнь
                self.lives = min(5, self.lives + 1)
        elif kind == "weapon":
            self.weapon = min(4, self.weapon + 1)
        elif kind == "rapid":
            self.rapid = 600
        elif kind == "shield":
            self.shield = 600
        elif kind == "magnet":
            self.magnet = 600
        elif kind == "life":
            self.lives = min(5, self.lives + 1)
        elif kind == "bomb":
            self.bombs = min(5, self.bombs + 1)

    def update(self):
        for star in self.stars:
            star[1] = (star[1] + star[2]) % HEIGHT
        if self.state != "play":
            return
        self.frame += 1
        self.rapid, self.shield = max(0, self.rapid - 1), max(0, self.shield - 1)
        self.magnet, self.safe = max(0, self.magnet - 1), max(0, self.safe - 1)
        self.flash = max(0, self.flash - 1)

        keys = pygame.key.get_pressed()
        move = V((keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a]),
                 (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w]))
        self.pos += move * 6
        self.pos.x = max(20, min(WIDTH - 20, self.pos.x))
        self.pos.y = max(40, min(HEIGHT - 25, self.pos.y))

        # автоогонь
        if self.frame % (6 if self.rapid else 12) == 0:
            spread = {1: [0], 2: [-3, 3], 3: [-10, 0, 10], 4: [-18, -6, 6, 18]}[self.weapon]
            for angle in spread:
                self.bullets.append([self.pos + (angle, -20), V(0, -11).rotate(angle / 2)])

        level = self.frame // (FPS * 30)  # сложность растёт каждые 30 секунд
        boss_alive = any(e.kind == "boss" for e in self.enemies)
        if self.frame // (FPS * 60) > self.bosses and not boss_alive:
            self.bosses += 1
            self.enemies.append(Enemy("boss", self.bosses - 1))
        elif not boss_alive and self.frame % max(25, 70 - level * 7) == 0:
            kind = random.choices(["scout", "hunter", "tank"], [6, 2 + level, level])[0]
            self.enemies.append(Enemy(kind, level))

        for bullet in self.bullets + self.shots:
            bullet[0] += bullet[1]
        for enemy in self.enemies[:]:
            enemy.update(self.pos, self.shots)
            if enemy.pos.distance_to(self.pos) < enemy.r + 14:
                self.hit_player()
                if enemy.kind != "boss":
                    self.damage(enemy, enemy.hp)
            elif enemy.pos.y > HEIGHT + enemy.r:
                self.enemies.remove(enemy)

        for bullet in self.bullets[:]:
            for enemy in self.enemies:
                if bullet[0].distance_to(enemy.pos) < enemy.r:
                    self.bullets.remove(bullet)
                    self.damage(enemy, 1)
                    break
        for shot in self.shots[:]:
            if shot[0].distance_to(self.pos) < 14:
                self.shots.remove(shot)
                self.hit_player()
        self.bullets = [b for b in self.bullets if b[0].y > -20]
        self.shots = [s for s in self.shots if -20 < s[0].x < WIDTH + 20 and -20 < s[0].y < HEIGHT + 20]

        for item in self.items[:]:
            kind, pos = item
            if self.magnet and pos.distance_to(self.pos) < 220:
                pos.move_towards_ip(self.pos, 9)
            else:
                pos.y += 2.5
            if pos.distance_to(self.pos) < 28:
                self.items.remove(item)
                self.collect(kind)
            elif pos.y > HEIGHT + 20:
                self.items.remove(item)

        for spark in self.sparks:
            spark[0] += spark[1]
            spark[2] -= 1
        self.sparks = [s for s in self.sparks if s[2] > 0]

    def text(self, value, font, color, **position):
        image = font.render(value, True, color)
        self.screen.blit(image, image.get_rect(**position))

    def draw(self):
        s = self.screen
        s.fill((60, 40, 50) if self.flash else (8, 8, 26))
        for x, y, layer in self.stars:
            pygame.draw.circle(s, (70 * layer,) * 3, (x, y), layer // 2 + 1)
        for kind, pos in self.items:
            if kind == "crystal":
                pygame.draw.polygon(s, CYAN, [pos + (0, -7), pos + (5, 0), pos + (0, 7), pos + (-5, 0)])
            else:
                letter, color = BONUSES[kind]
                pygame.draw.circle(s, color, pos, 14, 3)
                self.text(letter, self.font, color, center=pos)
        for pos, _ in self.bullets:
            pygame.draw.line(s, YELLOW, pos, pos + (0, 10), 4)
        for enemy in self.enemies:
            enemy.draw(s)
        for pos, _ in self.shots:
            pygame.draw.circle(s, RED, pos, 6)
            pygame.draw.circle(s, WHITE, pos, 3)
        for pos, _, life, color in self.sparks:
            pygame.draw.circle(s, color, pos, 1 + life // 10)

        p = self.pos
        if self.safe % 10 < 5:
            pygame.draw.circle(s, ORANGE, p + (0, 20), random.randint(4, 8))
            pygame.draw.polygon(s, BLUE, [p + (0, -24), p + (20, 18), p + (0, 10), p + (-20, 18)])
            pygame.draw.circle(s, WHITE, p, 5)
        if self.shield:
            pygame.draw.circle(s, CYAN, p, 32, 2)

        self.text(f"Очки: {self.score}", self.font, WHITE, topleft=(10, 8))
        self.text(f"Кристаллы: {self.crystals}", self.font, CYAN, topleft=(10, 32))
        self.text(f"Жизни: {self.lives}", self.font, RED, topright=(WIDTH - 10, 8))
        self.text(f"Бомбы (X): {self.bombs}", self.font, ORANGE, topright=(WIDTH - 10, 32))
        if self.state == "pause":
            self.text("ПАУЗА", self.big, WHITE, center=(WIDTH / 2, HEIGHT / 2))
        elif self.state == "over":
            self.text("ИГРА ОКОНЧЕНА", self.big, RED, center=(WIDTH / 2, HEIGHT / 2))
            self.text(f"Рекорд: {self.best}   R — заново", self.font, WHITE, center=(WIDTH / 2, HEIGHT / 2 + 50))
        pygame.display.flip()

    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_p and self.state != "over":
                        self.state = "pause" if self.state == "play" else "play"
                    elif event.key == pygame.K_x and self.state == "play":
                        self.bomb()
                    elif event.key == pygame.K_r and self.state == "over":
                        self.reset()
            self.update()
            self.draw()
            self.clock.tick(FPS)


if __name__ == "__main__":
    Game().run()
