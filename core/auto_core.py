"""
auto_core.py - 自動化の基本機能群（Wider）

すべての操作を直感的に呼び出せるクラスとして提供する。
PyAutoGUI + Chrome拡張機能連携による
「XPathの正確さ」と「物理操作の回避力」の両立を実現。

低スペックPC向けの最適化:
  - opencv-python による高速画像マッチング
  - リトライ間隔の調整
  - クリップボード経由の日本語入力
"""

import ctypes
import ctypes.wintypes
import math
import os
import sys
import time
import random

import pyautogui
import pyperclip

from core.browser_bridge import BrowserBridge


# --- Windows API でウィンドウを前面に持ってくる ---

_user32 = ctypes.windll.user32
_WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)


def _find_window(partial_title):
    """タイトルに部分一致するウィンドウのハンドルを返す"""
    found = []

    def callback(hwnd, _):
        if _user32.IsWindowVisible(hwnd):
            length = _user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                _user32.GetWindowTextW(hwnd, buf, length + 1)
                if partial_title.lower() in buf.value.lower():
                    found.append(hwnd)
        return True

    _user32.EnumWindows(_WNDENUMPROC(callback), 0)
    return found[0] if found else None


def activate_window(partial_title="chrome"):
    """指定タイトルのウィンドウを最大化状態を維持したまま前面にフォーカスする"""
    hwnd = _find_window(partial_title)
    if hwnd is None:
        return False
    # 最小化されている場合のみ復元（最大化はそのまま維持）
    if _user32.IsIconic(hwnd):  # IsIconic = 最小化されているか
        _user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    _user32.SetForegroundWindow(hwnd)
    return True

# PyAutoGUI の安全設定
pyautogui.FAILSAFE = True  # 画面左上にマウスを持っていくと緊急停止
pyautogui.PAUSE = 0.05  # 各操作間の最小待機（低スペック対策）


