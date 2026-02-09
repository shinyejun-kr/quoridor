"""
Quoridor 게임 로직 구현
원본: https://github.com/cryer/AlphaZero_Quoridor
게임 규칙:
- 9x9 보드에서 두 플레이어가 대결
- 각 플레이어는 10개의 벽을 가짐
- 한 턴에 이동하거나 벽을 놓을 수 있음
- 벽은 상대방을 완전히 막을 수 없음 (최소 1개의 경로가 남아야 함)
- 두 말이 인접하면 상대방 말을 뛰어넘을 수 있음
"""

from enum import Enum
from typing import Dict, List, Tuple, Optional, Set, Literal


class Player(Enum):
    """플레이어 구분"""
    PLAYER1 = 1
    PLAYER2 = 2
    PLAYER3 = 3
    PLAYER4 = 4


class WallOrientation(Enum):
    """벽 방향"""
    HORIZONTAL = "horizontal"  # 가로
    VERTICAL = "vertical"      # 세로


class QuoridorGame:
    """Quoridor 게임 로직 클래스"""
    
    def __init__(self, board_size=9, num_players=2):
        self.board_size = board_size
        self.num_players = num_players
        self.current_player = Player.PLAYER1
        
        # 플레이어 위치 (행, 열)
        self.positions = {
            Player.PLAYER1: (board_size - 1, board_size // 2),  # 아래쪽 중앙
            Player.PLAYER2: (0, board_size // 2)                  # 위쪽 중앙
        }
        
        # 각 플레이어의 목표 라인 (row 또는 col)
        # 2인: 서로 반대편 row
        # 3-4인: 좌/우 시작 플레이어는 반대편 col이 목표
        self.goal_lines: Dict[Player, Tuple[Literal["row", "col"], int]] = {
            Player.PLAYER1: ("row", 0),
            Player.PLAYER2: ("row", board_size - 1),
        }
        
        # 각 플레이어의 남은 벽 개수 (표준: 2인=10개, 4인=5개)
        initial_walls = 10 if num_players == 2 else 5
        self.walls = {
            Player.PLAYER1: initial_walls,
            Player.PLAYER2: initial_walls,
        }
        
        # 3-4인 게임 지원
        if num_players >= 3:
            self.positions[Player.PLAYER3] = (board_size // 2, 0)  # 왼쪽 중앙
            self.goal_lines[Player.PLAYER3] = ("col", board_size - 1)  # 오른쪽으로
            self.walls[Player.PLAYER3] = initial_walls
        if num_players >= 4:
            self.positions[Player.PLAYER4] = (board_size // 2, board_size - 1)  # 오른쪽 중앙
            self.goal_lines[Player.PLAYER4] = ("col", 0)  # 왼쪽으로
            self.walls[Player.PLAYER4] = initial_walls
        
        # 벽 위치 저장: {(행, 열, 방향): True}
        # 가로 벽: 행, 열은 왼쪽 위 모서리
        # 세로 벽: 행, 열은 왼쪽 위 모서리
        self.wall_positions: Set[Tuple[int, int, WallOrientation]] = set()
        
        # 게임 종료 여부
        self.game_over = False
        self.winner = None
    
    def get_valid_moves(self, player: Player) -> List[Tuple[int, int]]:
        """플레이어의 유효한 이동 가능한 위치 반환 (Quoridor 규칙 기반)"""
        row, col = self.positions[player]
        valid_moves: Set[Tuple[int, int]] = set()
        
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        
        for dr, dc in directions:
            adj_row, adj_col = row + dr, col + dc
            
            # 보드 범위 체크
            if not (0 <= adj_row < self.board_size and 0 <= adj_col < self.board_size):
                continue
            
            # 현재 위치에서 인접 칸으로 이동이 막혀있으면 불가
            if self._is_blocked(row, col, adj_row, adj_col):
                continue
            
            occupant = self._get_occupant(adj_row, adj_col, player)
            if occupant is None:
                # 인접 칸이 비어있으면 일반 이동
                valid_moves.add((adj_row, adj_col))
                continue
            
            # 인접 칸에 상대 말이 있는 경우: 점프 또는 대각선 이동
            jump_row, jump_col = adj_row + dr, adj_col + dc
            
            # 점프 가능 여부 확인 (상대 뒤가 보드 안 + 벽 없음)
            if (0 <= jump_row < self.board_size and 0 <= jump_col < self.board_size
                and not self._is_blocked(adj_row, adj_col, jump_row, jump_col)
                and not self._is_occupied(jump_row, jump_col, player)):
                valid_moves.add((jump_row, jump_col))
            else:
                # 점프 불가 시 대각선 이동 허용
                if dr != 0:
                    # 상대가 북/남에 있는 경우: 좌/우 대각선
                    for dc_side in (-1, 1):
                        diag_row, diag_col = adj_row, adj_col + dc_side
                        if (0 <= diag_row < self.board_size and 0 <= diag_col < self.board_size
                            and not self._is_blocked(adj_row, adj_col, diag_row, diag_col)
                            and not self._is_occupied(diag_row, diag_col, player)):
                            valid_moves.add((diag_row, diag_col))
                else:
                    # 상대가 동/서에 있는 경우: 상/하 대각선
                    for dr_side in (-1, 1):
                        diag_row, diag_col = adj_row + dr_side, adj_col
                        if (0 <= diag_row < self.board_size and 0 <= diag_col < self.board_size
                            and not self._is_blocked(adj_row, adj_col, diag_row, diag_col)
                            and not self._is_occupied(diag_row, diag_col, player)):
                            valid_moves.add((diag_row, diag_col))
        
        return list(valid_moves)
    
    def _is_occupied(self, row: int, col: int, player: Player) -> bool:
        """해당 칸이 다른 플레이어에게 점유되어 있는지 확인"""
        return self._get_occupant(row, col, player) is not None
    
    def _get_occupant(self, row: int, col: int, player: Player) -> Optional[Player]:
        """해당 칸을 점유 중인 다른 플레이어 반환"""
        for p, pos in self.positions.items():
            if p != player and pos == (row, col):
                return p
        return None
    
    
    def _is_blocked(self, row1: int, col1: int, row2: int, col2: int) -> bool:
        """두 인접 칸 사이가 벽(길이 2)으로 막혀있는지 확인.
        
        벽 좌표는 (row, col, orientation)로 저장하며, row/col은 0..board_size-2 범위.
        - HORIZONTAL at (r,c): (r,c)-(r+1,c)와 (r,c+1)-(r+1,c+1) 사이를 막음
        - VERTICAL at (r,c): (r,c)-(r,c+1)와 (r+1,c)-(r+1,c+1) 사이를 막음
        """
        # 인접 칸만 허용
        if abs(row1 - row2) + abs(col1 - col2) != 1:
            return False
        
        # 세로 이동(상하): 가로 벽이 막는다
        if col1 == col2:
            r_edge = min(row1, row2)  # r_edge와 r_edge+1 사이를 통과
            c = col1
            # 가로 벽은 좌측 상단 col 기준으로 길이 2이므로 c 또는 c-1 위치가 해당 edge를 막을 수 있음
            if (r_edge, c, WallOrientation.HORIZONTAL) in self.wall_positions:
                return True
            if c > 0 and (r_edge, c - 1, WallOrientation.HORIZONTAL) in self.wall_positions:
                return True
            return False
        
        # 가로 이동(좌우): 세로 벽이 막는다
        c_edge = min(col1, col2)  # c_edge와 c_edge+1 사이를 통과
        r = row1
        if (r, c_edge, WallOrientation.VERTICAL) in self.wall_positions:
            return True
        if r > 0 and (r - 1, c_edge, WallOrientation.VERTICAL) in self.wall_positions:
            return True
        return False
    
    
    def get_valid_walls(self, player: Player) -> List[Tuple]:
        """플레이어가 놓을 수 있는 유효한 벽 위치 반환"""
        if self.walls[player] == 0:
            return []
        
        valid_walls = []
        
        # 가로 벽
        for row in range(self.board_size - 1):
            for col in range(self.board_size - 1):
                wall = (row, col, WallOrientation.HORIZONTAL)
                if wall not in self.wall_positions:
                    # 겹치는 벽 체크
                    if not self._walls_overlap(wall):
                        # 벽을 놓았을 때 모든 플레이어의 경로가 존재하는지 확인
                        if self._has_path_to_goal(wall):
                            valid_walls.append(wall)
        
        # 세로 벽
        for row in range(self.board_size - 1):
            for col in range(self.board_size - 1):
                wall = (row, col, WallOrientation.VERTICAL)
                if wall not in self.wall_positions:
                    if not self._walls_overlap(wall):
                        if self._has_path_to_goal(wall):
                            valid_walls.append(wall)
        
        return valid_walls
    
    def _walls_overlap(self, wall: Tuple) -> bool:
        """벽이 겹치는지 확인 (원본 저장소의 _validate_horizontal/_validate_vertical 로직 참고)
        
        원본 저장소 방식:
        - 가로 벽: 같은 행의 인접한 열(col-1, col+1)에 가로 벽이 있으면 겹침
        - 세로 벽: 같은 열의 인접한 행(row-1, row+1)에 세로 벽이 있으면 겹침
        - 가로/세로 벽이 교차하는 경우도 겹침으로 처리
        """
        row, col, orientation = wall
        
        if orientation == WallOrientation.HORIZONTAL:
            # 가로 벽: 원본 _validate_horizontal 로직
            # 같은 행의 인접한 열에 가로 벽이 있으면 겹침
            if col != 0:
                if (row, col - 1, WallOrientation.HORIZONTAL) in self.wall_positions:
                    return True
            
            if col != self.board_size - 2:
                if (row, col + 1, WallOrientation.HORIZONTAL) in self.wall_positions:
                    return True
            
            # 가로/세로 교차(+) 금지: 같은 (row,col)에 세로 벽이 있으면 교차
            if (row, col, WallOrientation.VERTICAL) in self.wall_positions:
                return True
        else:
            # 세로 벽: 원본 _validate_vertical 로직
            # 같은 열의 인접한 행에 세로 벽이 있으면 겹침
            if row != 0:
                if (row - 1, col, WallOrientation.VERTICAL) in self.wall_positions:
                    return True
            
            if row != self.board_size - 2:
                if (row + 1, col, WallOrientation.VERTICAL) in self.wall_positions:
                    return True
            
            # 가로/세로 교차(+) 금지: 같은 (row,col)에 가로 벽이 있으면 교차
            if (row, col, WallOrientation.HORIZONTAL) in self.wall_positions:
                return True
        
        return False
    
    def _has_path_to_goal(self, test_wall: Tuple) -> bool:
        """벽을 놓았을 때 모든 플레이어가 목표에 도달할 수 있는지 확인 (BFS)
        
        원본 저장소 규칙: 
        (벽은 상대방을 완전히 막을 수 없고, 최소 1개의 출구를 남겨야 함)
        
        원본 저장소의 _blocks_path와 _bfs_to_goal 로직을 참고하여 구현
        - 벽을 임시로 추가
        - 각 플레이어에 대해 get_valid_moves를 사용하여 BFS 수행
        - 목표 행에 도달할 수 있으면 OK
        """
        # 임시로 벽 추가
        self.wall_positions.add(test_wall)
        
        try:
            # 모든 플레이어가 경로가 있는지 확인
            for check_player in self.positions.keys():
                start_pos = self.positions[check_player]
                goal_axis, goal_value = self.goal_lines[check_player]
                
                # BFS로 경로 찾기 - 원본처럼 get_valid_moves를 사용
                queue = [start_pos]
                visited = {start_pos}
                found_path = False
                
                max_iterations = self.board_size * self.board_size * 4
                iterations = 0
                
                while queue and iterations < max_iterations:
                    iterations += 1
                    current_pos = queue.pop(0)
                    row, col = current_pos
                    
                    # 목표 라인 도달 여부 확인
                    if (goal_axis == "row" and row == goal_value) or (goal_axis == "col" and col == goal_value):
                        found_path = True
                        break
                    
                    # 현재 위치에서 유효한 이동 가져오기 (원본 방식)
                    # 이렇게 하면 상대방 말을 뛰어넘는 경우도 정확히 처리됨
                    valid_moves = self._get_valid_moves_for_path_check(check_player, current_pos)
                    
                    for new_row, new_col in valid_moves:
                        new_pos = (new_row, new_col)
                        
                        # 이미 방문한 곳 체크
                        if new_pos in visited:
                            continue
                        
                        queue.append(new_pos)
                        visited.add(new_pos)
                
                if not found_path:
                    # 한 플레이어라도 경로가 없으면 벽을 놓을 수 없음
                    return False
            
            return True
        finally:
            # 벽 제거
            self.wall_positions.discard(test_wall)
    
    def _get_valid_moves_for_path_check(self, player: Player, position: Tuple[int, int]) -> List[Tuple[int, int]]:
        """경로 검증을 위한 유효한 이동 위치 반환 (원본 _valid_pawn_actions 방식)
        
        경로 검증에서는 다른 플레이어의 말은 무시 (말은 움직일 수 있으므로)
        벽만 고려하여 이동 가능한 위치를 계산
        """
        row, col = position
        valid_moves = []
        
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            new_row, new_col = row + dr, col + dc
            
            if not (0 <= new_row < self.board_size and 0 <= new_col < self.board_size):
                continue
            
            if self._is_blocked(row, col, new_row, new_col):
                continue
            
            valid_moves.append((new_row, new_col))
        
        return valid_moves
    
    def move_pawn(self, player: Player, new_row: int, new_col: int) -> bool:
        """말 이동"""
        if self.game_over:
            return False
        
        if player != self.current_player:
            return False
        
        valid_moves = self.get_valid_moves(player)
        if (new_row, new_col) not in valid_moves:
            return False
        
        self.positions[player] = (new_row, new_col)
        
        # 승리 체크
        axis, value = self.goal_lines[player]
        if (axis == "row" and new_row == value) or (axis == "col" and new_col == value):
            self.game_over = True
            self.winner = player
            return True
        
        # 턴 변경
        self._next_player()
        return True
    
    def _next_player(self):
        """다음 플레이어로 턴 변경"""
        current_value = self.current_player.value
        next_value = (current_value % self.num_players) + 1
        self.current_player = Player(next_value)
    
    def place_wall(self, player: Player, row: int, col: int, orientation: WallOrientation) -> bool:
        """벽 놓기
        
        원본 저장소 규칙 준수:
        - 벽은 상대방을 완전히 막을 수 없음
        - 최소 1개의 출구를 남겨야 함
        """
        if self.game_over:
            return False
        
        if player != self.current_player:
            return False
        
        if self.walls[player] == 0:
            return False
        
        # 보드 범위 체크 (벽 좌표는 0..board_size-2)
        if not (0 <= row < self.board_size - 1 and 0 <= col < self.board_size - 1):
            return False
        
        wall = (row, col, orientation)
        
        # 벽이 이미 존재하는지 확인
        if wall in self.wall_positions:
            return False
        
        # 벽이 겹치는지 확인
        if self._walls_overlap(wall):
            return False
        
        # 모든 플레이어가 경로를 가지는지 확인 (가장 중요!)
        if not self._has_path_to_goal(wall):
            return False
        
        # 모든 조건을 만족하면 벽 배치
        self.wall_positions.add(wall)
        self.walls[player] -= 1
        
        # 턴 변경
        self._next_player()
        return True
    
    def get_board_state(self) -> dict:
        """현재 게임 상태 반환"""
        return {
            'positions': self.positions.copy(),
            'walls': self.walls.copy(),
            'wall_positions': self.wall_positions.copy(),
            'current_player': self.current_player,
            'game_over': self.game_over,
            'winner': self.winner
        }

