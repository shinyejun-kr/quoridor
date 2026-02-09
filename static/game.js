// Quoridor 게임 클라이언트 JavaScript

const API_BASE = window.location.origin;
const FIREBASE_CONFIG = window.__FIREBASE_CONFIG__ || {};
const USE_FIREBASE = !!FIREBASE_CONFIG.useFirebase;

let gameId = null;
let roomCode = null;
let playerId = null;
let playerNum = null;
let numPlayers = 2;
let selectedPawn = false;
let gameState = null;
let canvas, ctx;
let board = {
    tileSize: 60,
    gapSize: 8,
    step: 68,
    sizePx: 0,
    offsetX: 0,
    offsetY: 0
};
let boardSize = 9;
let validMoves = [];
let validWalls = [];
let pollingInterval = null;
let hoveredWall = null;
let wallSelect = {
    active: false,
    anchor: null,
    points: [],
    preview: null
};
let lastTouchTime = 0;

// Firebase는 백엔드(서버리스)에서만 사용하고,
// 프론트는 동일한 /api 엔드포인트만 호출합니다.
// 색상 정의
const colors = {
    player1: '#ff6b6b',
    player2: '#4ecdc4',
    player3: '#ffe66d',
    player4: '#95e1d3',
    grid: '#ddd',
    wall: '#5d4037',
    wallPreview: 'rgba(93, 64, 55, 0.6)',
    wallPreviewInvalid: 'rgba(200, 200, 200, 0.4)',
    wallPlacementArea: 'rgba(139, 195, 74, 0.2)',
    validMove: '#90ee90',
    currentPlayer: '#ffd700'
};

const playerColors = {
    1: colors.player1,
    2: colors.player2,
    3: colors.player3,
    4: colors.player4
};

function createGame() {
    numPlayers = parseInt(document.getElementById('numPlayers').value);
    
    fetch(`${API_BASE}/api/create_game`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ num_players: numPlayers })
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) {
            showStatus(data.error, 'error');
            return;
        }
        
        gameId = data.game_id;
        joinGameAsCreator();
    })
    .catch(err => {
        showStatus('게임 생성 실패: ' + err.message, 'error');
    });
}

function joinGameAsCreator() {
    fetch(`${API_BASE}/api/join_game/${gameId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
    })
    .then(res => res.json())
    .then(data => {
        if (data.error) {
            showStatus(data.error, 'error');
            return;
        }
        
        playerId = data.player_id;
        playerNum = data.player_num;
        numPlayers = data.num_players;

        // gameId는 이미 방 코드 (USE_FIREBASE=true인 백엔드에서 생성)
        roomCode = gameId;
        startGame();
    })
    .catch(err => {
        showStatus('게임 참가 실패: ' + err.message, 'error');
    });
}

function joinGame() {
    const inputCode = document.getElementById('joinGameId').value.trim().toUpperCase();
    if (!inputCode) {
        showStatus('방 코드를 입력하세요', 'error');
        return;
    }
    
    roomCode = inputCode;
    gameId = inputCode; // 방 코드 == gameId
    joinBackendGame(gameId);
}

function joinBackendGame(gameIdToJoin) {
    return fetch(`${API_BASE}/api/join_game/${gameIdToJoin}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
    })
        .then(res => res.json())
        .then(data => {
            if (data.error) {
                showStatus(data.error, 'error');
                return;
            }
            
            playerId = data.player_id;
            playerNum = data.player_num;
            numPlayers = data.num_players;
            
            startGame();
        })
        .catch(err => {
            showStatus('게임 참가 실패: ' + err.message, 'error');
        });
}

function startGame() {
    document.getElementById('gameSetup').style.display = 'none';
    document.getElementById('gameArea').style.display = 'block';
    document.getElementById('currentGameId').textContent = roomCode || gameId;
    
    canvas = document.getElementById('gameCanvas');
    ctx = canvas.getContext('2d');
    
    updateBoardMetrics();
    
    canvas.addEventListener('click', handleClick);
    canvas.addEventListener('mouseleave', () => { hoveredWall = null; drawBoard(); });
    
    canvas.addEventListener('touchstart', handleTouchStart, { passive: false });
    canvas.addEventListener('touchend', handleTouchEnd, { passive: false });
    
    pollingInterval = setInterval(updateGameState, 500);
    updateGameState();
}

