"""
browser_bridge.py - Chrome拡張機能と通信する軽量ローカルHTTPサーバー

Python標準ライブラリのみ使用。外部依存なし。
拡張機能の content.js がポーリングでコマンドを取得し、
マーカー描画後の座標を POST で返す。
"""

import json
import threading
import time
from http.server import HTTPServer, BaseHTTPRequestHandler


class BridgeState:
    """拡張機能との共有状態"""

    def __init__(self):
        self.lock = threading.Lock()
        # 拡張機能に送るコマンド
        self.current_command = {"action": "idle"}
        # 拡張機能から受け取った座標
        self.last_position = None
        self.position_event = threading.Event()
        # エラー
        self.last_error = None
        self.error_event = threading.Event()
        # 拡張機能の接続状態
        self.extension_connected = False


class BridgeHandler(BaseHTTPRequestHandler):
    """HTTPリクエストハンドラー"""

    state: BridgeState = None  # サーバー起動時にクラス変数として設定

    verbose = False  # デバッグ時にTrueにする

    def log_message(self, format, *args):
        if self.verbose:
            print(f"[BridgeServer] {self.client_address[0]} {format % args}")

    def _set_cors_headers(self):
        """CORS ヘッダーを設定（拡張機能からのアクセスを許可）"""
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, data, status_code=200):
        """JSON レスポンスを返す"""
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self._set_cors_headers()
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def do_OPTIONS(self):
        """CORS プリフライトリクエスト対応"""
        self.send_response(204)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == "/command":
            # 拡張機能がコマンドをポーリング
            with self.state.lock:
                command = self.state.current_command.copy()
                # ポーリングがあったことを記録
                self.state.extension_connected = True
            self._send_json(command)

        elif self.path == "/health":
            # ヘルスチェック
            self._send_json({"status": "ok"})

        elif self.path == "/ping":
            # 接続テスト用
            self._send_json({"status": "pong"})

        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        try:
            data = json.loads(body) if body else {}
        except json.JSONDecodeError:
            self._send_json({"error": "invalid json"}, 400)
            return

        if self.path == "/position":
            # 拡張機能からマーカー座標を受信
            with self.state.lock:
                self.state.last_position = data
            self.state.position_event.set()
            self._send_json({"status": "received"})

        elif self.path == "/error":
            # 拡張機能からエラーを受信
            with self.state.lock:
                self.state.last_error = data.get("error", "unknown error")
            self.state.error_event.set()
            self._send_json({"status": "received"})

        else:
            self._send_json({"error": "not found"}, 404)


