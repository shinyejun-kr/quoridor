from __future__ import annotations

import os
import random
import string
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore

from quoridor_game import Player, QuoridorGame, WallOrientation


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_private_key(raw: str) -> str:
    # Vercel env vars usually store newlines as \n
    return raw.replace("\\n", "\n")


def init_firestore() -> firestore.Client:
    """Initialize Firebase Admin and return Firestore client.

    Supported credential sources:
    1) GOOGLE_APPLICATION_CREDENTIALS points to a service account json file
    2) FIREBASE_PROJECT_ID + FIREBASE_CLIENT_EMAIL + FIREBASE_PRIVATE_KEY env vars
    """
    if not firebase_admin._apps:
        gac = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if gac and os.path.exists(gac):
            cred = credentials.Certificate(gac)
            firebase_admin.initialize_app(cred)
        else:
            project_id = os.getenv("FIREBASE_PROJECT_ID", "")
            client_email = os.getenv("FIREBASE_CLIENT_EMAIL", "")
            private_key = os.getenv("FIREBASE_PRIVATE_KEY", "")
            if not (project_id and client_email and private_key):
                raise RuntimeError(
                    "Firebase Admin credentials missing. "
                    "Set GOOGLE_APPLICATION_CREDENTIALS or (FIREBASE_PROJECT_ID, FIREBASE_CLIENT_EMAIL, FIREBASE_PRIVATE_KEY)."
                )
            cred_dict = {
                "type": "service_account",
                "project_id": project_id,
                "client_email": client_email,
                "private_key": _normalize_private_key(private_key),
                "token_uri": "https://oauth2.googleapis.com/token",
            }
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
    return firestore.client()


def generate_room_code(length: int = 6) -> str:
    chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(random.choice(chars) for _ in range(length))


def game_to_dict(game: QuoridorGame, num_players: int) -> Dict[str, Any]:
    state = game.get_board_state()
    return {
        "num_players": num_players,
        "positions": {str(p.value): [r, c] for p, (r, c) in state["positions"].items()},
        "walls": {str(p.value): state["walls"][p] for p in state["walls"].keys()},
        "wall_positions": [
            {"row": r, "col": c, "orientation": o.value} for (r, c, o) in state["wall_positions"]
        ],
        "current_player": state["current_player"].value,
        "game_over": bool(state["game_over"]),
        "winner": state["winner"].value if state["winner"] else None,
        "updated_at": _now_iso(),
    }


def dict_to_game(doc: Dict[str, Any]) -> Tuple[QuoridorGame, int]:
    num_players = int(doc.get("num_players", 2))
    game = QuoridorGame(num_players=num_players)

    # positions
    positions = doc.get("positions", {})
    for k, v in positions.items():
        p = Player(int(k))
        game.positions[p] = (int(v[0]), int(v[1]))

    # walls remaining
    walls = doc.get("walls", {})
    for k, v in walls.items():
        p = Player(int(k))
        game.walls[p] = int(v)

    # wall placements
    game.wall_positions.clear()
    for w in doc.get("wall_positions", []):
        game.wall_positions.add(
            (int(w["row"]), int(w["col"]), WallOrientation(str(w["orientation"])))
        )

    # turn / end state
    game.current_player = Player(int(doc.get("current_player", 1)))
    game.game_over = bool(doc.get("game_over", False))
    winner = doc.get("winner", None)
    game.winner = Player(int(winner)) if winner is not None else None

    return game, num_players


class FirestoreGameStore:
    def __init__(self):
        self.db = init_firestore()

    def _room_ref(self, room_code: str):
        return self.db.collection("rooms").document(room_code)

    def create_room(self, num_players: int) -> str:
        for _ in range(20):
            code = generate_room_code()
            ref = self._room_ref(code)
            if ref.get().exists:
                continue
            game = QuoridorGame(num_players=num_players)
            ref.set(
                {
                    "room_code": code,
                    "created_at": _now_iso(),
                    "players": {},  # player_id -> {player_num, joined_at}
                    "state": game_to_dict(game, num_players),
                }
            )
            return code
        raise RuntimeError("Failed to generate unique room code")

    def room_exists(self, room_code: str) -> bool:
        return self._room_ref(room_code).get().exists

    def join_room(self, room_code: str) -> Dict[str, Any]:
        ref = self._room_ref(room_code)
        snap = ref.get()
        if not snap.exists:
            raise KeyError("room_not_found")

        data = snap.to_dict() or {}
        num_players = int(data.get("state", {}).get("num_players", 2))
        players: Dict[str, Any] = data.get("players", {}) or {}

        if len(players) >= num_players:
            raise ValueError("room_full")

        # Generate player_id here (server-authoritative)
        player_id = "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(16))
        player_num = len(players) + 1

        players[player_id] = {"player_num": player_num, "joined_at": _now_iso()}
        ref.update({"players": players})

        return {"player_id": player_id, "player_num": player_num, "num_players": num_players}

    def get_state(self, room_code: str) -> Dict[str, Any]:
        snap = self._room_ref(room_code).get()
        if not snap.exists:
            raise KeyError("room_not_found")
        data = snap.to_dict() or {}
        return data.get("state", {}) or {}

    def _assert_player(self, room_data: Dict[str, Any], player_id: str, player_num: int) -> None:
        players = room_data.get("players", {}) or {}
        if player_id not in players:
            raise PermissionError("not_in_room")
        if int(players[player_id].get("player_num", -1)) != int(player_num):
            raise PermissionError("player_mismatch")

    def apply_move(self, room_code: str, player_id: str, player_num: int, row: int, col: int) -> bool:
        ref = self._room_ref(room_code)
        snap = ref.get()
        if not snap.exists:
            raise KeyError("room_not_found")
        data = snap.to_dict() or {}
        self._assert_player(data, player_id, player_num)

        state = data.get("state", {}) or {}
        game, num_players = dict_to_game(state)
        ok = game.move_pawn(Player(int(player_num)), int(row), int(col))
        if not ok:
            return False
        ref.update({"state": game_to_dict(game, num_players)})
        return True

    def apply_wall(self, room_code: str, player_id: str, player_num: int, row: int, col: int, orientation: str) -> bool:
        ref = self._room_ref(room_code)
        snap = ref.get()
        if not snap.exists:
            raise KeyError("room_not_found")
        data = snap.to_dict() or {}
        self._assert_player(data, player_id, player_num)

        state = data.get("state", {}) or {}
        game, num_players = dict_to_game(state)
        ok = game.place_wall(
            Player(int(player_num)), int(row), int(col), WallOrientation(str(orientation))
        )
        if not ok:
            return False
        ref.update({"state": game_to_dict(game, num_players)})
        return True

    def valid_moves(self, room_code: str, player_num: int) -> Any:
        state = self.get_state(room_code)
        game, _ = dict_to_game(state)
        return game.get_valid_moves(Player(int(player_num)))

    def valid_walls(self, room_code: str, player_num: int) -> Any:
        state = self.get_state(room_code)
        game, _ = dict_to_game(state)
        return game.get_valid_walls(Player(int(player_num)))