function updateGameState() {
    if (!gameId) return;
    
    fetch(`${API_BASE}/api/game_state/${gameId}`)
    .then(res => res.json())
    .then(data => {
        if (data.error) {
            showStatus(data.error, 'error');
            return;
        }
        
        gameState = data;
        updateUI();
        drawBoard();
        
        if (data.game_over) {
            clearInterval(pollingInterval);
        }
    })
    .catch(err => {
        console.error('게임 상태 업데이트 실패:', err);
    });
    
    if (gameState && gameState.current_player == playerNum && !gameState.game_over) {
        updateValidMoves();
        updateValidWalls();
    }
}

function updateValidMoves() {
    fetch(`${API_BASE}/api/valid_moves/${gameId}?player_num=${playerNum}`)
    .then(res => res.json())
    .then(data => {
        validMoves = data.valid_moves || [];
        drawBoard();
    })
    .catch(err => console.error('유효한 이동 조회 실패:', err));
}

function updateValidWalls() {
    fetch(`${API_BASE}/api/valid_walls/${gameId}?player_num=${playerNum}`)
    .then(res => res.json())
    .then(data => {
        validWalls = data.valid_walls || [];
        refreshWallSelection();
        drawBoard();
    })
    .catch(err => console.error('유효한 벽 조회 실패:', err));
}

function updateUI() {
    if (!gameState) return;
    
    const playerList = document.getElementById('playerList');
    playerList.innerHTML = '';
    
    for (let i = 1; i <= numPlayers; i++) {
        const div = document.createElement('div');
        div.className = 'player-info';
        if (gameState.current_player == i) {
            div.classList.add('current');
        }
        div.innerHTML = `
            <span>플레이어 ${i}</span>
            <span style="color: ${playerColors[i]}">●</span>
            ${gameState.current_player == i ? '<span style="margin-left: 10px; color: #ffc107;">← 현재 차례</span>' : ''}
        `;
        playerList.appendChild(div);
    }
    
    const wallsInfo = document.getElementById('wallsInfo');
    wallsInfo.innerHTML = '';
    for (let i = 1; i <= numPlayers; i++) {
        const div = document.createElement('div');
        div.className = 'player-info';
        div.innerHTML = `
            <span>플레이어 ${i}</span>
            <span>${gameState.walls[i] || 0}개</span>
        `;
        wallsInfo.appendChild(div);
    }
    
    const statusEl = document.getElementById('statusMessage');
    if (gameState.game_over) {
        if (gameState.winner == playerNum) {
            statusEl.textContent = '축하합니다! 승리하셨습니다!';
            statusEl.className = 'status-message status-success';
        } else if (gameState.winner) {
            statusEl.textContent = `플레이어 ${gameState.winner} 승리!`;
            statusEl.className = 'status-message status-info';
        }
        statusEl.style.display = 'block';
    } else if (gameState.current_player == playerNum) {
        statusEl.textContent = '당신의 차례입니다!';
        statusEl.className = 'status-message status-info';
        statusEl.style.display = 'block';
    } else {
        statusEl.textContent = `플레이어 ${gameState.current_player}의 차례입니다. 기다려주세요...`;
        statusEl.className = 'status-message status-info';
        statusEl.style.display = 'block';
    }
}

