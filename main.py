"""Tiny checkers engine: alpha-beta + iterative deepening on a fixed node
budget, quiescence through forced captures, transposition table, killer and
history move ordering. Deterministic: no clock, no unseeded randomness.
Talks to the env at MAKEFUN_ENV_URL: /game serves the game, /move plays.
Board: 32 dark squares, index i -> rank i//4, file (i%4)*2 + (i//4)%2.
Pieces: 0 empty, 1 black man, 2 black king, -1 white man, -2 white king.
Side: 1 black, -1 white. Black moves first."""

import json
import os
import sys
import urllib.error
import urllib.request

BUDGET = [22000]
MAXD = 12
FILES = "abcdefgh"

# Neighbour table: NBR[i] = list of (dr, step, jump) diagonal directions.
# step is -1 when off the board, jump is -1 when the landing is off it.
NBR = []
for _i in range(32):
    _r, _f = _i // 4, (_i % 4) * 2 + (_i // 4) % 2
    _d = []
    for _dr, _df in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        _r2, _f2 = _r + _dr, _f + _df
        _r3, _f3 = _r + 2 * _dr, _f + 2 * _df
        _step = _r2 * 4 + (_f2 - _r2 % 2) // 2 if 0 <= _r2 < 8 and 0 <= _f2 < 8 else -1
        _jump = _r3 * 4 + (_f3 - _r3 % 2) // 2 if 0 <= _r3 < 8 and 0 <= _f3 < 8 else -1
        if _step >= 0:
            _d.append((_dr, _step, _jump))
    NBR.append(_d)

# Advancement bonus for a man by rank (black's view, white mirrored).
ADV = (0, 4, 8, 14, 20, 28, 40)
# King centralisation bonus per square.
KPS = []
for _i in range(32):
    _r, _f = _i // 4, (_i % 4) * 2 + (_i // 4) % 2
    KPS.append(max(0, 6 - int(abs(_r - 3.5) + abs(_f - 3.5))))
KPS = tuple(KPS)

TT = {}
HIST = [0] * 1024
KILL = [[None, None] for _ in range(64)]
NODES = [0]


class Abort(Exception):
    pass


def sqname(i):
    r = i // 4
    f = (i % 4) * 2 + r % 2
    return FILES[f] + str(r + 1)


