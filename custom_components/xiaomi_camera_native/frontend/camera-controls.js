/* Xiaomi Camera Native: adaptive single-step controls in the native camera popup. */
(() => {
  "use strict";
  const TAG = "xiaomi-camera-ptz-controls";
  const PATCH = Symbol.for("xiaomi_camera_native.camera_controls");
  const DIRECTIONS = [
    ["up", "Tilt up", "M5 15l7-7 7 7"],
    ["left", "Pan left", "M15 5l-7 7 7 7"],
    ["right", "Pan right", "M9 5l7 7-7 7"],
    ["down", "Tilt down", "M5 9l7 7 7-7"],
  ];
  const DEFAULTS = { mode: "auto", opacity: 35, visible: true, autoHide: true, x: 1, y: 1 };
  const AUTO_HIDE_MS = 30_000;
  const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
  const validTarget = (value) => typeof value === "string" && /^button\.[a-z0-9_]+$/.test(value);
  const storageKey = (entity) => `xiaomi_camera_native.ptz.v1:${entity}`;
  function loadPreferences(entity) {
    try {
      const p = JSON.parse(localStorage.getItem(storageKey(entity)) || "null");
      if (!p || typeof p !== "object") return {...DEFAULTS};
      return {
        mode: ["auto", "overlay", "below"].includes(p.mode) ? p.mode : DEFAULTS.mode,
        opacity: Number.isFinite(p.opacity) ? clamp(p.opacity, 15, 80) : DEFAULTS.opacity,
        visible: typeof p.visible === "boolean" ? p.visible : DEFAULTS.visible,
        autoHide: typeof p.autoHide === "boolean" ? p.autoHide : DEFAULTS.autoHide,
        x: Number.isFinite(p.x) ? clamp(p.x, 0, 1) : DEFAULTS.x,
        y: Number.isFinite(p.y) ? clamp(p.y, 0, 1) : DEFAULTS.y,
      };
    } catch (_) { return {...DEFAULTS}; }
  }
  function savePreferences(entity, preferences) {
    if (!entity) return;
    try { localStorage.setItem(storageKey(entity), JSON.stringify(preferences)); }
    catch (_) { /* Storage can be denied by a browser or app. */ }
  }
  const icons = {
    toggle: 'M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6Z M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z',
    hidden: 'M3 3l18 18 M10 6.2A10 10 0 0 1 12 6c5.5 0 9 6 9 6a17 17 0 0 1-3 3.4 M6.5 7.8A17 17 0 0 0 3 12s3.5 6 9 6c1 0 2-.2 3-.6',
    settings: 'M4 7h16M4 12h16M4 17h16 M8 4v6M16 9v6M10 14v6',
    drag: 'M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3',
  };
  const svg = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;

  class CameraControls extends HTMLElement {
    constructor() {
      super();
      this._busy = false;
      this._generation = 0;
      this._entityId = null;
      this._buttons = {};
      this._preferences = {...DEFAULTS};
      this._settingsOpen = false;
      this._drag = null;
      this._raf = null;
      this._idleTimer = null;
      this._autoHidden = false;
      this._videoTap = (event) => this._onVideoTap(event);
      this._schedule = () => this._scheduleLayout();
      this.attachShadow({ mode: "open" });
      // Static markup only: entity IDs, state and error messages never enter HTML.
      this.shadowRoot.innerHTML = `
        <style>
          :host { display:block; box-sizing:border-box; min-width:0; padding:4px 8px;
            color:var(--primary-text-color,#222); --ptz-opacity:.35; --ptz-active:.65; }
          :host([data-overlay]) { position:absolute; z-index:3; padding:0; width:max-content;
            max-width:100%; color:white; pointer-events:none; }
          .wrap { display:flex; align-items:center; justify-content:center; gap:8px; flex-wrap:wrap; }
          :host([data-overlay]) .wrap { gap:4px; flex-wrap:nowrap; }
          .label { font:500 13px/1.4 var(--primary-font-family,sans-serif);
            color:var(--secondary-text-color,#666); }
          :host([data-overlay]) .label { display:none; }
          .arrows { width:132px; height:132px; border-radius:50%; box-sizing:border-box;
            display:grid; grid-template-columns:repeat(3,44px); grid-template-rows:repeat(3,44px);
            grid-template-areas:". up ." "left center right" ". down .";
            background:var(--secondary-background-color,rgba(127,127,127,.15));
            box-shadow:inset 0 0 0 1px var(--divider-color,rgba(127,127,127,.3)),
                       inset 0 0 0 8px var(--card-background-color,transparent); }
          :host([data-horizontal]) .arrows { width:132px;height:44px;border-radius:22px;
            grid-template-columns:repeat(3,44px);grid-template-rows:44px;grid-template-areas:"left center right"; }
          :host([data-compact]:not([data-horizontal])) .arrows { width:88px;height:88px;border-radius:12px;
            grid-template-columns:repeat(2,44px);grid-template-rows:repeat(2,44px);
            grid-template-areas:"up right" "left down"; }
          :host([data-compact]:not([data-horizontal])) .center { display:none; }
          .center { grid-area:center;align-self:center;justify-self:center;width:22px;height:22px;
            border-radius:50%;background:var(--card-background-color,#fff);
            box-shadow:inset 0 0 0 1px var(--divider-color,rgba(127,127,127,.3));pointer-events:none; }
          :host([data-overlay]) .arrows, :host([data-overlay]) .tools {
            background:rgba(0,0,0,var(--ptz-opacity));box-shadow:inset 0 0 0 1px rgba(255,255,255,.3); }
          :host([data-overlay]) .arrows:is(:hover,:focus-within,:active),
          :host([data-overlay]) .tools:is(:hover,:focus-within,:active) { background:rgba(0,0,0,var(--ptz-active)); }
          :host([data-overlay]) .center { background:rgba(255,255,255,.13);box-shadow:inset 0 0 0 1px rgba(255,255,255,.3); }
          button[hidden] { display: none; }
          [hidden] { display:none!important; }
          button { display:inline-flex;justify-content:center;align-items:center;box-sizing:border-box;
            width:44px;height:44px;padding:8px;border:0;border-radius:50%;background:transparent;
            color:inherit;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent;
            pointer-events:auto; }
          button[data-direction="up"] { grid-area:up; } button[data-direction="left"] { grid-area:left; }
          button[data-direction="right"] { grid-area:right; } button[data-direction="down"] { grid-area:down; }
          button:hover:not(:disabled),button:active:not(:disabled) { background:var(--card-background-color,#fff);color:var(--primary-color,#03a9f4); }
          :host([data-overlay]) button:hover:not(:disabled),:host([data-overlay]) button:active:not(:disabled) { background:rgba(255,255,255,.2);color:white; }
          button:focus-visible,select:focus-visible,input:focus-visible { outline:2px solid var(--primary-color,#03a9f4);outline-offset:-2px; }
          button:disabled { opacity:.4;cursor:default; }
          svg { width:26px;height:26px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round;pointer-events:none; }
          :host([data-overlay]) svg { filter:drop-shadow(0 1px 2px #000); }
          .tools { display:flex;align-items:center;justify-content:center;border-radius:22px; }
          :host([data-overlay]) .tools { flex-direction:column; }
          :host([data-overlay][data-horizontal]) .tools { flex-direction:row; }
          :host([data-overlay][data-compact]:not([data-horizontal])) .tools { display:grid;grid-template-columns:44px 44px; }
          .drag { cursor:grab;touch-action:none; } .drag:active { cursor:grabbing; }
          :host(:not([data-overlay])) .drag { display:none; }
          .status { font:12px/1.4 var(--primary-font-family,sans-serif);margin-top:4px;
            text-align:center;overflow-wrap:anywhere;color:var(--secondary-text-color,#666); }
          .status:empty { display:none; } .status.error { color:var(--error-color,#db4437); }
          :host([data-overlay]) .status { position:absolute;bottom:100%;right:0;width:max-content;
            max-width:min(220px,100%);max-height:68px;overflow:auto;box-sizing:border-box;
            background:rgba(0,0,0,.78);color:white;padding:4px 8px;border-radius:6px;margin:0;pointer-events:auto; }
          :host([data-overlay][data-status-below]) .status { bottom:auto;top:100%; }
          :host([data-overlay]) .status.error { color:#ffd2d2; }
          .settings { box-sizing:border-box;max-width:100%;width:270px;margin:6px auto;padding:10px;
            background:var(--card-background-color,#fff);color:var(--primary-text-color,#222);
            border:1px solid var(--divider-color,#8885);border-radius:10px;display:grid;gap:8px;
            font:13px/1.4 var(--primary-font-family,sans-serif);pointer-events:auto; }
          .settings label { display:grid;gap:3px; } .settings select,.settings input { width:100%;box-sizing:border-box; }
          .settings select { min-height:36px;color:inherit;background:var(--secondary-background-color,#eee);border:1px solid var(--divider-color,#8885);border-radius:6px; }
          .settings .auto-hide { width:auto; vertical-align:middle; }
          :host([data-auto-hidden]) .label { display:none; }
          .settings input { accent-color:var(--primary-color,#03a9f4); }
          .settings .note { color:var(--secondary-text-color,#666);font-size:12px; }
        </style>
        <div class="wrap" role="group" aria-label="Camera movement">
          <div class="arrows"><span class="center" aria-hidden="true"></span></div>
          <span class="label">Move camera</span>
          <div class="tools">
            <button class="toggle" type="button" aria-label="Hide movement controls" aria-pressed="true">${svg(icons.toggle)}</button>
            <button class="configure" type="button" aria-label="Movement control settings" aria-expanded="false">${svg(icons.settings)}</button>
            <button class="drag" type="button" aria-label="Drag to reposition; use settings for keyboard positioning" title="Drag to reposition">${svg(icons.drag)}</button>
          </div>
        </div>
        <div class="status" role="status" aria-live="polite"></div>
        <div class="settings" hidden>
          <label>Display mode<select class="mode"><option value="auto">Automatic</option><option value="overlay">Floating overlay</option><option value="below">Below video</option></select></label>
          <label>Overlay opacity <output class="opacity-value">35%</output><input class="opacity" type="range" min="15" max="80" step="5" value="35"></label>
          <label class="auto-hide-label"><span><input class="auto-hide" type="checkbox" checked> Hide after 30 seconds of inactivity</span></label>
          <label>Overlay position<select class="position"><option value="br">Bottom right</option><option value="bl">Bottom left</option><option value="tr">Top right</option><option value="tl">Top left</option><option value="custom" disabled>Custom</option></select></label>
          <div class="note">Settings are stored in this browser per camera. Close settings to resume floating controls.</div>
        </div>`;
      const q = (selector) => this.shadowRoot.querySelector(selector);
      this._arrows = q(".arrows"); this._wrap = q(".wrap"); this._tools = q(".tools");
      this._toggle = q(".toggle"); this._configure = q(".configure"); this._handle = q(".drag");
      this._settings = q(".settings"); this._mode = q(".mode"); this._opacity = q(".opacity");
      this._autoHide = q(".auto-hide");
      this._position = q(".position"); this._opacityValue = q(".opacity-value");
      for (const [direction, label, path] of DIRECTIONS) {
        const button = document.createElement("button");
        button.type = "button"; button.title = label; button.setAttribute("aria-label", label);
        button.dataset.direction = direction; button.innerHTML = svg(path);
        button.addEventListener("click", () => this._press(direction));
        this._arrows.append(button); this._buttons[direction] = button;
      }
      this._toggle.addEventListener("click", () => {
        this._preferences.visible = !this._isVisible();
        this._autoHidden = false;
        if (!this._preferences.visible) { this._settingsOpen = false; this._setStatus(""); }
        this._refreshPreferences(); this._persist(); this._scheduleLayout(); this._resetIdleTimer();
      });
      this._configure.addEventListener("click", () => {
        this._settingsOpen = !this._settingsOpen;
        this._refreshPreferences(); this._scheduleLayout(); this._resetIdleTimer();
      });
      this._autoHide.addEventListener("change", () => {
        this._preferences.autoHide = this._autoHide.checked;
        this._persist(); this._resetIdleTimer();
      });
      this._mode.addEventListener("change", () => {
        this._preferences.mode = this._mode.value; this._persist(); this._scheduleLayout();
      });
      this._opacity.addEventListener("input", () => {
        this._preferences.opacity = clamp(Number(this._opacity.value),15,80);
        this._refreshPreferences(); this._persist();
      });
      this._position.addEventListener("change", () => {
        const p = this._position.value;
        if (!/^[tb][lr]$/.test(p)) return;
        this._preferences.x = p[1] === "r" ? 1 : 0;
        this._preferences.y = p[0] === "b" ? 1 : 0;
        this._persist(); this._scheduleLayout();
      });
      this._handle.addEventListener("pointerdown", (event) => this._startDrag(event));
      this._handle.addEventListener("pointermove", (event) => this._moveDrag(event));
      this._handle.addEventListener("pointerup", (event) => this._endDrag(event, true));
      this._handle.addEventListener("pointercancel", (event) => this._endDrag(event, false));
      this._handle.addEventListener("lostpointercapture", (event) => this._endDrag(event, false));
      // Native video controls remain clickable; only our buttons and inputs consume events.
      this.shadowRoot.addEventListener("click", (event) => { event.stopPropagation(); this._resetIdleTimer(); });
      for (const event of ["pointerdown", "pointermove", "keydown", "focusin", "focusout"]) {
        this.shadowRoot.addEventListener(event, () => this._resetIdleTimer());
      }
    }

    connectedCallback() {
      if (typeof window === "undefined") return;
      window.addEventListener("resize", this._schedule);
      window.visualViewport?.addEventListener("resize", this._schedule);
      document.addEventListener("fullscreenchange", this._schedule);
      if (typeof ResizeObserver === "function") this._observer = new ResizeObserver(this._schedule);
      this._observer?.observe(this);
      if (this._camera) this._observer?.observe(this._camera);
      if (this._player) this._observer?.observe(this._player);
      this._player?.addEventListener("click", this._videoTap, true);
      this._refreshPreferences(); this._scheduleLayout(); this._resetIdleTimer();
    }
    disconnectedCallback() {
      this._generation++; this._busy = false; this._cancelDrag(); this._setStatus("");
      this._clearIdleTimer(); this._autoHidden = false;
      this._player?.removeEventListener("click", this._videoTap, true);
      this._observer?.disconnect(); this._observer = null;
      if (typeof window !== "undefined") {
        window.removeEventListener("resize", this._schedule);
        window.visualViewport?.removeEventListener("resize", this._schedule);
        document.removeEventListener("fullscreenchange", this._schedule);
        if (this._raf !== null) window.cancelAnimationFrame(this._raf);
      }
      this._raf = null; this._restorePosition();
    }
    attachCamera(camera, player) {
      if (this._camera !== camera) {
        if (this._camera) this._observer?.unobserve(this._camera);
        this._restorePosition(); this._camera = camera; this._observer?.observe(camera);
      }
      if (this._player !== player) {
        if (this._player) {
          this._observer?.unobserve(this._player);
          this._player.removeEventListener("click", this._videoTap, true);
        }
        this._player = player;
        if (player) {
          this._observer?.observe(player);
          if (this.isConnected) player.addEventListener("click", this._videoTap, true);
        }
      }
      this._scheduleLayout();
    }
    setContext(stateObj, api) {
      const changed = this._entityId !== stateObj.entity_id;
      if (changed) {
        this._clearIdleTimer(); this._autoHidden = false;
        this._generation++; this._busy = false; this._cancelDrag(); this._setStatus("");
        this._preferences = loadPreferences(stateObj.entity_id); this._settingsOpen = false;
      }
      this._entityId = stateObj.entity_id; this._stateObj = stateObj; this._api = api;
      this._targets = stateObj.attributes.xiaomi_pan_tilt_buttons;
      this.toggleAttribute("data-horizontal", !validTarget(this._targets?.up) && !validTarget(this._targets?.down));
      this._updateDisabled(); this._refreshPreferences(); this._scheduleLayout();
      if (changed) this._resetIdleTimer();
    }
    _isVisible() { return this._preferences.visible && !this._autoHidden; }
    _clearIdleTimer() {
      if (this._idleTimer !== null) { clearTimeout(this._idleTimer); this._idleTimer = null; }
    }
    _resetIdleTimer() {
      this._clearIdleTimer();
      if (!this.isConnected || !this._isVisible() || !this._preferences.autoHide ||
          this._busy || this._settingsOpen || this._drag) return;
      this._idleTimer = setTimeout(() => {
        this._idleTimer = null;
        if (!this.isConnected || !this._isVisible() || !this._preferences.autoHide ||
            this._busy || this._settingsOpen || this._drag) return;
        // Do not hide an actively keyboard-focused control.
        if (this.shadowRoot.activeElement?.matches(":focus-visible")) { this._resetIdleTimer(); return; }
        this._autoHidden = true;
        this._setStatus(""); this._refreshPreferences(); this._scheduleLayout();
      }, AUTO_HIDE_MS);
    }
    _onVideoTap(event) {
      // Observe the native player without cancelling playback, fullscreen or touch events.
      if (!this.isConnected || !this._player || event.button !== 0 || event.detail === 0) return;
      const rect = this._player.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right ||
          event.clientY < rect.top || event.clientY >= rect.bottom - 44) return;
      if (event.composedPath().some(node => node.matches?.('button, ha-button, ha-icon-button, input, select, a, [role="button"], [role="slider"]'))) return;
      if (!this._isVisible()) {
        const manuallyHidden = !this._preferences.visible;
        this._preferences.visible = true; this._autoHidden = false;
        if (manuallyHidden) this._persist();
        this._refreshPreferences(); this._scheduleLayout();
      }
      this._resetIdleTimer();
    }
    _persist() { savePreferences(this._entityId, this._preferences); }
    _refreshPreferences() {
      const p = this._preferences;
      const visible = this._isVisible();
      this.toggleAttribute("data-auto-hidden", this._autoHidden);
      this._arrows.hidden = !visible; this._configure.hidden = !visible; this._handle.hidden = !visible;
      if (this._lastVisible !== visible) {
        this._toggle.innerHTML = svg(visible ? icons.toggle : icons.hidden);
        this._lastVisible = visible;
      }
      this._toggle.title = visible ? "Hide movement controls" : "Show movement controls";
      this._toggle.setAttribute("aria-label", this._toggle.title);
      this._toggle.setAttribute("aria-pressed", String(visible));
      this._configure.setAttribute("aria-expanded", String(this._settingsOpen));
      this._settings.hidden = !this._settingsOpen;
      this._autoHide.checked = p.autoHide;
      this._mode.value = p.mode; this._opacity.value = p.opacity; this._opacityValue.textContent = `${p.opacity}%`;
      this.style.setProperty("--ptz-opacity", String(p.opacity / 100));
      this.style.setProperty("--ptz-active", String(Math.max(.65, p.opacity / 100)));
      this._position.value = [0,1].includes(p.x) && [0,1].includes(p.y) ? `${p.y ? "b" : "t"}${p.x ? "r" : "l"}` : "custom";
    }
    _scheduleLayout() {
      if (!this.isConnected || typeof window === "undefined" || this._raf !== null) return;
      this._raf = window.requestAnimationFrame(() => { this._raf = null; this._layout(); });
    }
    _restorePosition() {
      if (this._positionOwner && this._positionOwner.style.position === "relative") {
        this._positionOwner.style.position = this._originalPosition;
      }
      this._positionOwner = null;
    }
    _below() {
      this._cancelDrag(); this.removeAttribute("data-overlay"); this.removeAttribute("data-compact");
      this.style.removeProperty("left"); this.style.removeProperty("top"); this._restorePosition(); this._bounds = null;
    }
    _layout() {
      const camera = this._camera, player = this._player, p = this._preferences;
      if (!camera?.isConnected || !player?.isConnected || this._settingsOpen || p.mode === "below") { this._below(); return; }
      const video = player.getBoundingClientRect(), viewport = window.visualViewport;
      const availableHeight = viewport?.height ?? window.innerHeight;
      const availableWidth = viewport?.width ?? window.innerWidth;
      const horizontal = this.hasAttribute("data-horizontal");
      // The video height does not depend on the controls. Avoid oscillating
      // between layouts when switching modes changes the popup's total height.
      const constrained = availableWidth <= 600 || video.width <= 480 || video.height + (horizontal ? 44 : 132) + 112 > availableHeight;
      if (p.mode === "auto" && !constrained) { this._below(); return; }
      // Native video fullscreen (including iOS AVPlayer) does not render sibling
      // overlays. Do not move or recreate the video element to work around it.
      if (document.fullscreenElement && !this._containsFullscreen(document.fullscreenElement)) { this._below(); return; }
      const reserve = 44, margin = 6;
      const usableWidth = video.width - 2 * margin, usableHeight = video.height - reserve - 2 * margin;
      // Compact 2x2 pad retains 44px targets on short video rectangles.
      const compact = !horizontal && (usableHeight < 132 || usableWidth < 180);
      const minimumWidth = !this._isVisible() ? 44 : horizontal ? 268 : compact ? 180 : 180;
      const minimumHeight = !this._isVisible() ? 44 : horizontal ? 44 : compact ? 88 : 132;
      if (usableWidth < minimumWidth || usableHeight < minimumHeight) { this._below(); return; }
      if (!this._positionOwner && getComputedStyle(camera).position === "static") {
        this._originalPosition = camera.style.position; camera.style.position = "relative"; this._positionOwner = camera;
      }
      this.toggleAttribute("data-compact", compact); this.setAttribute("data-overlay", "");
      const host = camera.getBoundingClientRect(), control = this.getBoundingClientRect();
      // Coordinates are relative to the host padding box, without reparenting the player.
      const left = video.left - host.left - camera.clientLeft + margin;
      const top = video.top - host.top - camera.clientTop + margin;
      this._bounds = {left, top, dx: Math.max(0, usableWidth - control.width), dy: Math.max(0, usableHeight - control.height)};
      this._place();
    }
    _containsFullscreen(element) {
      // The document retargets fullscreenElement to the outermost shadow host.
      while (element.shadowRoot?.fullscreenElement) {
        element = element.shadowRoot.fullscreenElement;
      }
      for (let node = this; node; node = node.assignedSlot || node.parentNode || node.host) {
        if (node === element) return true;
      }
      return false;
    }
    _place() {
      if (!this._bounds) return;
      const b = this._bounds, p = this._preferences;
      const x = b.left + b.dx * p.x, y = b.top + b.dy * p.y;
      this.style.left = `${x}px`; this.style.top = `${y}px`;
      this.toggleAttribute("data-status-below", y - b.top < 40);
    }
    _startDrag(event) {
      if (!this.hasAttribute("data-overlay") || !this._bounds || this._drag || event.button !== 0 || !event.isPrimary) return;
      event.preventDefault(); event.stopPropagation();
      const p = this._preferences;
      this._drag = {id:event.pointerId, startX:event.clientX, startY:event.clientY, x:p.x, y:p.y};
      try { this._handle.setPointerCapture(event.pointerId); } catch (_) { this._drag = null; }
      this._resetIdleTimer();
    }
    _moveDrag(event) {
      if (!this._drag || this._drag.id !== event.pointerId || !this._bounds) return;
      event.preventDefault(); event.stopPropagation();
      const d = this._drag, b = this._bounds;
      if (b.dx > 0) this._preferences.x = clamp(d.x + (event.clientX - d.startX) / b.dx, 0, 1);
      if (b.dy > 0) this._preferences.y = clamp(d.y + (event.clientY - d.startY) / b.dy, 0, 1);
      this._place();
    }
    _endDrag(event, commit) {
      if (!this._drag || this._drag.id !== event.pointerId) return;
      const d = this._drag; this._drag = null;
      if (!commit) { this._preferences.x = d.x; this._preferences.y = d.y; }
      else this._persist();
      try { if (this._handle.hasPointerCapture(d.id)) this._handle.releasePointerCapture(d.id); } catch (_) {}
      this._refreshPreferences(); this._scheduleLayout(); this._resetIdleTimer();
    }
    _cancelDrag() {
      if (this._drag) this._endDrag({pointerId:this._drag.id}, false);
    }
    _updateDisabled() {
      const unavailable = ["unavailable", "unknown"].includes(this._stateObj?.state);
      const waiting = this._stateObj?.attributes?.pan_tilt_ready === false;
      for (const [direction, button] of Object.entries(this._buttons)) {
        const target = this._targets?.[direction];
        const supported = typeof target === "string" && validTarget(target);
        button.hidden = !supported; button.disabled = this._busy || unavailable || waiting || !supported;
      }
    }
    _setStatus(message, error = false) {
      const status = this.shadowRoot.querySelector(".status");
      status.textContent = message; status.classList.toggle("error", error);
    }
    async _press(direction) {
      if (!this._isVisible() || !this._buttons[direction] || this._buttons[direction].disabled || !this._api?.callService) return;
      const generation = this._generation, target = this._targets[direction];
      this._busy = true; this._clearIdleTimer(); this._updateDisabled(); this._setStatus("Moving…");
      try {
        await this._api.callService("button", "press", {entity_id:target});
        if (generation === this._generation) this._setStatus("");
      } catch (err) {
        if (generation === this._generation) this._setStatus(typeof err?.message === "string" ? err.message : "The camera movement command failed. Try again.", true);
      } finally {
        if (generation === this._generation) { this._busy = false; this._updateDisabled(); this._resetIdleTimer(); }
      }
    }
  }
  if (!customElements.get(TAG)) customElements.define(TAG, CameraControls);
  function synchronize(camera) {
    const root = camera.shadowRoot;
    if (!root) return;
    let controls = root.querySelector(TAG);
    const state = camera.stateObj, targets = state?.attributes?.xiaomi_pan_tilt_buttons;
    const api = camera.hass?.callService ? camera.hass : camera._api;
    if (!camera.isConnected || !DIRECTIONS.some(([direction]) => validTarget(targets?.[direction])) || !api?.callService) {
      controls?.remove(); return;
    }
    // Only look at the native player host, never its internal video or stream.
    const player = root.querySelector("ha-camera-player, ha-camera-stream");
    if (!controls) { controls = document.createElement(TAG); root.append(controls); }
    controls.attachCamera(camera, player); controls.setContext(state, api);
  }

  // The dialog can finish its first Lit render before HA loads this module.
  // Visit only the native dialog hosts once. Future renders use the normal hook.
  function synchronizeOpenCameras(root) {
    const hosts = "home-assistant, home-assistant-main, ha-more-info-dialog, ha-more-info-info, more-info-content, more-info-camera";
    for (const host of root.querySelectorAll(hosts)) {
      if (host.localName === "more-info-camera") synchronize(host);
      else if (host.shadowRoot) synchronizeOpenCameras(host.shadowRoot);
    }
  }

  customElements.whenDefined("more-info-camera").then(() => {
    const prototype = customElements.get("more-info-camera").prototype;
    if (prototype[PATCH]) return;
    const originalUpdated = prototype.updated;
    prototype.updated = function (...args) {
      const result = originalUpdated?.apply(this, args);
      synchronize(this); return result;
    };
    Object.defineProperty(prototype, PATCH, {value:true});
    synchronizeOpenCameras(document);
  });
})();
