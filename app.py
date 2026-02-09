"""
Quoridor 웹 게임 서버
Flask를 사용한 백엔드 API 서버
"""

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from quoridor_game import QuoridorGame, Player, WallOrientation
import uuid
from datetime import datetime, timedelta
from typing import Dict
import os
from dotenv import load_dotenv
from firestore_store import FirestoreGameStore

# 1) 기본: 프로젝트 루트의 .env
# 2) 대안: config/firebase.env (사용자가 .env를 만들기 전에도 동작하게)
load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"))
load_dotenv(dotenv_path=os.path.join(os.getcwd(), "config", "firebase.env"))

app = Flask(__name__, static_folder='static', template_folder='templates')
CORS(app)

# 활성 게임 세션 저장
games: Dict[str, Dict] = {}
game_timeout = timedelta(hours=1)

_store: FirestoreGameStore | None = None


def is_firebase_enabled() -> bool:
    raw = os.getenv('USE_FIREBASE', 'false')
    return raw.strip().lower() in ('1', 'true', 'yes', 'on')


def get_store() -> FirestoreGameStore:
    global _store
    if _store is None:
        _store = FirestoreGameStore()
    return _store


def cleanup_old_games():
    """오래된 게임 세션 정리"""
    if is_firebase_enabled():
        return
    current_time = datetime.now()
    expired_games = [
        game_id for game_id, game_data in games.items()
        if current_time - game_data['created_at'] > game_timeout
    ]
    for game_id in expired_games:
        del games[game_id]


@app.route('/')
def index():
    """메인 페이지"""
    firebase_config = {
        'apiKey': os.getenv('FIREBASE_API_KEY', ''),
        'authDomain': os.getenv('FIREBASE_AUTH_DOMAIN', ''),
        'projectId': os.getenv('FIREBASE_PROJECT_ID', ''),
        'storageBucket': os.getenv('FIREBASE_STORAGE_BUCKET', ''),
        'messagingSenderId': os.getenv('FIREBASE_MESSAGING_SENDER_ID', ''),
        'appId': os.getenv('FIREBASE_APP_ID', ''),
        'measurementId': os.getenv('FIREBASE_MEASUREMENT_ID', ''),
        'useFirebase': os.getenv('USE_FIREBASE', 'false').lower() == 'true'
    }
    return render_template('index.html', firebase_config=firebase_config)


@app.route('/api/health', methods=['GET'])
def health():
    """배포 환경/파이어베이스 모드 확인용(민감정보 미포함)."""
    raw = os.getenv('USE_FIREBASE', None)
    computed = is_firebase_enabled()
    return jsonify({
        'ok': True,
        'use_firebase': computed,
        'use_firebase_raw': raw,
        'firebase_project_id': os.getenv('FIREBASE_PROJECT_ID', ''),
        'has_firebase_client_email': bool(os.getenv('FIREBASE_CLIENT_EMAIL', '')),
        'has_firebase_private_key': bool(os.getenv('FIREBASE_PRIVATE_KEY', '')),
        'vercel_env': os.getenv('VERCEL_ENV', ''),
        'vercel_git_commit_sha': os.getenv('VERCEL_GIT_COMMIT_SHA', ''),
    })


@app.route('/api/create_game', methods=['POST'])
def create_game():
    """새 게임 생성"""
    cleanup_old_games()
    
    data = request.json
    num_players = data.get('num_players', 2)
    
    if num_players < 2 or num_players > 4:
        return jsonify({'error': '플레이어 수는 2-4명이어야 합니다'}), 400
    
    if is_firebase_enabled():
        room_code = get_store().create_room(num_players)
        return jsonify({
            'game_id': room_code,
            'room_code': room_code,
            'num_players': num_players
        })
    
    game_id = str(uuid.uuid4())
    game = QuoridorGame(num_players=num_players)
    
    games[game_id] = {
        'game': game,
        'num_players': num_players,
        'players': {},
        'created_at': datetime.now()
    }
    
    return jsonify({
        'game_id': game_id,
        'num_players': num_players
    })


@app.route('/api/join_game/<game_id>', methods=['POST'])
def join_game(game_id):
    """게임 참가"""
    if is_firebase_enabled():
        try:
            joined = get_store().join_room(game_id)
            return jsonify(joined)
        except KeyError:
            return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
        except ValueError:
            return jsonify({'error': '게임이 가득 찼습니다'}), 400
        except PermissionError:
            return jsonify({'error': '권한이 없습니다'}), 403

    if game_id not in games:
        return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
    
    game_data = games[game_id]
    player_id = str(uuid.uuid4())
    
    player_num = len(game_data['players']) + 1
    
    if player_num > game_data['num_players']:
        return jsonify({'error': '게임이 가득 찼습니다'}), 400
    
    game_data['players'][player_id] = {
        'player_num': player_num,
        'joined_at': datetime.now()
    }
    
    return jsonify({
        'player_id': player_id,
        'player_num': player_num,
        'num_players': game_data['num_players']
    })


@app.route('/api/game_state/<game_id>', methods=['GET'])
def get_game_state(game_id):
    """게임 상태 조회"""
    if is_firebase_enabled():
        try:
            state = get_store().get_state(game_id)
        except KeyError:
            return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
        
        return jsonify({
            'positions': state.get('positions', {}),
            'walls': state.get('walls', {}),
            'wall_positions': state.get('wall_positions', []),
            'current_player': state.get('current_player', 1),
            'game_over': state.get('game_over', False),
            'winner': state.get('winner', None),
            'num_players': state.get('num_players', 2)
        })

    if game_id not in games:
        return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
    
    game = games[game_id]['game']
    state = game.get_board_state()
    
    return jsonify({
        'positions': {
            str(k.value): list(v) for k, v in state['positions'].items()
        },
        'walls': {
            str(k.value): v for k, v in state['walls'].items()
        },
        'wall_positions': [
            {'row': row, 'col': col, 'orientation': orientation.value}
            for row, col, orientation in state['wall_positions']
        ],
        'current_player': state['current_player'].value,
        'game_over': state['game_over'],
        'winner': state['winner'].value if state['winner'] else None,
        'num_players': games[game_id]['num_players']
    })


