import chess
from typing import List, Optional

PIECE_NAMES = {
    chess.PAWN: "Pawn",
    chess.KNIGHT: "Knight",
    chess.BISHOP: "Bishop",
    chess.ROOK: "Rook",
    chess.QUEEN: "Queen",
    chess.KING: "King"
}

class OpportunityAnalyzer:
    """
    Analyzes missed tactical/material opportunities by comparing the played move
    against the engine's recommended best move in the position before the move.
    """

    @classmethod
    def analyze_missed_opportunity(
        cls,
        board_before: chess.Board,
        played_move: chess.Move,
        best_move_uci: Optional[str],
        best_move_san: Optional[str],
        player_swing_cp: float
    ) -> List[str]:
        drivers: List[str] = []

        # Only evaluate missed opportunities if there was a negative evaluation drop (swing <= -30 cp)
        if player_swing_cp > -30 or not best_move_uci or best_move_uci == "(none)":
            return drivers

        try:
            best_move = chess.Move.from_uci(best_move_uci)
        except Exception:
            return drivers

        if played_move == best_move or not board_before.is_legal(best_move):
            return drivers

        color = board_before.turn
        enemy_color = not color
        best_san = best_move_san or board_before.san(best_move)

        # 1. Check if best_move was a material capture
        captured_piece = board_before.piece_at(best_move.to_square)
        if captured_piece and captured_piece.color == enemy_color:
            target_sq_name = chess.square_name(best_move.to_square)
            piece_name = PIECE_NAMES.get(captured_piece.piece_type, "piece")

            # Check if the captured piece was hanging / undefended
            defenders = board_before.attackers(enemy_color, best_move.to_square)
            if len(defenders) == 0:
                drivers.append(
                    f"Missed Opportunity: Failed to capture hanging {piece_name} on {target_sq_name} ({best_san})"
                )
            else:
                drivers.append(
                    f"Missed Material Win: Engine recommended {best_san} (capturing {piece_name} on {target_sq_name})"
                )

        # 2. Check if best_move delivers checkmate or check
        elif not board_before.is_capture(best_move):
            board_temp = board_before.copy()
            board_temp.push(best_move)

            if board_temp.is_checkmate():
                drivers.append(f"Missed Checkmate: Failed to play mating move {best_san}")
            elif board_temp.is_check():
                drivers.append(f"Missed Tactical Check: Engine recommended {best_san}")

        # 3. Check if played_move hung a piece (moved to an undefended square attacked by enemy)
        board_played = board_before.copy()
        board_played.push(played_move)
        
        moved_piece = board_played.piece_at(played_move.to_square)
        if moved_piece and moved_piece.color == color and moved_piece.piece_type != chess.PAWN:
            enemy_attackers = board_played.attackers(enemy_color, played_move.to_square)
            friendly_defenders = board_played.attackers(color, played_move.to_square)
            if len(enemy_attackers) > 0 and len(friendly_defenders) == 0:
                sq_name = chess.square_name(played_move.to_square)
                piece_name = PIECE_NAMES.get(moved_piece.piece_type, "Piece")
                drivers.append(f"Hanging Piece Left Exposed: Played {played_move_san_str(board_before, played_move)} leaving {piece_name} undefended on {sq_name}")

        # 4. Check if played_move failed to save a piece that was attacked in board_before
        for sq in board_before.pieces(chess.PAWN, color) | board_before.pieces(chess.KNIGHT, color) | board_before.pieces(chess.BISHOP, color) | board_before.pieces(chess.ROOK, color) | board_before.pieces(chess.QUEEN, color):
            if sq != played_move.from_square:
                # Was this piece attacked in board_before and taken or left hanging in board_played?
                atk_before = board_before.attackers(enemy_color, sq)
                def_before = board_before.attackers(color, sq)
                if len(atk_before) > len(def_before):
                    piece_at_sq = board_before.piece_at(sq)
                    if piece_at_sq and piece_at_sq.piece_type != chess.PAWN:
                        piece_name = PIECE_NAMES.get(piece_at_sq.piece_type, "piece")
                        sq_name = chess.square_name(sq)
                        drivers.append(f"Missed Defense: Left attacked {piece_name} on {sq_name} vulnerable ({best_san} recommended)")
                        break

        # 5. Generic fallback for significant swing if no specific pattern matched
        if not drivers and player_swing_cp <= -100:
            drivers.append(f"Missed Tactical Opportunity: Engine recommended {best_san}")

        return drivers

def played_move_san_str(board: chess.Board, move: chess.Move) -> str:
    try:
        return board.san(move)
    except Exception:
        return move.uci()
