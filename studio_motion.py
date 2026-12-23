"""工作室地板上的角色移動、面向和互動。座標以人物腳底為準。"""
from dataclasses import dataclass
from math import hypot, sin, tau
from random import Random

from companion import STATES

FLOORS = {'客廳': (.695, .885), '辦公室': (.667, .87)}
ACTIONS = {'散步': 'walk', '轉身': 'turn', '背後視角': 'back', '交流': 'talk'}
DIALOGUE = {
    '客廳': (
        ('下一件工作要先整理哪份文件？','先把需要核對的那份放到最前面。'),
        ('下次交辦前，先寫好三個重點吧。','好，我也會把參考來源一起列出來。'),
        ('剛才討論的想法要放在哪裡？','記到專案筆記吧，下次比較好找。'),
        ('休息一下再開始下一件事？','好，等下先看原文，再一起整理摘要。'),
    ),
    '辦公室': (
        ('引文核對時，要從哪段開始？','先比對摘要的第一段，再看其他段落。'),
        ('如果原文和草稿有差異呢？','把需要改的行號記下來，方便回查。'),
        ('交付前要不要再看一次版本？','要，順便確認檔名和引文是否一致。'),
        ('下一份報告想怎麼分工？','你先整理重點，我會逐項回查來源。'),
    ),
}


@dataclass
class Actor:
    x: float
    y: float
    face: str
    next_idle: float
    route: tuple = ()
    progress: float = 0
    distance: float = 0
    blocked: float = 0
    purpose: str = ''
    partner: str = ''
    turn_from: str = ''
    turn_start: float = -2
    action_start: float = 0
    action_end: float = 0
    line: str = ''
    line_until: float = 0
    preview: str = ''
    preview_until: float = 0
    exchange: tuple = ()
    exchange_ai: bool = False
    speech_ai: bool = False

    def turn(self, face, now):
        if self.face != face:
            self.turn_from, self.face, self.turn_start = self.face, face, now

    def status(self, now, actual='idle'):
        return self.preview if now < self.preview_until else actual

    def speech(self, now):
        return self.line if self.action_start <= now < self.line_until else ''

    def frame(self, now, actual='idle', *, walk_frames=4, cycle_distance=.058):
        state = self.status(now, actual)
        turn = (now - self.turn_start) / .30
        if turn < 1:
            if turn < .5:
                return 'turn', self.turn_from, min(3, int(turn*8))
            return 'turn', self.face, max(0, 3-int((turn-.5)*8))
        if self.route and not self.blocked:
            # 場景移動距離驅動步態。獨立人物按步幅與畫面大小校準循環距離。
            return 'walk', self.face, int(self.distance / cycle_distance * walk_frames) % walk_frames
        if self.speech(now):
            return 'talk', self.face, int((now-self.action_start)*9) % 3
        # 工作與審核的姿勢轉到三分之四角度，手勢和道具才看得清楚。
        facing = self.face if state=='idle' else self.face.split('-')[-1]
        return state, facing, 0 if state=='idle' else int(now * 7) % 8