def gen_caps(b, s, i, path, caps, out):
    """Extend capture chains for the piece on square i; record full moves."""
    piece = b[i]
    moved = False
    for dr, step, jump in NBR[i]:
        if piece == s and dr != s:
            continue  # men capture only forward
        if jump >= 0 and b[step] * s < 0 and b[jump] == 0:
            victim = b[step]
            b[step] = 0
            b[i] = 0
            crowned = piece == s and (jump // 4 == 7 if s == 1 else jump // 4 == 0)
            b[jump] = 2 * s if crowned else piece
            if crowned:
                out.append((tuple(path + [jump]), tuple(caps + [step])))
            else:
                gen_caps(b, s, jump, path + [jump], caps + [step], out)
            b[step] = victim
            b[i] = piece
            b[jump] = 0
            moved = True
    if not moved and len(path) > 1:
        out.append((tuple(path), tuple(caps)))


def caps(b, s):
    """Capture moves only (multi-jumps included)."""
    out = []
    for i, p in enumerate(b):
        if p * s > 0:
            gen_caps(b, s, i, [i], [], out)
    return out


def gen(b, s):
    """All legal moves for side s: list of (path, caps). Captures compulsory."""
    c = caps(b, s)
    if c:
        return c
    moves = []
    for i, p in enumerate(b):
        if p * s <= 0:
            continue
        for dr, step, _jump in NBR[i]:
            if p == s and dr != s:
                continue
            if b[step] == 0:
                moves.append(((i, step), ()))
    return moves


def has_move(b, s):
    """True if side s has any quiet step (captures checked separately)."""
    for i, p in enumerate(b):
        if p * s > 0:
            for dr, step, _ in NBR[i]:
                if p == s and dr != s:
                    continue
                if b[step] == 0:
                    return True
    return False


def do(b, mv):
    """Apply move; return undo info (from, to, orig_piece, [(sq, piece)])."""
    path, caps = mv
    f, t = path[0], path[-1]
    piece = b[f]
    saved = [(c, b[c]) for c in caps]
    for c, _ in saved:
        b[c] = 0
    b[f] = 0
    moved = piece
    if piece == 1 and t // 4 == 7:
        moved = 2
    elif piece == -1 and t // 4 == 0:
        moved = -2
    b[t] = moved
    return (f, t, piece, saved)


def undo(b, mv, u):
    f, t, piece, saved = u
    b[t] = 0
    b[f] = piece
    for c, v in saved:
        b[c] = v


def ev(b, s):
    """Score from side s's point of view."""
    sc = 0
    for i, p in enumerate(b):
        if p == 1:
            sc += 100 + ADV[i // 4] + (10 if i < 4 else 0)
        elif p == -1:
            sc -= 100 + ADV[7 - i // 4] + (10 if i >= 28 else 0)
        elif p == 2:
            sc += 300 + KPS[i]
        elif p == -2:
            sc -= 300 + KPS[i]
    return sc * s


def order(moves, b, s, ply):
    """Order moves: captures (most pieces first), promotions, killers, history."""
    def key(mv):
        path, caps = mv
        score = len(caps) * 1000
        t = path[-1]
        piece = b[path[0]]
        if (piece == 1 and t // 4 == 7) or (piece == -1 and t // 4 == 0):
            score += 500
        if ply < 64:
            if KILL[ply][0] == mv:
                score += 400
            elif KILL[ply][1] == mv:
                score += 300
        score += HIST[path[0] * 32 + t] // 16
        return -score
    moves.sort(key=key)
    return moves


def qsearch(b, s, alpha, beta, ply):
    NODES[0] += 1
    if NODES[0] > BUDGET[0]:
        raise Abort
    moves = caps(b, s)
    if not moves and not has_move(b, s):
        return -100000
    stand = ev(b, s)
    if stand >= beta:
        return beta
    if stand > alpha:
        alpha = stand
    for mv in order(moves, b, s, ply):
        u = do(b, mv)
        sc = -qsearch(b, -s, -beta, -alpha, ply + 1)
        undo(b, mv, u)
        if sc >= beta:
            return beta
        if sc > alpha:
            alpha = sc
    return alpha


def search(b, s, depth, alpha, beta, ply):
    NODES[0] += 1
    if NODES[0] > BUDGET[0]:
        raise Abort
    if depth <= 0:
        return qsearch(b, s, alpha, beta, ply)
    key = (tuple(b), s, depth)
    ent = TT.get(key)
    if ent is not None:
        sc0, flag, _bm = ent
        if flag == 0:
            return sc0
        if flag == 1 and sc0 >= beta:
            return beta
        if flag == 2 and sc0 <= alpha:
            return alpha
    moves = gen(b, s)
    if not moves:
        return -100000 - depth
    moves = order(moves, b, s, ply)
    if ent is not None and ent[2] is not None and ent[2] in moves:
        moves.remove(ent[2])
        moves.insert(0, ent[2])
    best = -1000000
    bestmv = None
    a = alpha
    for idx, mv in enumerate(moves):
        u = do(b, mv)
        if idx == 0:
            sc = -search(b, -s, depth - 1, -beta, -a, ply + 1)
        else:
            sc = -search(b, -s, depth - 1, -a - 1, -a, ply + 1)
            if sc > a:
                sc = -search(b, -s, depth - 1, -beta, -a, ply + 1)
        undo(b, mv, u)
        if sc > best:
            best = sc
            bestmv = mv
        if sc > a:
            a = sc
            if a >= beta:
                if not mv[1] and ply < 64:
                    if KILL[ply][0] != mv:
                        KILL[ply][1] = KILL[ply][0]
                        KILL[ply][0] = mv
                    HIST[mv[0][0] * 32 + mv[0][-1]] += depth * depth
                break
    if len(TT) > 300000:
        TT.clear()
    if best <= alpha:
        flag = 2
    elif best >= beta:
        flag = 1
    else:
        flag = 0
    TT[key] = (best, flag, bestmv)
    return best


def best_move(b, s):
    moves = gen(b, s)
    if not moves:
        return None
    if len(moves) == 1:
        return moves[0]
    moves = order(moves, b, s, 0)
    best = moves[0]
    n = sum(1 for p in b if p)
    BUDGET[0] = 70000 if n <= 8 else (35000 if n <= 15 else 20000)
    NODES[0] = 0
    try:
        for depth in range(1, MAXD + 1):
            scored = []
            a = -1000000
            for mv in moves:
                u = do(b, mv)
                sc = -search(b, -s, depth - 1, -1000000, -a, 1)
                undo(b, mv, u)
                scored.append((sc, mv))
                if sc > a:
                    a = sc
            scored.sort(key=lambda x: -x[0])
            best = scored[0][1]
            moves = [m for _, m in scored]
    except Abort:
        pass
    return best


def parse_position(pos):
    parts = pos.split()
    mp = {".": 0, "b": 1, "B": 2, "w": -1, "W": -2}
    b = [mp[c] for c in parts[0]]
    s = 1 if parts[1] == "b" else -1
    return b, s


def choose(g):
    b, s = parse_position(g["position"])
    mv = best_move(b, s)
    if mv is None:
        return None
    return "".join(sqname(i) for i in mv[0])


ENV_URL = os.environ.get("MAKEFUN_ENV_URL", "")


def post(path, body):
    req = urllib.request.Request(
        ENV_URL + path,
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        return {"status": "error", "code": e.code}


def main():
    if not ENV_URL:
        sys.exit("MAKEFUN_ENV_URL is not set")
    while True:
        g = post("/game", {})
        if g.get("status") == "done":
            break
        if g.get("status") == "error":
            sys.exit(f"/game failed: {g}")
        while g.get("status") == "your_move":
            mv = choose(g)
            if mv is None or mv not in g.get("legal_moves", []):
                if g.get("legal_moves"):
                    sys.stderr.write(f"FALLBACK illegal move {mv}\n")
                    mv = g["legal_moves"][0]
                else:
                    post("/resign", {"game": g["game"]})
                    break
            g = post("/move", {"game": g["game"], "move": mv})
            if g.get("status") == "error":
                g = post("/game", {})
        if g.get("status") == "over":
            print(f"game {g['game']}: {g.get('outcome')} by {g.get('reason')}",
                  file=sys.stderr)


if __name__ == "__main__":
    main()
