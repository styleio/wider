/**
 * content.js - DOM marker bridge
 *
 * Python local server (127.0.0.1:58745) に直接ポーリング。
 * viewport座標 → スクリーン絶対座標に変換して返す。
 */

(() => {
  "use strict";

  const SERVER = "http://127.0.0.1:58745";
  const POLL_MS = 250;
  const MARKER_ID = "__autosystem_marker__";
  const MARKER_SIZE = 32;

  let polling = null;

  // --- Coordinate conversion ---

  /**
   * viewport座標 → スクリーン絶対座標に変換
   * ブラウザウィンドウ位置 + ツールバー等の高さを加算
   */
  function toScreenCoords(viewportX, viewportY) {
    const chromeHeight = window.outerHeight - window.innerHeight;
    const chromeWidth = window.outerWidth - window.innerWidth;

    const screenX = window.screenX + chromeWidth / 2 + viewportX;
    const screenY = window.screenY + chromeHeight + viewportY;

    // debug info (check in DevTools console)
    console.log("[Wider] coords:", {
      viewportX, viewportY,
      screenX: window.screenX, screenY: window.screenY,
      chromeWidth, chromeHeight,
      dpr: window.devicePixelRatio,
      resultX: Math.round(screenX), resultY: Math.round(screenY)
    });

    return { x: Math.round(screenX), y: Math.round(screenY) };
  }

  // --- DOM helpers ---

  function findByXPath(xpath) {
    try {
      const r = document.evaluate(xpath, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null);
      return r.singleNodeValue;
    } catch (e) { return null; }
  }

  function findByCss(sel) {
    try { return document.querySelector(sel); }
    catch (e) { return null; }
  }

  function findElement(selector, type) {
    return type === "css" ? findByCss(selector) : findByXPath(selector);
  }

  /**
   * 要素がviewport内に見えているか判定
   */
  function isInViewport(el) {
    const rect = el.getBoundingClientRect();
    return (
      rect.top >= 0 &&
      rect.left >= 0 &&
      rect.bottom <= window.innerHeight &&
      rect.right <= window.innerWidth &&
      rect.width > 0 &&
      rect.height > 0
    );
  }

  // --- Marker ---

  function removeMarker() {
    const m = document.getElementById(MARKER_ID);
    if (m) m.remove();
  }

  function createMarkerDiv(viewportX, viewportY) {
    const m = document.createElement("div");
    m.id = MARKER_ID;
    Object.assign(m.style, {
      position: "fixed",
      left: (viewportX - MARKER_SIZE / 2) + "px",
      top: (viewportY - MARKER_SIZE / 2) + "px",
      width: MARKER_SIZE + "px",
      height: MARKER_SIZE + "px",
      border: "3px solid #00FF41",
      borderRadius: "50%",
      backgroundColor: "rgba(255,0,255,0.5)",
      pointerEvents: "none",
      zIndex: "2147483647",
      boxSizing: "border-box"
    });
    document.documentElement.appendChild(m);
  }

  function drawMarker(el, doScroll) {
    removeMarker();
    if (doScroll) {
      el.scrollIntoView({ behavior: "instant", block: "center", inline: "center" });
    }

    return new Promise(resolve => {
      requestAnimationFrame(() => {
        const rect = el.getBoundingClientRect();
        const vx = rect.left + rect.width / 2;
        const vy = rect.top + rect.height / 2;
        createMarkerDiv(vx, vy);

        const screen = toScreenCoords(vx, vy);
        resolve({ x: screen.x, y: screen.y, width: rect.width, height: rect.height });
      });
    });
  }

  function drawMarkerAtCenter() {
    removeMarker();
    const vx = window.innerWidth / 2;
    const vy = window.innerHeight / 2;
    createMarkerDiv(vx, vy);

    const screen = toScreenCoords(vx, vy);
    return { x: screen.x, y: screen.y, width: 0, height: 0 };
  }

  // --- Server communication ---

  function reportPosition(pos, commandId) {
    fetch(SERVER + "/position", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        x: pos.x, y: pos.y,
        width: pos.width, height: pos.height,
        command_id: commandId
      })
    }).catch(() => {});
  }

  function reportError(msg) {
    fetch(SERVER + "/error", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ error: msg })
    }).catch(() => {});
  }

  async function poll() {
    let data;
    try {
      const res = await fetch(SERVER + "/command");
      data = await res.json();
    } catch (e) {
      return;
    }

    if (!data || !data.action || data.action === "idle") return;

    if (data.action === "mark") {
      const el = findElement(data.selector, data.selector_type || "xpath");
      if (!el) {
        reportError("Element not found: " + data.selector);
        return;
      }
      const pos = await drawMarker(el, true);
      reportPosition(pos, data.command_id);

    } else if (data.action === "mark_no_scroll") {
      // スクロールせずにマーカー描画（画面内にある前提）
      const el = findElement(data.selector, data.selector_type || "xpath");
      if (!el) {
        reportError("Element not found: " + data.selector);
        return;
      }
      if (!isInViewport(el)) {
        reportError("Element not in viewport: " + data.selector);
        return;
      }
      const pos = await drawMarker(el, false);
      reportPosition(pos, data.command_id);

    } else if (data.action === "check") {
      // 要素の存在 & viewport内か判定のみ（スクロールもマーカーもなし）
      const el = findElement(data.selector, data.selector_type || "xpath");
      const result = { command_id: data.command_id, width: 0, height: 0 };
      if (!el) {
        result.x = -1; result.y = -1;  // not found in DOM
      } else if (!isInViewport(el)) {
        result.x = -2; result.y = -2;  // found but off-screen
      } else {
        const rect = el.getBoundingClientRect();
        const screen = toScreenCoords(rect.left + rect.width / 2, rect.top + rect.height / 2);
        result.x = screen.x;
        result.y = screen.y;
        result.width = rect.width;
        result.height = rect.height;
      }
      reportPosition(result, data.command_id);

    } else if (data.action === "mark_center") {
      const pos = drawMarkerAtCenter();
      reportPosition(pos, data.command_id);

    } else if (data.action === "navigate") {
      // URL遷移
      window.location.href = data.url;

    } else if (data.action === "remove_marker") {
      removeMarker();
    }
  }

  polling = setInterval(poll, POLL_MS);

  window.addEventListener("beforeunload", () => {
    clearInterval(polling);
    removeMarker();
  });

  console.log("[Wider] Marker Bridge active - polling " + SERVER);
})();
