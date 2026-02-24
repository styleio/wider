"""
01_google_search.py - Google search sample

1. Open any page in Chrome
2. Make sure Wider extension is loaded
3. Run: python sample_script/01_google_search.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.auto_core import Wider


def main():
    wd = Wider()

    try:
        # Google に遷移
        wd.navigate("https://www.google.com", wait=3.0)

        # ページ到着後、人間らしく少し眺める
        wd.random_sleep(1.5, 3.0)

        # 検索ボックスをクリック
        print("Clicking search box...")
        wd.click_xpath('//textarea[@name="q"]')

        # クリック後の自然な間
        wd.random_sleep(0.5, 1.2)

        # 一文字ずつタイプ（人間らしい速度揺らぎ付き）
        wd.type_text_slow("wider styleio", min_interval=0.06, max_interval=0.18)

        # 入力後に少し確認するような間
        wd.random_sleep(0.8, 1.5)
        wd.press_key("enter")

        print("Search submitted. Done.")

    except KeyboardInterrupt:
        print("\nCancelled.")
    finally:
        wd.close()


if __name__ == "__main__":
    main()