function drawBoard() {
    if (!ctx || !gameState) return;
    
    ctx.fillStyle = '#f8f8f8';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    
    drawTiles();
    
    if (gameState.current_player == playerNum && !gameState.game_over) {
        ctx.strokeStyle = colors.wallPlacementArea;
        ctx.lineWidth = 1;
        ctx.setLineDash([3, 3]);
        
        validWalls.forEach(wall => {
            const { row, col, orientation } = wall;
            if (orientation === 'horizontal') {
                const rect = getHorizontalWallRect(row, col, 2);
                ctx.beginPath();
                ctx.moveTo(rect.x, rect.y + rect.h / 2);
                ctx.lineTo(rect.x + rect.w, rect.y + rect.h / 2);
                ctx.stroke();
            } else {
                const rect = getVerticalWallRect(row, col, 2);
                ctx.beginPath();
                ctx.moveTo(rect.x + rect.w / 2, rect.y);
                ctx.lineTo(rect.x + rect.w / 2, rect.y + rect.h);
                ctx.stroke();
            }
        });
        
        ctx.setLineDash([]);
    }
    
    ctx.fillStyle = colors.wall;
    gameState.wall_positions.forEach(wall => {
        const { row, col, orientation } = wall;
        if (orientation === 'horizontal') {
            const rect = getHorizontalWallRect(row, col, 2);
            ctx.fillRect(rect.x, rect.y, rect.w, rect.h);
        } else {
            const rect = getVerticalWallRect(row, col, 2);
            ctx.fillRect(rect.x, rect.y, rect.w, rect.h);
        }
    });
    
    if (wallSelect.active && wallSelect.anchor) {
        drawDirectionDots();
    }
    
    const previewWall = wallSelect.preview || hoveredWall;
    if (previewWall && gameState.current_player == playerNum && !gameState.game_over) {
        const { row, col, orientation } = previewWall;
        const isValid = validWalls.some(w =>
            w.row === row && w.col === col && w.orientation === orientation
        );
        
        ctx.fillStyle = isValid ? colors.wallPreview : colors.wallPreviewInvalid;
        if (orientation === 'horizontal') {
            const rect = getHorizontalWallRect(row, col, 2);
            ctx.fillRect(rect.x, rect.y, rect.w, rect.h);
        } else {
            const rect = getVerticalWallRect(row, col, 2);
            ctx.fillRect(rect.x, rect.y, rect.w, rect.h);
        }
    }
    
    if (selectedPawn && gameState.current_player == playerNum && !gameState.game_over) {
        ctx.fillStyle = colors.validMove;
        validMoves.forEach(move => {
            const center = getTileCenter(move.row, move.col);
            const x = center.x;
            const y = center.y;
            ctx.beginPath();
            ctx.arc(x, y, Math.max(6, board.tileSize * 0.15), 0, Math.PI * 2);
            ctx.fill();
        });
    }
    
    Object.keys(gameState.positions).forEach(playerKey => {
        const pos = gameState.positions[playerKey];
        const pNum = parseInt(playerKey);
        const center = getTileCenter(pos[0], pos[1]);
        const x = center.x;
        const y = center.y;
        
        ctx.fillStyle = playerColors[pNum];
        ctx.beginPath();
        ctx.arc(x, y, board.tileSize * 0.32, 0, Math.PI * 2);
        ctx.fill();
        
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 3;
        ctx.stroke();
        
        if (gameState.current_player == pNum) {
            ctx.strokeStyle = colors.currentPlayer;
            ctx.lineWidth = 4;
            ctx.beginPath();
            ctx.arc(x, y, board.tileSize * 0.32 + 5, 0, Math.PI * 2);
            ctx.stroke();
        }
    });
}

function updateBoardMetrics() {
    const maxWidth = Math.min(window.innerWidth - 60, 540);
    canvas.width = maxWidth;
    canvas.height = maxWidth;
    
    const gapSize = Math.max(6, Math.floor(maxWidth * 0.015));
    const tileSize = Math.floor((maxWidth - gapSize * (boardSize - 1)) / boardSize);
    const step = tileSize + gapSize;
    const sizePx = tileSize * boardSize + gapSize * (boardSize - 1);
    const offsetX = Math.floor((canvas.width - sizePx) / 2);
    const offsetY = Math.floor((canvas.height - sizePx) / 2);
    
    board = { tileSize, gapSize, step, sizePx, offsetX, offsetY };
}

function drawTiles() {
    ctx.fillStyle = '#efefef';
    for (let row = 0; row < boardSize; row++) {
        for (let col = 0; col < boardSize; col++) {
            const x = board.offsetX + col * board.step;
            const y = board.offsetY + row * board.step;
            ctx.fillRect(x, y, board.tileSize, board.tileSize);
        }
    }
}

function drawDirectionDots() {
    if (!wallSelect.anchor) return;
    
    const dotRadius = Math.max(3, board.gapSize * 0.45);
    
    wallSelect.points.forEach(point => {
        const alpha = point.valid ? 0.45 : 0.15;
        ctx.fillStyle = `rgba(93, 64, 55, ${alpha})`;
        ctx.beginPath();
        ctx.arc(point.x, point.y, dotRadius, 0, Math.PI * 2);
        ctx.fill();
    });
}

function getTileCenter(row, col) {
    const x = board.offsetX + col * board.step + board.tileSize / 2;
    const y = board.offsetY + row * board.step + board.tileSize / 2;
    return { x, y };
}

function getHorizontalWallRect(row, col, length) {
    const segments = Math.max(1, Math.min(2, length || 2));
    return {
        x: board.offsetX + col * board.step,
        y: board.offsetY + row * board.step + board.tileSize,
        w: board.tileSize * segments + board.gapSize * (segments - 1),
        h: board.gapSize
    };
}

function getVerticalWallRect(row, col, length) {
    const segments = Math.max(1, Math.min(2, length || 2));
    return {
        x: board.offsetX + col * board.step + board.tileSize,
        y: board.offsetY + row * board.step,
        w: board.gapSize,
        h: board.tileSize * segments + board.gapSize * (segments - 1)
    };
}