class BrowserBridge:
    """
    Chrome拡張機能との通信ブリッジ

    使い方:
        bridge = BrowserBridge()
        bridge.start()
        position = bridge.request_marker(xpath='//*[@id="btn"]')
        bridge.stop()
    """

    def __init__(self, host="127.0.0.1", port=58745):
        self.host = host
        self.port = port
        self.state = BridgeState()
        self.server = None
        self.server_thread = None

    def start(self, verbose=False):
        """サーバーを起動（バックグラウンドスレッド）"""
        BridgeHandler.state = self.state
        BridgeHandler.verbose = verbose
        self.server = HTTPServer((self.host, self.port), BridgeHandler)
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()

    def stop(self):
        """サーバーを停止"""
        if self.server:
            self.server.shutdown()
            self.server = None

    def is_running(self):
        """サーバーが起動中か確認"""
        return self.server is not None

    def request_marker(self, selector, selector_type="xpath", timeout=10.0):
        """
        拡張機能にマーカー描画を依頼し、座標を取得

        Args:
            selector: XPath または CSS セレクタ
            selector_type: "xpath" or "css"
            timeout: タイムアウト秒数

        Returns:
            dict: {"x": int, "y": int, "width": float, "height": float} or None
        """
        command_id = f"cmd_{time.time()}"

        # イベントをリセット
        self.state.position_event.clear()
        self.state.error_event.clear()
        self.state.last_position = None
        self.state.last_error = None

        # コマンドをセット（拡張機能がポーリングで取得）
        with self.state.lock:
            self.state.current_command = {
                "action": "mark",
                "selector": selector,
                "selector_type": selector_type,
                "command_id": command_id,
            }

        # 座標が返ってくるかエラーが返ってくるまで待機
        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.state.position_event.wait(timeout=0.1):
                # コマンドを idle に戻す
                with self.state.lock:
                    self.state.current_command = {"action": "idle"}
                return self.state.last_position

            if self.state.error_event.is_set():
                with self.state.lock:
                    self.state.current_command = {"action": "idle"}
                return None

        # タイムアウト
        with self.state.lock:
            self.state.current_command = {"action": "idle"}
        return None

    def check_element(self, selector, selector_type="xpath", timeout=5.0):
        """
        要素の存在と画面内表示を確認（スクロールもマーカーもなし）

        Returns:
            "visible"    - DOMにあり画面内に表示されている
            "off_screen" - DOMにあるが画面外
            "not_found"  - DOMに存在しない
        """
        command_id = f"chk_{time.time()}"
        self.state.position_event.clear()
        self.state.error_event.clear()
        self.state.last_position = None

        with self.state.lock:
            self.state.current_command = {
                "action": "check",
                "selector": selector,
                "selector_type": selector_type,
                "command_id": command_id,
            }

        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.state.position_event.wait(timeout=0.1):
                with self.state.lock:
                    self.state.current_command = {"action": "idle"}
                pos = self.state.last_position
                if pos["x"] == -1:
                    return "not_found"
                elif pos["x"] == -2:
                    return "off_screen"
                else:
                    return "visible"
            if self.state.error_event.is_set():
                with self.state.lock:
                    self.state.current_command = {"action": "idle"}
                return "not_found"

        with self.state.lock:
            self.state.current_command = {"action": "idle"}
        return "not_found"

    def request_marker_no_scroll(self, selector, selector_type="xpath", timeout=5.0):
        """
        スクロールせずにマーカー描画（要素が画面内にある前提）

        Returns:
            dict: {"x": int, "y": int, ...} or None
        """
        command_id = f"cmd_{time.time()}"
        self.state.position_event.clear()
        self.state.error_event.clear()
        self.state.last_position = None

        with self.state.lock:
            self.state.current_command = {
                "action": "mark_no_scroll",
                "selector": selector,
                "selector_type": selector_type,
                "command_id": command_id,
            }

        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.state.position_event.wait(timeout=0.1):
                with self.state.lock:
                    self.state.current_command = {"action": "idle"}
                return self.state.last_position
            if self.state.error_event.is_set():
                with self.state.lock:
                    self.state.current_command = {"action": "idle"}
                return None

        with self.state.lock:
            self.state.current_command = {"action": "idle"}
        return None

    def request_mark_center(self, timeout=10.0):
        """
        ブラウザ画面中央にマーカーを描画（XPath不要の診断用）

        Returns:
            dict: {"x": int, "y": int} or None
        """
        command_id = f"cmd_{time.time()}"
        self.state.position_event.clear()
        self.state.error_event.clear()
        self.state.last_position = None

        with self.state.lock:
            self.state.current_command = {
                "action": "mark_center",
                "command_id": command_id,
            }

        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.state.position_event.wait(timeout=0.1):
                with self.state.lock:
                    self.state.current_command = {"action": "idle"}
                return self.state.last_position
        with self.state.lock:
            self.state.current_command = {"action": "idle"}
        return None

    def navigate(self, url, wait=2.0):
        """
        ブラウザを指定URLに遷移させる

        Args:
            url: 遷移先URL
            wait: 遷移後の待機秒数
        """
        with self.state.lock:
            self.state.current_command = {
                "action": "navigate",
                "url": url,
            }
        time.sleep(0.5)
        with self.state.lock:
            self.state.current_command = {"action": "idle"}
        # ページ読み込み待ち
        time.sleep(wait)

    def remove_marker(self):
        """マーカーを除去"""
        with self.state.lock:
            self.state.current_command = {"action": "remove_marker"}
        time.sleep(0.5)
        with self.state.lock:
            self.state.current_command = {"action": "idle"}

    def wait_for_extension(self, timeout=10.0):
        """
        拡張機能からのポーリングを待機して接続確認

        Returns:
            bool: 拡張機能が接続済み=True
        """
        self.state.extension_connected = False
        start = time.time()
        while time.time() - start < timeout:
            if self.state.extension_connected:
                return True
            time.sleep(0.3)
        return False
