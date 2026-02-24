# Wider - ハイブリッドWeb自動化システム

普段使いのヘッドフルブラウザ（Chrome）をXPath/CSSセレクタで直接操作できる自動化システムです。
Chrome拡張機能による正確な要素指定と、PyAutoGUIによる物理マウス・キーボード操作を組み合わせることで、
Seleniumのようなブラウザドライバ不要で、Bot検知にも強い自動化を実現します。低スペックPCでも動作。

## セットアップ

### 1. インストール

```powershell
# PowerShellで実行
powershell -ExecutionPolicy Bypass -File install.ps1
```

Python 3 と以下のパッケージがインストールされます：
- `pyautogui` / `opencv-python` / `pyperclip` / `Pillow`

### 2. Chrome拡張機能の読み込み

1. Chrome で `chrome://extensions/` を開く
2. 右上の **「デベロッパーモード」をON**
3. **「パッケージ化されていない拡張機能を読み込む」** をクリック
4. `chrome_extension` フォルダを選択
5. 「Wider Marker Bridge」が有効になっていることを確認

> **重要:** 拡張機能を更新した場合は、`chrome://extensions/` で削除→再読み込みしてください。

### 3. 動作確認

1. Chrome で適当なWebページを開く（`chrome://` ページ以外）
2. 以下を実行：

```
run_automation.bat
```

## 使い方

### スクリプトの書き方

`user_scripts/` または `sample_script/` にPythonファイルを作成します。

```python
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.auto_core import Wider

wd = Wider()

# ページ遷移（アドレスバーに物理入力）
wd.navigate("https://example.com")

# XPathで要素をクリック
wd.click_xpath('//*[@id="username"]')

# テキスト入力（日本語対応・クリップボード経由）
wd.type_text("こんにちは")

# 一文字ずつ入力（英数字・Bot検知対策向き）
wd.type_text_slow("hello world", min_interval=0.06, max_interval=0.18)

# ランダム待機（人間らしい揺らぎ）
wd.random_sleep(1.0, 3.0)

# 終了
wd.close()
```

### XPath / CSSセレクタの調べ方

1. Chrome で対象ページを開く
2. **F12** で開発者ツールを開く
3. 要素を右クリック → **「検証」**
4. Elements パネルで要素を右クリック → **Copy → Copy XPath** または **Copy selector**

## API リファレンス

### ページ操作

| メソッド | 説明 |
|---------|------|
| `wd.navigate(url, wait=3.0)` | アドレスバーにURL入力して遷移 |
| `wd.focus_browser()` | Chromeウィンドウを前面にフォーカス |
| `wd.move_to_browser_center()` | マウスをブラウザ画面の中央に移動 |

### 要素クリック（Chrome拡張連携）

| メソッド | 説明 |
|---------|------|
| `wd.click_xpath(xpath)` | XPathで要素を物理クリック |
| `wd.click_css(selector)` | CSSセレクタで要素を物理クリック |
| `wd.click_xpath_with_scroll(xpath, max_scrolls=10, scroll_amount=-3)` | 物理スクロールで画面外の要素を探してクリック（Bot検知対策版） |
| `wd.click_css_with_scroll(selector, max_scrolls=10, scroll_amount=-3)` | 同上（CSSセレクタ版） |

### 物理スクロール（要素探索）

JSの `scrollIntoView()` を使わず、PyAutoGUIの物理スクロールで要素を画面内に入れます。

| メソッド | 説明 |
|---------|------|
| `wd.scroll_to_xpath(xpath, max_scrolls=10, scroll_amount=-3)` | 物理スクロールで要素を画面内に入れる。戻り値: `"visible"` / `"off_screen"` / `"not_found"` |
| `wd.scroll_to_css(selector, max_scrolls=10, scroll_amount=-3)` | 同上（CSSセレクタ版） |

```python
# 画面外の要素を物理スクロールで探してクリックする例
wd.move_to_browser_center()               # スクロールの起点にマウスを移動
wd.click_xpath_with_scroll(
    '//*[@id="target"]',
    max_scrolls=15,   # 最大15回スクロール
    scroll_amount=-3,  # 1回のスクロール量（負=下方向）
)
```

### 画像認識

| メソッド | 説明 |
|---------|------|
| `wd.click_image(path, confidence=0.8, timeout=10)` | 画面上の画像を探してクリック |
| `wd.wait_for_image(path, timeout=10)` | 画像が表示されるまで待機 |
| `wd.is_image_exists(path)` | 画像が画面上にあるか判定 (True/False) |