function screenToCell(x, y) {
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    
    const canvasX = (x - rect.left) * scaleX - board.offsetX;
    const canvasY = (y - rect.top) * scaleY - board.offsetY;
    
    if (canvasX < 0 || canvasY < 0 || canvasX > board.sizePx || canvasY > board.sizePx) {
        return null;
    }
    
    const col = Math.floor(canvasX / board.step);
    const row = Math.floor(canvasY / board.step);
    const localX = canvasX - col * board.step;
    const localY = canvasY - row * board.step;
    
    if (row >= 0 && row < boardSize && col >= 0 && col < boardSize
        && localX >= 0 && localX <= board.tileSize
        && localY >= 0 && localY <= board.tileSize) {
        return { row, col };
    }
    return null;
}

function getWallAnchorFromPoint(x, y) {
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    
    const canvasX = (x - rect.left) * scaleX - board.offsetX;
    const canvasY = (y - rect.top) * scaleY - board.offsetY;
    
    if (canvasX < 0 || canvasY < 0 || canvasX > board.sizePx || canvasY > board.sizePx) {
        return null;
    }
    
    const approxCol = Math.round((canvasX - board.tileSize) / board.step);
    const approxRow = Math.round((canvasY - board.tileSize) / board.step);
    
    if (approxRow < 0 || approxRow >= boardSize - 1 || approxCol < 0 || approxCol >= boardSize - 1) {
        return null;
    }
    
    const centerX = approxCol * board.step + board.tileSize;
    const centerY = approxRow * board.step + board.tileSize;
    const dx = canvasX - centerX;
    const dy = canvasY - centerY;
    const dist = Math.hypot(dx, dy);
    const hitRadius = Math.max(16, board.gapSize * 1.6);
    
    if (dist > hitRadius) {
        return null;
    }
    
    return {
        row: approxRow,
        col: approxCol,
        centerX: centerX + board.offsetX,
        centerY: centerY + board.offsetY
    };
}

function handleTouchStart(e) {
    e.preventDefault();
    if (e.touches.length === 0) return;
    if (!gameState || gameState.game_over || gameState.current_player != playerNum) return;
    const touch = e.touches[0];
    lastTouchTime = Date.now();
    handleTap(touch.clientX, touch.clientY);
}

function handleTouchEnd(e) {
    e.preventDefault();
}

function handleClick(e) {
    if (Date.now() - lastTouchTime < 500) return;
    if (!gameState || gameState.game_over || gameState.current_player != playerNum) return;
    handleTap(e.clientX, e.clientY);
}

function handleTap(x, y) {
    if (!gameState || gameState.game_over) return;
    if (gameState.current_player != playerNum) return;
    
    if (wallSelect.active && wallSelect.anchor) {
        if (wallSelect.preview && isPointOnPreviewWall(x, y)) {
            const { row, col, orientation } = wallSelect.preview;
            const stillValid = validWalls.some(w =>
                w.row === row && w.col === col && w.orientation === orientation
            );
            if (stillValid) {
                placeWall(row, col, orientation);
                clearWallPreview();
                return;
            }
        }
        
        const selectedPoint = hitDirectionPoint(x, y);
        if (selectedPoint && selectedPoint.valid) {
            wallSelect.preview = selectedPoint.wall;
            drawBoard();
            return;
        }
        
        clearWallPreview();
        drawBoard();
        return;
    }
    
    const anchor = getWallAnchorFromPoint(x, y);
    if (anchor) {
        wallSelect.active = true;
        wallSelect.anchor = anchor;
        wallSelect.points = buildDirectionPoints(anchor);
        wallSelect.preview = null;
        drawBoard();
        return;
    }
    
    const cell = screenToCell(x, y);
    if (!cell) return;
    
    const myPos = gameState.positions[String(playerNum)];
    const isMyPawn = myPos && myPos[0] === cell.row && myPos[1] === cell.col;
    
    if (isMyPawn) {
        selectedPawn = !selectedPawn;
        if (selectedPawn) {
            updateValidMoves();
        }
        drawBoard();
        return;
    }
    
    if (selectedPawn) {
        const isValid = validMoves.some(move => move.row === cell.row && move.col === cell.col);
        if (isValid) {
            selectedPawn = false;
            movePawn(cell.row, cell.col);
            return;
        }
    }
    
    selectedPawn = false;
    drawBoard();
}

