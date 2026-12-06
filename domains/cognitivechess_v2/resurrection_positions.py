import chess

moves = "e4 Nh6 Nf3 Nc6 d4 Ng4 d5 Nce5 h3 Nxf3+ gxf3 Nf6 e5 Nh5 f4 g6 Be2 Bh6 Bxh5 gxh5 Qxh5 Bg7 Rg1 Bf8 Nc3 e6 dxe6 dxe6 Be3 Be7 Rd1 Bd7 Rg7 Rf8 f5 exf5 Rxh7 Bb4 e6 Bxe6 Bc5 Bxc5 Rxd8+ Kxd8 Rh8 Ke7 Qg5+ Ke8 Qh4 Rxh8 Qxh8+ Bf8 Qf6 Bc8 Nb5 Bb4+ Kf1 Ba5 Qxf5 Bxf5 Nxc7+ Bxc7 a3 Bxc2 h4 Bd1 Kg2 Rc8 f3 Bb6 Kg3 Rc4 f4 Rc5 h5 Rxh5 f5 Rxf5 Kg2 Bh5 Kg3 Rb5 Kf4 Rxb2 Kf5 Re2 Kg5 Bf3 Kf5 Rg2 Ke5 Rg4 Kf5 Re4 Kf6 Re7 Kg7 Re6 Kh8 Bd4+ Kg8 Re5 Kg7 Re3+ Kg8 Rxa3 Kh7 Ra6 Kg8 Rf6 Kg7 Rf4+ Kh6 Rf6+ Kg5 Be5 Kh4 Rf4+ Kh3 Rf5 Kh4 Rf4+ Kg3 Bc6 Kh2 Rh4+ Kg1 Re4 Kf2 Rg4 Ke2 Rg1 Kd3 Bf4 Ke2 Rg7 Kd1 Rg2 Ke1".split()

VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}

def material(b):
    w = sum(VAL[p] * len(b.pieces(p, chess.WHITE)) for p in VAL)
    k = sum(VAL[p] * len(b.pieces(p, chess.BLACK)) for p in VAL)
    def pcs(color):
        out = []
        for p, s in ((chess.QUEEN, 'Q'), (chess.ROOK, 'R'), (chess.BISHOP, 'B'), (chess.KNIGHT, 'N')):
            out.append(s * len(b.pieces(p, color)))
        return ''.join(out) + f"+{len(b.pieces(chess.PAWN, color))}p"
    return w, k, pcs(chess.WHITE), pcs(chess.BLACK)

b = chess.Board()
show = {9, 13, 17, 19, 21, 22, 23, 25, 26, 27, 28, 29, 30, 31, 32, 34, 35, 37, 39, 42, 53}
for i, m in enumerate(moves):
    san = b.san(b.parse_san(m))
    b.push_san(m)
    ply = i + 1
    moveno = (ply + 1) // 2
    side = 'W' if ply % 2 == 1 else 'B'
    w, k, pw, pk = material(b)
    if moveno in show or ply == len(moves):
        print(f"after {moveno}{'.' if side=='W' else '...'} {san}: White {pw} ({w})  Black {pk} ({k})  diff(B-W) {k-w:+d}  check={b.is_check()}")
        if (moveno, side) in {(13,'W'), (19,'W'), (22,'W'), (27,'W'), (29,'W'), (30,'W'), (31,'W'), (32,'W')}:
            print(b)
            print(b.fen())
            print()
print("game over:", b.is_game_over(), b.result(claim_draw=True), "repetition:", b.can_claim_threefold_repetition(), "halfmove clock:", b.halfmove_clock)
