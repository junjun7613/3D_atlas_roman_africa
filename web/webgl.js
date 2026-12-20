// The maps (MapLibre) and the 3D models (three.js) draw with WebGL. When the browser cannot give it (its graphics
// turned off, or stopped after the GPU failed: Chrome then keeps it off until it is restarted), the page would be
// left blank; this says so instead. Also when a context is lost while the page is open.
// Loaded first, as a classic script: <script src="webgl.js"></script>
(() => {
  const ok = (() => {
    try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); }
    catch { return false; }
  })();
  window.NO_WEBGL = !ok;
  function say(lost) {
    if (document.getElementById("webgl-note")) return;
    const show = () => {
      const d = document.createElement("div"); d.id = "webgl-note"; d.setAttribute("role", "alert");
      d.style.cssText = "position:fixed;inset:0;z-index:99999;display:flex;align-items:center;justify-content:center;padding:24px;background:rgba(20,16,12,.82);font:15px/1.7 system-ui,sans-serif;color:#f3ead8";
      d.innerHTML = `<div style="max-width:30em;background:#2a221a;border:1px solid #c99a2e;border-radius:10px;padding:20px 22px">
        <b style="font-size:16px">${lost ? "3D表示（WebGL）が止まりました" : "このブラウザでは今、3D表示（WebGL）が使えません"}</b>
        <p style="margin:.6em 0">地図と3Dモデルは WebGL で描いています。${lost ? "グラフィックの処理が途中で止まったようです。" : ""}</p>
        <ul style="margin:.4em 0 .8em;padding-left:1.2em">
          <li>ブラウザを<b>完全に終了して</b>起動し直してください（Mac の Chrome は Cmd + Q）。何度も落ちると、再起動まで WebGL を止めたままにするブラウザがあります。</li>
          <li>それでも直らなければ、ブラウザの設定で「グラフィック アクセラレーション（ハードウェア アクセラレーション）」をオンにしてください（Chrome は chrome://settings/system）。</li>
          <li>重いページ（3Dモデル）をいくつも開いているときは、ほかのタブを閉じてください。</li>
        </ul>
        <button type="button" style="font:inherit;padding:6px 14px;border-radius:6px;border:1px solid #c99a2e;background:#c99a2e;color:#1b150f;cursor:pointer">${lost ? "読み込み直す" : "閉じる"}</button></div>`;
      d.querySelector("button").onclick = () => lost ? location.reload() : d.remove();
      document.body.appendChild(d);
    };
    document.body ? show() : addEventListener("DOMContentLoaded", show);
  }
  if (!ok) say(false);
  // (a context lost and not given back within a few seconds: the GPU gone)
  document.addEventListener("webglcontextlost", e => {
    const c = e.target; let back = false;
    c.addEventListener("webglcontextrestored", () => { back = true; }, { once: true });
    setTimeout(() => { if (!back) say(true); }, 4000);
  }, true);
})();