```python
# 画像の有無で条件分岐
if wd.is_image_exists("images/button.png"):
    wd.click_image("images/button.png")
else:
    print("not found, skipping")
```

### キーボード入力

| メソッド | 説明 |
|---------|------|
| `wd.type_text(text)` | クリップボード経由で入力（日本語対応） |
| `wd.type_text_slow(text, min_interval, max_interval)` | 一文字ずつタイプ（人間らしい速度揺らぎ） |
| `wd.press_key(key)` | キー押下 (`"enter"`, `"tab"`, `"escape"`, `"down"` 等) |
| `wd.hotkey(*keys)` | ホットキー (`wd.hotkey("ctrl", "c")` 等) |

### マウス操作

| メソッド | 説明 |
|---------|------|
| `wd.move_mouse(x, y, human=True)` | 座標へ移動（ベジェ曲線で自然な軌跡） |
| `wd.move_to_browser_center()` | ブラウザ画面中央にマウスを移動 |
| `wd.scroll(clicks, x=None, y=None)` | ホイールスクロール（正=上, 負=下） |
| `wd.drag_to(sx, sy, ex, ey)` | ドラッグ操作 |
| `wd.get_mouse_position()` | 現在のマウス座標を取得 |

### 制御・ユーティリティ

| メソッド | 説明 |
|---------|------|
| `wd.random_sleep(min_sec, max_sec)` | ランダム秒数待機（Bot検知対策） |
| `wd.sleep(seconds)` | 固定秒数待機 |
| `wd.screenshot(filepath=None, region=None)` | スクリーンショット撮影 |

### エラーハンドリング（on_error）

要素が見つからない場合の動作を制御できます。

| 値 | 動作 |
|----|------|
| `"raise"` | 例外（RuntimeError）を投げて停止（デフォルト） |
| `"continue"` | 警告ログを出力し、Falseを返して処理を続行 |

```python
# デフォルトを設定（全メソッドに適用）
wd = Wider(on_error="continue")

# メソッド単位で個別に上書きも可能
wd.click_xpath('//*[@id="required"]', on_error="raise")     # これは必須、なければ停止
wd.click_xpath('//*[@id="optional"]', on_error="continue")  # これは任意、なければスキップ
```

## サンプル：Google検索

```python
from core.auto_core import Wider

wd = Wider()

wd.navigate("https://www.google.com")
wd.random_sleep(1.5, 3.0)

wd.click_xpath('//textarea[@name="q"]')
wd.random_sleep(0.5, 1.2)

wd.type_text_slow("wider styleio", min_interval=0.06, max_interval=0.18)
wd.random_sleep(0.8, 1.5)

wd.press_key("enter")
wd.close()
```

## フォルダ構成

```
wider/
├── install.ps1              # インストーラー
├── run_automation.bat       # 実行用バッチ
├── chrome_extension/        # Chrome拡張機能
│   ├── manifest.json
│   ├── background.js
│   ├── content.js
│   └── marker.png
├── core/                    # コアモジュール
│   ├── auto_core.py         # Wider クラス（全操作関数）
│   └── browser_bridge.py    # 拡張機能との通信サーバー
├── sample_script/           # サンプルスクリプト
│   └── 01_google_search.py
└── user_scripts/            # ユーザースクリプト置き場
    └── images/
```

## 仕組み

```
Python (auto_core.py)          Chrome拡張 (content.js)
       │                              │
       │  1. XPathコマンド送信          │
       │  ──────────────────────────>  │
       │     (HTTP localhost:58745)     │
       │                              │  2. 要素を検索
       │                              │  3. マーカー描画
       │                              │  4. スクリーン座標を計算
       │  5. 座標を受信                 │
       │  <──────────────────────────  │
       │                              │
       │  6. ベジェ曲線でマウス移動      │
       │  7. 物理クリック               │
       │  8. マーカー除去               │
```

## 緊急停止

マウスを **画面左上隅** に素早く移動すると PyAutoGUI が緊急停止します。

## トラブルシューティング

| 症状 | 対処 |
|------|------|
| `Chrome extension not detected` | Chromeで通常のWebページを開いているか確認。`chrome://` ページでは動作しません |
| `Element not found` | XPath/CSSセレクタが正しいかF12で確認。ページ読み込み前にクリックしていないか確認 |
| クリック位置がズレる | Chrome DevTools (F12) のコンソールで座標ログを確認 |
| Google に Bot 検知される | `type_text_slow()` を使う。`random_sleep()` を各操作間に入れる。短時間に繰り返し実行しない |