@app.route('/api/move/<game_id>', methods=['POST'])
def move_pawn(game_id):
    """말 이동"""
    if is_firebase_enabled():
        data = request.json
        player_id = data.get('player_id')
        player_num = data.get('player_num')
        row = data.get('row')
        col = data.get('col')
        try:
            ok = get_store().apply_move(game_id, player_id, player_num, row, col)
        except KeyError:
            return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
        except PermissionError:
            return jsonify({'error': '플레이어가 게임에 참가하지 않았습니다'}), 403
        if ok:
            return jsonify({'success': True, 'message': '이동 성공'})
        return jsonify({'success': False, 'error': '유효하지 않은 이동입니다'}), 400

    if game_id not in games:
        return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
    
    data = request.json
    player_id = data.get('player_id')
    player_num = data.get('player_num')
    row = data.get('row')
    col = data.get('col')
    
    if player_id not in games[game_id]['players']:
        return jsonify({'error': '플레이어가 게임에 참가하지 않았습니다'}), 403
    
    game = games[game_id]['game']
    player = Player(player_num)
    
    if game.move_pawn(player, row, col):
        return jsonify({'success': True, 'message': '이동 성공'})
    else:
        return jsonify({'success': False, 'error': '유효하지 않은 이동입니다'}), 400


@app.route('/api/place_wall/<game_id>', methods=['POST'])
def place_wall(game_id):
    """벽 놓기"""
    if is_firebase_enabled():
        data = request.json
        player_id = data.get('player_id')
        player_num = data.get('player_num')
        row = data.get('row')
        col = data.get('col')
        orientation_str = data.get('orientation')
        try:
            ok = get_store().apply_wall(game_id, player_id, player_num, row, col, orientation_str)
        except KeyError:
            return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
        except PermissionError:
            return jsonify({'error': '플레이어가 게임에 참가하지 않았습니다'}), 403
        if ok:
            return jsonify({'success': True, 'message': '벽 배치 성공'})
        return jsonify({'success': False, 'error': '유효하지 않은 벽 배치입니다'}), 400

    if game_id not in games:
        return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
    
    data = request.json
    player_id = data.get('player_id')
    player_num = data.get('player_num')
    row = data.get('row')
    col = data.get('col')
    orientation_str = data.get('orientation')
    
    if player_id not in games[game_id]['players']:
        return jsonify({'error': '플레이어가 게임에 참가하지 않았습니다'}), 403
    
    game = games[game_id]['game']
    player = Player(player_num)
    orientation = WallOrientation(orientation_str)
    
    if game.place_wall(player, row, col, orientation):
        return jsonify({'success': True, 'message': '벽 배치 성공'})
    else:
        return jsonify({'success': False, 'error': '유효하지 않은 벽 배치입니다'}), 400


@app.route('/api/valid_moves/<game_id>', methods=['GET'])
def get_valid_moves(game_id):
    """유효한 이동 위치 조회"""
    if is_firebase_enabled():
        player_num = int(request.args.get('player_num', 1))
        try:
            valid_moves = get_store().valid_moves(game_id, player_num)
        except KeyError:
            return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
        return jsonify({'valid_moves': [{'row': r, 'col': c} for r, c in valid_moves]})

    if game_id not in games:
        return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
    
    data = request.args
    player_num = int(data.get('player_num', 1))
    
    game = games[game_id]['game']
    player = Player(player_num)
    valid_moves = game.get_valid_moves(player)
    
    return jsonify({
        'valid_moves': [{'row': r, 'col': c} for r, c in valid_moves]
    })


@app.route('/api/valid_walls/<game_id>', methods=['GET'])
def get_valid_walls(game_id):
    """유효한 벽 위치 조회"""
    if is_firebase_enabled():
        player_num = int(request.args.get('player_num', 1))
        try:
            valid_walls = get_store().valid_walls(game_id, player_num)
        except KeyError:
            return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
        return jsonify({
            'valid_walls': [{'row': r, 'col': c, 'orientation': o.value} for r, c, o in valid_walls]
        })

    if game_id not in games:
        return jsonify({'error': '게임을 찾을 수 없습니다'}), 404
    
    data = request.args
    player_num = int(data.get('player_num', 1))
    
    game = games[game_id]['game']
    player = Player(player_num)
    valid_walls = game.get_valid_walls(player)
    
    return jsonify({
        'valid_walls': [
            {'row': r, 'col': c, 'orientation': o.value}
            for r, c, o in valid_walls
        ]
    })


if __name__ == '__main__':
    import socket
    
    # 로컬 IP 주소 가져오기
    def get_local_ip():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "localhost"
    
    local_ip = get_local_ip()
    
    print("=" * 50)
    print("Quoridor 게임 서버 시작")
    print("=" * 50)
    print("\n로컬 접속:")
    print("  http://localhost:5000")
    print("\n다른 컴퓨터에서 접속:")
    print(f"  http://{local_ip}:5000")
    print("\n(같은 Wi-Fi 네트워크에 연결되어 있어야 합니다)")
    print("\n종료하려면 Ctrl+C를 누르세요")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)