class Wider:
    """
    ハイブリッドWeb自動化コントローラー

    使い方:
        wd = Wider()
        wd.click_xpath('//*[@id="login"]')
        wd.type_text("hello")
        wd.random_sleep(1.0, 2.5)
    """

    def __init__(self, bridge_port=58745, marker_timeout=10.0, check_connection=True):
        """
        Args:
            bridge_port: ローカルサーバーのポート番号
            marker_timeout: マーカー描画のデフォルトタイムアウト(秒)
            check_connection: 起動時に拡張機能との接続を確認するか
        """
        self.bridge = BrowserBridge(port=bridge_port)
        self.marker_timeout = marker_timeout
        self.bridge.start()
        print(f"[Wider] Server started on 127.0.0.1:{bridge_port}")

        if check_connection:
            print("[Wider] Waiting for Chrome extension to connect...")
            print("[Wider] (Chrome extension loaded? Target page open?)")
            if self.bridge.wait_for_extension(timeout=15.0):
                print("[Wider] Chrome extension connected!")
            else:
                print("[Wider] WARNING: Chrome extension not detected.")
                print("[Wider]   1. Chrome -> chrome://extensions/ -> Developer mode ON")
                print("[Wider]   2. Load unpacked -> select chrome_extension folder")
                print("[Wider]   3. Open target page and reload (F5)")
                print("[Wider] Continuing anyway...")

    def close(self):
        """リソースを解放"""
        self.bridge.stop()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    # =========================================================
    #  Web連携（Chrome拡張経由）
    # =========================================================

    def focus_browser(self):
        """
        Chromeブラウザウィンドウを前面にフォーカスする

        Returns:
            bool: フォーカス成功=True
        """
        if activate_window("chrome"):
            time.sleep(0.3)
            return True
        print("[Wider] WARNING: Chrome window not found.")
        return False

    def navigate(self, url, wait=3.0):
        """
        アドレスバーにURLを物理入力して遷移する（人間と同じ動作）

        1. Chromeを前面にフォーカス
        2. Ctrl+L でアドレスバー選択
        3. URLをペースト
        4. Enterで遷移
        5. 拡張機能の再接続を待機

        Args:
            url: 遷移先URL
            wait: ページ読み込み待機秒数
        """
        print(f"[Wider] Navigating to {url}")

        # Chromeを前面に持ってくる
        self.focus_browser()
        self.random_sleep(0.3, 0.6)

        # アドレスバーにフォーカス
        pyautogui.hotkey("ctrl", "l")
        self.random_sleep(0.3, 0.6)

        # URLをペースト（人間もURLはコピペする）
        pyperclip.copy(url)
        pyautogui.hotkey("ctrl", "v")
        self.random_sleep(0.2, 0.4)

        # Enterで遷移
        pyautogui.press("enter")

        # ページ読み込み待ち
        time.sleep(wait)

        # content.js が再注入される → 再接続を待つ
        print("[Wider] Waiting for extension reconnect...")
        if self.bridge.wait_for_extension(timeout=10.0):
            print("[Wider] Extension reconnected.")
        else:
            print("[Wider] WARNING: Extension did not reconnect after navigation.")

    def click_xpath(self, xpath, timeout=None):
        """
        XPath で指定した要素を物理クリック

        1. 拡張機能にXPathを送信
        2. マーカーが描画されるのを待機
        3. マーカーの座標に PyAutoGUI で物理クリック
        4. マーカーを除去

        Args:
            xpath: クリック対象のXPath
            timeout: タイムアウト秒数（None=デフォルト値使用）

        Returns:
            bool: クリック成功=True
        """
        return self._click_selector(xpath, "xpath", timeout)

    def click_css(self, css_selector, timeout=None):
        """
        CSSセレクタで指定した要素を物理クリック

        Args:
            css_selector: クリック対象のCSSセレクタ
            timeout: タイムアウト秒数

        Returns:
            bool: クリック成功=True
        """
        return self._click_selector(css_selector, "css", timeout)

    def _click_selector(self, selector, selector_type, timeout=None):
        """セレクタによるクリックの共通処理"""
        if timeout is None:
            timeout = self.marker_timeout

        # Chromeを前面に
        self.focus_browser()

        position = self.bridge.request_marker(selector, selector_type, timeout)

        if position is None:
            print(f"[ERROR] Element not found: [{selector_type}] {selector}")
            return False

        screen_x = position["x"]
        screen_y = position["y"]
        print(f"[Wider] Click target: ({screen_x}, {screen_y})")

        # 人間らしい微小なブレ
        target_x = screen_x + random.randint(-2, 2)
        target_y = screen_y + random.randint(-2, 2)

        # 自然なカーブでマウスを移動してクリック
        self._human_move(target_x, target_y)
        time.sleep(random.uniform(0.03, 0.1))
        pyautogui.click()

        self.bridge.remove_marker()
        return True

    def _human_move(self, target_x, target_y):
        """
        人間らしいマウス移動（ベジェ曲線 + 速度の緩急）

        直線ではなく、少し弧を描きながら移動し、
        最初は加速、到着前に減速する。
        """
        start_x, start_y = pyautogui.position()
        dist = math.hypot(target_x - start_x, target_y - start_y)

        if dist < 5:
            # 近すぎる場合はそのまま移動
            pyautogui.moveTo(target_x, target_y, duration=0.05)
            return

        # 移動距離に応じた所要時間（遠いほど長いが比例ではない）
        duration = random.uniform(0.3, 0.6) + dist / 3000

        # ベジェ曲線の制御点（ランダムな膨らみ）
        # 移動距離の10-25%分だけ横にずれる
        bulge = dist * random.uniform(0.1, 0.25) * random.choice([-1, 1])
        mid_x = (start_x + target_x) / 2
        mid_y = (start_y + target_y) / 2
        # 移動方向に垂直な方向へ膨らませる
        dx = target_x - start_x
        dy = target_y - start_y
        if dist > 0:
            perp_x = -dy / dist * bulge
            perp_y = dx / dist * bulge
        else:
            perp_x = perp_y = 0
        ctrl_x = mid_x + perp_x
        ctrl_y = mid_y + perp_y

        # ステップ数（距離に応じて調整、低スペック対策で上限あり）
        steps = max(15, min(int(dist / 8), 60))

        points = []
        for i in range(steps + 1):
            t = i / steps
            # ease-in-out（最初加速、最後減速）
            t_ease = t * t * (3 - 2 * t)
            # 2次ベジェ曲線
            x = (1 - t_ease) ** 2 * start_x + 2 * (1 - t_ease) * t_ease * ctrl_x + t_ease ** 2 * target_x
            y = (1 - t_ease) ** 2 * start_y + 2 * (1 - t_ease) * t_ease * ctrl_y + t_ease ** 2 * target_y
            # 微小なブレ（到着付近では減らす）
            tremor = max(0, 1.5 * (1 - t))
            x += random.gauss(0, tremor)
            y += random.gauss(0, tremor)
            points.append((x, y))

        # 各ステップを時間配分して移動
        step_time = duration / steps
        for x, y in points:
            pyautogui.moveTo(int(x), int(y), _pause=False)
            time.sleep(step_time)

    # =========================================================
    #  画像認識（低スペックチューニング済）
    # =========================================================

    def click_image(self, image_path, confidence=0.8, timeout=10, region=None):
        """
        画面から画像を探してクリック（見つかるまでリトライ）

        Args:
            image_path: 検索する画像のパス
            confidence: マッチング精度 (0.0-1.0)。opencv-python 必須。
            timeout: 最大待機秒数
            region: 検索範囲 (left, top, width, height)。None=全画面。

        Returns:
            bool: クリック成功=True
        """
        location = self._find_image(image_path, confidence, timeout, region)
        if location is None:
            print(f"[ERROR] 画像が見つかりません: {image_path}")
            return False

        center = pyautogui.center(location)
        target_x = center.x + random.randint(-2, 2)
        target_y = center.y + random.randint(-2, 2)

        self._human_move(target_x, target_y)
        time.sleep(random.uniform(0.03, 0.1))
        pyautogui.click()

        return True

    def wait_for_image(self, image_path, timeout=10, confidence=0.8, region=None):
        """
        特定の画像が出現するまで待機

        Args:
            image_path: 待機する画像のパス
            timeout: 最大待機秒数
            confidence: マッチング精度
            region: 検索範囲

        Returns:
            bool: 画像が見つかった=True
        """
        return self._find_image(image_path, confidence, timeout, region) is not None

    def is_image_exists(self, image_path, confidence=0.8, region=None):
        """
        画像が現在画面に存在するかチェック（即時判定）

        Args:
            image_path: 検索する画像のパス
            confidence: マッチング精度
            region: 検索範囲

        Returns:
            bool: 存在する=True
        """
        try:
            location = pyautogui.locateOnScreen(
                image_path, confidence=confidence, region=region
            )
            return location is not None
        except pyautogui.ImageNotFoundException:
            return False

    def _find_image(self, image_path, confidence, timeout, region):
        """画像検索のリトライ処理（共通）"""
        if not os.path.exists(image_path):
            print(f"[ERROR] 画像ファイルが存在しません: {image_path}")
            return None

        start_time = time.time()
        retry_interval = 0.5  # 低スペック対策: リトライ間隔を適度に空ける

        while time.time() - start_time < timeout:
            try:
                location = pyautogui.locateOnScreen(
                    image_path, confidence=confidence, region=region
                )
                if location is not None:
                    return location
            except pyautogui.ImageNotFoundException:
                pass

            time.sleep(retry_interval)

        return None

    # =========================================================
    #  マウス・キーボード操作
    # =========================================================

    def move_mouse(self, x, y, human=True):
        """
        指定座標へマウスを移動

        Args:
            x: X座標
            y: Y座標
            human: Trueならベジェ曲線で自然に移動
        """
        if human:
            self._human_move(x, y)
        else:
            pyautogui.moveTo(x, y, duration=random.uniform(0.15, 0.4))

    def type_text(self, text, interval=None):
        """
        キーボード入力（クリップボード経由ペースト）

        日本語を含むテキストも安定して入力できる。

        Args:
            text: 入力するテキスト
            interval: 文字間隔(秒)。None=クリップボードペースト。
        """
        # クリップボード経由でペースト（日本語対応）
        pyperclip.copy(text)
        time.sleep(random.uniform(0.02, 0.06))
        pyautogui.hotkey("ctrl", "v")
        time.sleep(random.uniform(0.05, 0.15))

    def type_text_slow(self, text, min_interval=0.05, max_interval=0.15):
        """
        一文字ずつタイプ（英数字のみ。人間らしい速度揺らぎ付き）

        Args:
            text: 入力するテキスト（ASCII文字のみ推奨）
            min_interval: 最小文字間隔(秒)
            max_interval: 最大文字間隔(秒)
        """
        for char in text:
            pyautogui.press(char) if len(char) == 1 else pyautogui.hotkey(char)
            time.sleep(random.uniform(min_interval, max_interval))

    def press_key(self, key):
        """
        キー入力（Enter, Tab, Escape, etc.）

        Args:
            key: キー名（pyautoguiのキー名に準拠）
                 例: "enter", "tab", "escape", "backspace", "delete",
                     "up", "down", "left", "right", "space", "f5"
        """
        time.sleep(random.uniform(0.01, 0.05))
        pyautogui.press(key)

    def hotkey(self, *keys):
        """
        ホットキー入力（Ctrl+C, Alt+Tab, etc.）

        Args:
            *keys: キーの組み合わせ
                   例: hotkey("ctrl", "c"), hotkey("alt", "tab")
        """
        time.sleep(random.uniform(0.01, 0.05))
        pyautogui.hotkey(*keys)

    # =========================================================
    #  制御
    # =========================================================

    def random_sleep(self, min_sec, max_sec):
        """
        ランダム待機（Bot検知対策：人間の揺らぎを再現）

        Args:
            min_sec: 最小待機秒数
            max_sec: 最大待機秒数
        """
        duration = random.uniform(min_sec, max_sec)
        time.sleep(duration)

    def sleep(self, seconds):
        """
        固定秒数待機

        Args:
            seconds: 待機秒数
        """
        time.sleep(seconds)

    def screenshot(self, filepath=None, region=None):
        """
        スクリーンショットを撮影

        Args:
            filepath: 保存先パス。None=一時ファイル。
            region: 撮影範囲 (left, top, width, height)。None=全画面。

        Returns:
            PIL.Image: スクリーンショット画像
        """
        return pyautogui.screenshot(filepath, region=region)

    def get_mouse_position(self):
        """
        現在のマウス座標を取得

        Returns:
            tuple: (x, y)
        """
        pos = pyautogui.position()
        return (pos.x, pos.y)

    def scroll(self, clicks, x=None, y=None):
        """
        マウスホイールスクロール

        Args:
            clicks: スクロール量（正=上、負=下）
            x: スクロール位置X（None=現在位置）
            y: スクロール位置Y（None=現在位置）
        """
        pyautogui.scroll(clicks, x=x, y=y)

    def drag_to(self, start_x, start_y, end_x, end_y, duration=None):
        """
        ドラッグ操作

        Args:
            start_x: 開始X座標
            start_y: 開始Y座標
            end_x: 終了X座標
            end_y: 終了Y座標
            duration: 移動時間(秒)
        """
        if duration is None:
            duration = random.uniform(0.3, 0.8)
        pyautogui.moveTo(start_x, start_y, duration=random.uniform(0.1, 0.3))
        pyautogui.mouseDown()
        time.sleep(random.uniform(0.05, 0.1))
        pyautogui.moveTo(end_x, end_y, duration=duration)
        time.sleep(random.uniform(0.05, 0.1))
        pyautogui.mouseUp()