function isPointOnPreviewWall(x, y) {
    if (!wallSelect.preview) return false;
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    const canvasX = (x - rect.left) * scaleX;
    const canvasY = (y - rect.top) * scaleY;
    
    const { row, col, orientation } = wallSelect.preview;
    const rectWall = orientation === 'horizontal'
        ? getHorizontalWallRect(row, col, 2)
        : getVerticalWallRect(row, col, 2);
    
    return canvasX >= rectWall.x && canvasX <= rectWall.x + rectWall.w
        && canvasY >= rectWall.y && canvasY <= rectWall.y + rectWall.h;
}

function clearWallPreview() {
    wallSelect.active = false;
    wallSelect.anchor = null;
    wallSelect.points = [];
    wallSelect.preview = null;
    hoveredWall = null;
}

function buildDirectionPoints(anchor) {
    const step = board.tileSize + board.gapSize;
    const centerX = anchor.centerX;
    const centerY = anchor.centerY;
    
    const candidates = [
        // vertical: up/down (anchor is wall endpoint)
        { dir: 'up', x: centerX, y: centerY - step * 2, wall: { row: anchor.row - 1, col: anchor.col, orientation: 'vertical' } },
        { dir: 'down', x: centerX, y: centerY + step * 2, wall: { row: anchor.row + 1, col: anchor.col, orientation: 'vertical' } },
        // horizontal: left/right (anchor is wall endpoint)
        { dir: 'left', x: centerX - step * 2, y: centerY, wall: { row: anchor.row, col: anchor.col - 1, orientation: 'horizontal' } },
        { dir: 'right', x: centerX + step * 2, y: centerY, wall: { row: anchor.row, col: anchor.col + 1, orientation: 'horizontal' } }
    ];
    
    return candidates.map(point => {
        const inBounds = point.wall.row >= 0 && point.wall.col >= 0
            && point.wall.row < boardSize - 1 && point.wall.col < boardSize - 1;
        const valid = inBounds && validWalls.some(w =>
            w.row === point.wall.row && w.col === point.wall.col && w.orientation === point.wall.orientation
        );
        return { ...point, valid };
    });
}

function hitDirectionPoint(x, y) {
    if (!wallSelect.points.length) return null;
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    const canvasX = (x - rect.left) * scaleX;
    const canvasY = (y - rect.top) * scaleY;
    
    const radius = Math.max(12, board.gapSize * 2.0);
    return wallSelect.points.find(point => {
        const dx = canvasX - point.x;
        const dy = canvasY - point.y;
        return Math.hypot(dx, dy) <= radius;
    }) || null;
}

function refreshWallSelection() {
    if (!wallSelect.active || !wallSelect.anchor) return;
    wallSelect.points = buildDirectionPoints(wallSelect.anchor);
    
    if (wallSelect.preview) {
        const { row, col, orientation } = wallSelect.preview;
        const stillValid = wallSelect.points.some(point =>
            point.wall.row === row && point.wall.col === col
            && point.wall.orientation === orientation && point.valid
        );
        if (!stillValid) {
            wallSelect.preview = null;
        }
    }
}
function movePawn(row, col) {
    fetch(`${API_BASE}/api/move/${gameId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            player_id: playerId,
            player_num: playerNum,
            row: row,
            col: col
        })
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            clearWallPreview();
            setTimeout(updateGameState, 100);
        } else {
            showStatus(data.error || '유효하지 않은 이동입니다', 'error');
        }
    })
    .catch(err => {
        showStatus('이동 실패: ' + err.message, 'error');
    });
}

function placeWall(row, col, orientation) {
    fetch(`${API_BASE}/api/place_wall/${gameId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            player_id: playerId,
            player_num: playerNum,
            row: row,
            col: col,
            orientation: orientation
        })
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            clearWallPreview();
            setTimeout(updateGameState, 100);
        } else {
            showStatus(data.error || '유효하지 않은 벽 배치입니다', 'error');
        }
    })
    .catch(err => {
        showStatus('벽 배치 실패: ' + err.message, 'error');
    });
}


function showStatus(message, type) {
    const statusEl = document.getElementById('statusMessage');
    statusEl.textContent = message;
    statusEl.className = `status-message status-${type}`;
    statusEl.style.display = 'block';
    
    if (type === 'error') {
        setTimeout(() => {
            if (gameState && !gameState.game_over) {
                updateUI();
            } else {
                statusEl.style.display = 'none';
            }
        }, 3000);
    }
}

function copyGameId() {
    const codeToCopy = roomCode || gameId || '';
    navigator.clipboard.writeText(codeToCopy).then(() => {
        showStatus('방 코드가 복사되었습니다!', 'success');
    });
}

window.addEventListener('resize', () => {
    if (canvas) {
        updateBoardMetrics();
        drawBoard();
    }
});