class StudioMotion:
    def __init__(self, seed=None):
        self.actors = {}
        self.scene = None
        self.previous_time = None
        self.random = Random(seed)
        self.working = ''
        self.generated_only = False

    def update(self, scene, names, now, working=''):
        low, high = FLOORS[scene]
        if self.scene != scene:
            # 換場景時保留人物橫向站位，讓腳底回到新場景地板範圍。
            self.scene = scene
            for actor in self.actors.values():
                actor.y = min(high, max(low, actor.y))
                actor.route = ()
                actor.purpose = ''
                actor.next_idle = now
            self.working = ''
        dt = min(.08, now-self.previous_time) if self.previous_time is not None else 0
        self.previous_time = now
        for name in self.actors.keys()-set(names):
            del self.actors[name]
        for index, name in enumerate(names):
            x = .18 + .64 * index / max(1, len(names)-1) if len(names)>1 else .48
            y = high - (.075 if index%2 else .035)
            if name not in self.actors:
                candidates = [(x, y)] + [(px, py) for py in (high-.04, low+.025, high-.095)
                                           for px in (.16,.29,.42,.55,.68,.81,.88)]
                # 先試新成員的站位，擁擠時選擇距離現有人物最遠的位置。
                if self.actors:
                    def clearance(position):
                        return min(hypot(position[0]-a.x, 1.7*(position[1]-a.y)) for a in self.actors.values())
                    if clearance(candidates[0]) < .12:
                        x, y = max(candidates, key=clearance)
                self.actors[name] = Actor(x, y, 'right' if x<.5 else 'left', now+2+index*.65)
        if working != self.working:
            if self.working in self.actors:
                last = self.actors[self.working]
                last.purpose = ''
                last.route = ()
                last.next_idle = max(last.next_idle, now+1.5)
            self.working = working
            if working in self.actors:
                worker = self.actors[working]
                worker.preview_until = 0
                # 依場景移動到最接近的桌前工作點。
                desks = (.56, .74) if scene == '客廳' else (.23, .5, .77)
                target = min(desks, key=lambda x: abs(worker.x-x))
                self.plan(worker, (target, low+.012), now, 'work')
        for name, actor in self.actors.items():
            if actor.route:
                self.advance(name, actor, now, dt)
            elif name != working and now >= max(actor.next_idle, actor.action_end, actor.preview_until):
                self.idle(name, now)
        return self.actors

    def plan(self, actor, target, now, purpose='', partner=''):
        actor.route, _ = self.path(actor, target)
        actor.progress = actor.distance = actor.blocked = 0
        actor.purpose, actor.partner = purpose, partner
        actor.action_end = 0
        actor.line_until = 0
        actor.exchange = ()
        actor.exchange_ai = False
        actor.turn(self.direction(actor, *self.point(actor.route,.22)), now)

    @staticmethod
    def point(route, t):
        start, middle, target = route
        s = 1-t
        return tuple(s*s*a+2*s*t*b+t*t*c for a, b, c in zip(start, middle, target))

    def path(self, actor, target):
        low, high = FLOORS[self.scene]
        x, y = target
        # 比較兩條走道和直行路徑，選擇離其他人物及其目的地最遠的一條。
        peers = [(other.x,other.y) for other in self.actors.values() if other is not actor]
        peers.extend(other.route[-1] for other in self.actors.values() if other is not actor and other.route)
        best_route = ()
        best_score = float('-inf')
        for guide_y in ((actor.y+y)/2, low, high):
            route = (actor.x,actor.y), ((actor.x+x)/2, guide_y), target
            samples = [self.point(route, t) for t in (.3, .55, .8, 1)]
            clearance = min((hypot(px-ox,1.9*(py-oy)) for px,py in samples for ox,oy in peers), default=.35)
            score = clearance - .12*abs(guide_y-(actor.y+y)/2)
            if score>best_score:
                best_route,best_score = route,score
        return best_route,best_score

    @staticmethod
    def direction(actor, x, y):
        dx, dy = x-actor.x, y-actor.y
        horizontal = ('right' if dx>0 else 'left') if abs(dx)>.012 else actor.face.split('-')[-1]
        return ('back-' if dy < -.025 and abs(dy)*2.8 > abs(dx) else '') + horizontal

    def advance(self, name, actor, now, dt):
        if now-actor.turn_start < .30:
            return
        start, _, target = actor.route
        length = hypot(target[0]-start[0], target[1]-start[1])
        # 接近地板轉角和目的地時逐步加減速，步態由實際移動距離推動。
        speed = .125 * (.50 + .50*sin(actor.progress*tau/2))
        t = min(1, actor.progress + speed*dt/max(length, .02))
        x, y = self.point(actor.route, t)
        for peer, other in self.actors.items():
            if peer == name or abs(x-other.x) >= .112 or abs(y-other.y) >= .050:
                continue
            closer = hypot(x-other.x, 1.5*(y-other.y)) < hypot(actor.x-other.x, 1.5*(actor.y-other.y))
            if closer:
                actor.blocked += dt
                if actor.blocked > 1.15:
                    # 讓路時轉進另一條地板走道，避免互相推擠或穿過對方。
                    low, high = FLOORS[self.scene]
                    moved_y = high-.01 if other.y < (low+high)/2 else low+.01
                    self.plan(actor, (actor.x, moved_y), now, 'yield')
                return
        actor.blocked = 0
        # 用路線前方的局部切線判斷視角，轉彎時角色不再面向直線終點。
        look = self.point(actor.route,min(1,t+.2))
        if t < .89:
            actor.face = self.direction(actor,*look)
        actor.distance += hypot(x-actor.x, y-actor.y)
        actor.x, actor.y, actor.progress = x, y, t
        if t < 1:
            return
        actor.route = ()
        actor.next_idle = now + self.random.uniform(2.7, 6.0)
        if actor.purpose == 'meet':
            self.converse(name, actor.partner, now)
        if actor.purpose == 'work':
            actor.turn(actor.face.split('-')[-1], now)
        if actor.purpose == 'yield' and name == self.working:
            low, _ = FLOORS[self.scene]
            desks = (.56, .74) if self.scene == '客廳' else (.23, .5, .77)
            self.plan(actor, (min(desks, key=lambda x: abs(x-actor.x)), low+.012), now, 'work')

    def converse(self, name, partner, now):
        actor, other = self.actors.get(name), self.actors.get(partner)
        if not other or other.route or partner == self.working or abs(actor.x-other.x)>.25:
            return
        face = 'right' if actor.x<other.x else 'left'
        other.turn('left' if face=='right' else 'right', now)
        actor.turn(face, now)
        if self.generated_only and not actor.exchange:
            return
        first, second = actor.exchange or self.random.choice(DIALOGUE[self.scene])
        # 先顯示提問，對方聽完才回答，兩句各保留足夠時間閱讀。
        actor.line, other.line = first, second
        actor.speech_ai = other.speech_ai = actor.exchange_ai
        actor.action_start, actor.line_until = now+.3, now+3.7
        other.action_start, other.line_until = now+3.7, now+7.1
        actor.action_end = other.action_end = now+7.1
        actor.next_idle = other.next_idle = now+8

    def show_status(self, name, state, now):
        actor = self.actors.get(name)
        if actor is None:
            return False
        if state == 'live':
            if actor.preview_until>now:
                actor.next_idle = now+.6
            actor.preview_until = 0
            return True
        if state not in STATES or name == self.working:
            return False
        actor.route = ()
        actor.action_end = actor.line_until = 0
        actor.preview, actor.preview_until = state, now+8
        actor.turn(actor.face.split('-')[-1], now)
        actor.next_idle = now+8.5
        return True

    def play(self, name, action, now, *, preset=False):
        actor = self.actors.get(name)
        if actor is None or name == self.working:
            return False
        low, high = FLOORS[self.scene]
        actor.route = ()
        actor.next_idle, actor.action_end = now + 4, now
        actor.preview_until = actor.line_until = 0
        if action == 'walk':
            targets = [(max(.13,min(.87,actor.x+dx)), y) for dx in (-.26,-.17,.17,.26)
                       for y in (low+.027, (low+high)/2, high-.02)]
            targets = [point for point in targets if hypot(point[0]-actor.x, point[1]-actor.y)>.115]
            def score(point):
                _, clearance = self.path(actor, point)
                return clearance + self.random.uniform(0,.025)
            self.plan(actor, max(targets, key=score), now)
        elif action == 'talk':
            available = [(hypot(peer.x-actor.x, peer.y-actor.y), key, peer) for key, peer in self.actors.items()
                         if key not in (name, self.working) and max(peer.action_end,peer.preview_until)<=now]
            if not available:
                return False
            _, partner, other = min(available)
            exchange = self.random.choice(DIALOGUE[self.scene]) if preset else ()
            return self.approach(name, partner, now, exchange)
        else:
            horizontal = actor.face.split('-')[-1]
            if action == 'back':
                actor.turn('back-'+horizontal, now)
            else:
                actor.turn('right' if horizontal == 'left' else 'left', now)
        return True

    def approach(self, name, partner, now, exchange=(), *, generated=False):
        # 共用原本的走路避障，回覆只在兩位角色就位後輪流播放。
        actor, other = self.actors.get(name), self.actors.get(partner)
        if not actor or not other or self.working in (name,partner):
            return False
        side = -1 if actor.x<=other.x else 1
        if not .13 <= other.x + side*.155 <= .87:
            side *= -1
        other.route = ()
        other.next_idle = now + 12
        self.plan(actor, (other.x+side*.155,other.y), now,'meet',partner)
        actor.exchange,actor.exchange_ai = exchange,generated
        return True

    def idle(self, name, now):
        # 待機先停留，偶爾交流，其餘時候在桌前與地板走道間移動。
        action = 'walk' if self.generated_only else self.random.choices(('walk', 'talk'), weights=(8, 2))[0]
        self.play(name, action, now)
