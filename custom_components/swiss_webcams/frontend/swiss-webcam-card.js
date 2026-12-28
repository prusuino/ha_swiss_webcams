/* =====================================================================
 * Swiss Webcams - dashboard card and dashboard strategy
 * =====================================================================
 * Card:      type: custom:swiss-webcam-card
 *   entity        camera entity (required)
 *   name          label instead of the name of the camera
 *   view          image | panorama | panorama_360 (default: what the camera
 *                 says; "image" shows the picture whole, "panorama" can be
 *                 dragged from end to end, "panorama_360" all around)
 *   aspect_ratio  e.g. "16:9" (default), "21:9", "4:3"
 *   refresh       seconds between two looks for a new picture (default 120)
 *
 * A tap opens the picture full screen; another tap, the cross, Escape or
 * the back button closes it. The arrow keys move a panorama.
 *
 * Strategy:  strategy: { type: custom:swiss-webcams }
 *   one card for every camera of the integration
 *
 * The picture is asked for in the height it is shown in. Home Assistant
 * scales it, so a phone does not load the full size of a panorama.
 * ===================================================================== */
(() => {
  const DOMAIN = "swiss_webcams";
  const VIEWS = ["image", "panorama", "panorama_360"];
  const STEP = 0.4; // of the visible width, per press of an arrow
  const TAP_PX = 8;

  const TEXTS = {
    en: {
      left: "Move left", right: "Move right", close: "Close", open: "Open full screen",
      missing: "Camera not found", unavailable: "No picture at the moment",
      none: "No webcams yet. Add some under **Settings → Devices & services → Swiss Webcams**.",
      entity: "Camera", name: "Name", view: "Kind of picture", aspect_ratio: "Aspect ratio", refresh: "Look for a new picture every",
      image: "Ordinary picture", panorama: "Panorama", panorama_360: "360° panorama",
    },
    de: {
      left: "Nach links", right: "Nach rechts", close: "Schliessen", open: "Im Vollbild öffnen",
      missing: "Kamera nicht gefunden", unavailable: "Im Moment kein Bild",
      none: "Noch keine Webcams. Füge welche hinzu unter **Einstellungen → Geräte & Dienste → Swiss Webcams**.",
      entity: "Kamera", name: "Name", view: "Art des Bilds", aspect_ratio: "Seitenverhältnis", refresh: "Nach neuem Bild schauen alle",
      image: "Normales Bild", panorama: "Panorama", panorama_360: "360°-Panorama",
    },
    fr: {
      left: "Vers la gauche", right: "Vers la droite", close: "Fermer", open: "Ouvrir en plein écran",
      missing: "Caméra introuvable", unavailable: "Pas d'image pour le moment",
      none: "Aucune webcam. Ajoutez-en sous **Paramètres → Appareils et services → Swiss Webcams**.",
      entity: "Caméra", name: "Nom", view: "Type d'image", aspect_ratio: "Format", refresh: "Chercher une nouvelle image toutes les",
      image: "Image ordinaire", panorama: "Panorama", panorama_360: "Panorama à 360°",
    },
    it: {
      left: "Verso sinistra", right: "Verso destra", close: "Chiudi", open: "Apri a schermo intero",
      missing: "Camera non trovata", unavailable: "Nessuna immagine al momento",
      none: "Ancora nessuna webcam. Aggiungine in **Impostazioni → Dispositivi e servizi → Swiss Webcams**.",
      entity: "Camera", name: "Nome", view: "Tipo di immagine", aspect_ratio: "Proporzioni", refresh: "Cerca una nuova immagine ogni",
      image: "Immagine normale", panorama: "Panorama", panorama_360: "Panorama a 360°",
    },
  };
  const text = (hass, key) => {
    const language = String((hass && hass.language) || document.documentElement.lang || "en").split("-")[0];
    return (TEXTS[language] || TEXTS.en)[key] || TEXTS.en[key];
  };

  const STYLE = `
    .stage { position: absolute; inset: 0; overflow: hidden; background: #000;
             touch-action: pan-y; cursor: grab; user-select: none; outline: none; }
    .stage.whole { cursor: zoom-in; }
    .stage.dragging { cursor: grabbing; }
    .stage:focus-visible { box-shadow: inset 0 0 0 3px var(--primary-color, #03a9f4); }
    .strip { position: absolute; inset: 0; background-size: auto 100%; background-repeat: no-repeat; }
    .round .strip { background-repeat: repeat-x; }
    .whole .strip { background-size: contain; background-position: center; }
    .strip.smooth { transition: background-position 0.35s ease-out; }
    .foot { position: absolute; left: 0; right: 0; bottom: 0; padding: 18px 12px 6px; color: #fff;
            display: flex; gap: 8px; align-items: baseline; justify-content: space-between;
            background: linear-gradient(transparent, rgba(0, 0, 0, 0.7)); pointer-events: none; }
    .title { font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .source { font-size: 11px; opacity: 0.9; text-align: right; flex-shrink: 0; max-width: 60%; }
    .note { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
            color: #fff; font-size: 14px; padding: 16px; text-align: center; pointer-events: none; }
    button { position: absolute; border: none; color: #fff; background: rgba(0, 0, 0, 0.4);
             cursor: pointer; border-radius: 8px; padding: 0; line-height: 1; }
    button:hover, button:focus-visible { background: rgba(0, 0, 0, 0.65); }
    .left, .right { top: 50%; transform: translateY(-50%); width: 36px; height: 56px; font-size: 28px; }
    .left { left: 8px; }
    .right { right: 8px; }
    .whole .left, .whole .right { display: none; }
    [hidden] { display: none !important; }`;

  const element = (tag, className) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    return node;
  };

  /* One picture that can be moved. Used by the card and by the full screen. */
  class Stage {
    constructor(onTap) {
      this.offset = 0; // of the left end of the picture, in px (0 or less)
      this.ratio = 0; // width / height of the picture
      this.view = "image";
      this.node = element("div", "stage whole");
      this.node.tabIndex = 0;
      this.node.setAttribute("role", "button");
      this.strip = element("div", "strip");
      this.foot = element("div", "foot");
      this.title = element("span", "title");
      this.source = element("span", "source");
      this.foot.append(this.title, this.source);
      this.left = this._arrow("left", "\u2039", -STEP);
      this.right = this._arrow("right", "\u203a", STEP);
      this.note = element("div", "note");
      this.note.hidden = true;
      this.node.append(this.strip, this.foot, this.left, this.right, this.note);
      this._listen(onTap);
    }

    _arrow(name, sign, step) {
      const button = element("button", name);
      button.type = "button";
      button.textContent = sign;
      button.addEventListener("click", (ev) => {
        ev.stopPropagation();
        this.move(step);
      });
      return button;
    }

    _listen(onTap) {
      let drag = null;
      this.node.addEventListener("pointerdown", (ev) => {
        if (ev.target.tagName === "BUTTON" || (ev.pointerType === "mouse" && ev.button !== 0)) return;
        drag = { x: ev.clientX, y: ev.clientY, start: this.offset, moved: false };
        this.strip.classList.remove("smooth");
        this.node.setPointerCapture(ev.pointerId);
        this.node.classList.add("dragging");
      });
      this.node.addEventListener("pointermove", (ev) => {
        if (!drag) return;
        if (Math.abs(ev.clientX - drag.x) > TAP_PX || Math.abs(ev.clientY - drag.y) > TAP_PX) drag.moved = true;
        if (this.view === "image") return;
        this.offset = drag.start + ev.clientX - drag.x;
        this.place();
      });
      const end = (tap) => {
        this.node.classList.remove("dragging");
        const wasTap = tap && drag && !drag.moved;
        drag = null;
        if (wasTap) onTap();
      };
      this.node.addEventListener("pointerup", () => end(true));
      this.node.addEventListener("pointercancel", () => end(false));
      this.node.addEventListener("keydown", (ev) => {
        if (ev.target !== this.node) return;
        if (ev.key === "ArrowLeft") this.move(-STEP);
        else if (ev.key === "ArrowRight") this.move(STEP);
        else if (ev.key === "Enter" || ev.key === " ") onTap();
        else return;
        ev.preventDefault();
      });
    }

    label(hass, action) {
      this.left.title = text(hass, "left");
      this.right.title = text(hass, "right");
      this.left.setAttribute("aria-label", this.left.title);
      this.right.setAttribute("aria-label", this.right.title);
      this.node.setAttribute("aria-label", `${this.title.textContent}: ${text(hass, action)}`);
    }

    show(view) {
      this.view = view;
      this.node.classList.toggle("whole", view === "image");
      this.node.classList.toggle("round", view === "panorama_360");
      this.place();
    }

    /* width / height of the picture; the first one starts in its middle. */
    set(url, ratio) {
      const first = !this.ratio;
      this.ratio = ratio;
      this.strip.style.backgroundImage = `url("${url}")`;
      if (first && this.view === "panorama") this.offset = (this.node.clientWidth - this.length) / 2;
      this.place();
    }

    get length() {
      return this.ratio * this.node.clientHeight;
    }

    move(step) {
      if (this.view === "image") return;
      this.strip.classList.add("smooth");
      this.offset -= this.node.clientWidth * step;
      this.place();
    }

    place() {
      if (this.view === "image") {
        this.strip.style.backgroundPositionX = "";
        return;
      }
      const spare = this.length - this.node.clientWidth;
      if (this.view === "panorama" && this.ratio) {
        // narrower than the card: in the middle; else never past an end
        this.offset = spare <= 0 ? -spare / 2 : Math.min(0, Math.max(-spare, this.offset));
        this.left.hidden = spare <= 0 || this.offset >= -1;
        this.right.hidden = spare <= 0 || this.offset <= -spare + 1;
      } else {
        this.left.hidden = this.right.hidden = false;
      }
      this.strip.style.backgroundPositionX = `${this.offset}px`;
    }
  }

  /* The picture in the size it is needed in, through Home Assistant. */
  const pictureUrl = (base, height) => {
    const wanted = Math.max(100, Math.ceil(height * (window.devicePixelRatio || 1)));
    const joint = base.includes("?") ? "&" : "?";
    return `${base}${joint}width=${wanted}&height=${wanted}&_=${Date.now()}`;
  };
  const load = (url) =>
    new Promise((resolve, reject) => {
      const image = new Image();
      image.onload = () => resolve(image.naturalWidth / image.naturalHeight);
      image.onerror = reject;
      image.src = url;
    });

  class SwissWebcamCard extends HTMLElement {
    static getStubConfig(hass, entities) {
      const own = Object.values((hass && hass.entities) || {}).find((e) => e.platform === DOMAIN);
      return { entity: (own && own.entity_id) || (entities || []).find((e) => e.startsWith("camera.")) || "" };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "entity", required: true, selector: { entity: { filter: { domain: "camera" } } } },
          { name: "name", selector: { text: {} } },
          {
            name: "view",
            selector: { select: { mode: "dropdown", options: VIEWS.map((v) => ({ value: v, label: text(null, v) })) } },
          },
          { name: "aspect_ratio", selector: { text: {} } },
          { name: "refresh", selector: { number: { min: 30, max: 3600, mode: "box", unit_of_measurement: "s" } } },
        ],
        computeLabel: (field) => text(null, field.name),
      };
    }

    setConfig(config) {
      if (!config || !config.entity) throw new Error("Please define a camera entity");
      if (config.view !== undefined && !VIEWS.includes(config.view)) {
        throw new Error(`view must be one of ${VIEWS.join(", ")}`);
      }
      const changed = this._config && this._config.entity !== config.entity;
      this._config = config;
      if (!this._stage) this._build();
      const [width, height] = String(config.aspect_ratio || "16:9").split(/[:/]/).map(Number);
      this._frame.style.aspectRatio = width > 0 && height > 0 ? `${width} / ${height}` : "16 / 9";
      if (changed) {
        this._stage.ratio = 0;
        this._stage.strip.style.backgroundImage = "";
      }
      this._restart();
      this._language = undefined; // draw anew with the new options
      if (this._hass) this.hass = this._hass;
      if (changed) this._refresh();
    }

    _build() {
      const root = this.attachShadow({ mode: "open" });
      const style = element("style");
      style.textContent = `${STYLE}
        ha-card { overflow: hidden; height: 100%; }
        .frame { position: relative; width: 100%; }`;
      this._frame = element("div", "frame");
      this._stage = new Stage(() => this._open());
      this._frame.append(this._stage.node);
      const card = element("ha-card");
      card.append(this._frame);
      root.append(style, card);
      this._resize = new ResizeObserver(() => this._stage.place());
    }

    connectedCallback() {
      if (this._stage) this._resize.observe(this._frame);
      this._restart();
      this._refresh();
    }

    disconnectedCallback() {
      clearInterval(this._timer);
      if (this._resize) this._resize.disconnect();
      this._close(true);
    }

    _restart() {
      clearInterval(this._timer);
      if (!this.isConnected || !this._config) return;
      const seconds = Math.max(30, Number(this._config.refresh) || 120);
      this._timer = setInterval(() => {
        if (!document.hidden) this._refresh();
      }, seconds * 1000);
    }

    get _state() {
      return this._hass && this._config && this._hass.states[this._config.entity];
    }

    get _view() {
      if (this._config.view) return this._config.view;
      if (this._config.panorama === false) return "image"; // option of the first versions
      const view = this._state && this._state.attributes.view;
      return VIEWS.includes(view) ? view : "image";
    }

    set hass(hass) {
      const first = !this._hass;
      const before = this._state;
      this._hass = hass;
      if (!this._stage) return;
      const state = this._state;
      if (!first && state === before && this._language === hass.language) return;
      this._language = hass.language;
      const lost = !state || state.state === "unavailable";
      this._stage.note.hidden = !lost;
      this._stage.note.textContent = lost ? text(hass, state ? "unavailable" : "missing") : "";
      this._stage.strip.hidden = lost;
      this._label(this._stage, "open");
      if (this._stage.view !== this._view) this._stage.show(this._view);
      const back = before && before.state === "unavailable" && !lost;
      if (!lost && (first || back || !before)) this._refresh();
      if (this._zoom) this._label(this._zoom.stage, "close");
    }

    _label(stage, action) {
      const state = this._state;
      const attributes = (state && state.attributes) || {};
      stage.title.textContent = this._config.name || attributes.friendly_name || this._config.entity;
      const taken = attributes.picture_time ? new Date(attributes.picture_time) : null;
      const parts = [];
      if (attributes.attribution) parts.push(attributes.attribution);
      if (taken && !Number.isNaN(taken.getTime())) {
        const today = taken.toDateString() === new Date().toDateString();
        parts.push(
          taken.toLocaleString(this._hass.language, {
            hour: "2-digit", minute: "2-digit", ...(today ? {} : { day: "numeric", month: "numeric" }),
          })
        );
      }
      stage.source.textContent = parts.join(" · ");
      stage.label(this._hass, action);
    }

    /* Loaded first and shown when it is there, so the card never goes black. */
    async _refresh() {
      const state = this._state;
      const base = state && state.attributes.entity_picture;
      if (!base || state.state === "unavailable" || !this.isConnected) return;
      const entity = this._config.entity;
      const zoom = this._zoom;
      const url = pictureUrl(base, (zoom ? zoom.stage.node : this._frame).clientHeight);
      try {
        const ratio = await load(url);
        if (entity !== this._config.entity) return;
        this._stage.set(url, ratio);
        if (zoom && zoom === this._zoom) zoom.stage.set(url, ratio);
        this._last = { url, ratio };
      } catch (err) {
        // the last picture stays; the state of the camera tells if it is gone
      }
    }

    /* Full screen. It hangs on the body so that no dashboard container can cut
     * it off; an entry in the history lets the back button close it. */
    _open() {
      if (this._zoom || !this._last || !this._state || this._state.state === "unavailable") return;
      const host = element("div");
      host.style.cssText = "position:fixed;inset:0;z-index:2147483000;";
      const root = host.attachShadow({ mode: "open" });
      const style = element("style");
      style.textContent = `${STYLE}
        .stage { touch-action: none; }
        .stage.whole { cursor: zoom-out; }
        .foot { padding: 28px 16px calc(10px + env(safe-area-inset-bottom)); }
        .title { font: 16px sans-serif; }
        .source { font: 12px sans-serif; }
        .left, .right { width: 48px; height: 72px; font-size: 36px; }
        .close { top: calc(12px + env(safe-area-inset-top)); right: 12px; width: 48px; height: 48px; font-size: 22px; }`;
      const stage = new Stage(() => this._close());
      const close = element("button", "close");
      close.type = "button";
      close.textContent = "\u2715";
      close.title = text(this._hass, "close");
      close.setAttribute("aria-label", close.title);
      close.addEventListener("click", () => this._close());
      stage.node.setAttribute("role", "dialog");
      stage.node.append(close);
      root.append(style, stage.node);
      document.body.append(host);
      this._label(stage, "close");
      stage.show(this._view);
      // begin at the part the card is showing
      stage.set(this._last.url, this._last.ratio);
      const small = this._stage.node;
      const middle = (small.clientWidth / 2 - this._stage.offset) / (small.clientHeight || 1);
      stage.offset = stage.node.clientWidth / 2 - middle * stage.node.clientHeight;
      stage.place();
      const onKey = (ev) => {
        if (ev.key === "Escape") this._close();
      };
      const onPop = () => this._close(true);
      const onSize = () => stage.place();
      window.addEventListener("keydown", onKey);
      window.addEventListener("popstate", onPop);
      window.addEventListener("resize", onSize);
      history.pushState({ swissWebcam: true }, "");
      this._zoom = { host, stage, onKey, onPop, onSize };
      stage.node.focus({ preventScroll: true });
      this._refresh(); // in the size of the screen
    }

    _close(fromHistory) {
      const zoom = this._zoom;
      if (!zoom) return;
      this._zoom = null;
      window.removeEventListener("keydown", zoom.onKey);
      window.removeEventListener("popstate", zoom.onPop);
      window.removeEventListener("resize", zoom.onSize);
      zoom.host.remove();
      if (!fromHistory && history.state && history.state.swissWebcam) history.back();
    }

    getCardSize() {
      return 5;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6, rows: "auto" };
    }
  }

  /* A dashboard with one card per camera, made anew on every load. */
  const cameraCards = async (hass) => {
    const entries = await hass.callWS({ type: "config/entity_registry/list" });
    const name = (id) => (hass.states[id] && hass.states[id].attributes.friendly_name) || id;
    return entries
      .filter((e) => e.platform === DOMAIN && !e.disabled_by && !e.hidden_by && hass.states[e.entity_id])
      .map((e) => e.entity_id)
      .sort((a, b) => name(a).localeCompare(name(b)))
      .map((entity) => ({ type: "custom:swiss-webcam-card", entity, grid_options: { columns: 12, rows: "auto" } }));
  };
  const buildView = async (config, hass) => {
    const cards = await cameraCards(hass);
    const columns = Number(config && config.max_columns);
    return {
      title: (config && config.title) || "Webcams",
      path: "webcams",
      icon: "mdi:webcam",
      type: "sections",
      max_columns: columns > 0 ? columns : 2,
      sections: cards.length
        ? cards.map((card) => ({ type: "grid", cards: [card] }))
        : [{ type: "grid", cards: [{ type: "markdown", content: text(hass, "none") }] }],
    };
  };
  class DashboardStrategy extends HTMLElement {
    static getCreateSuggestions() {
      return { title: "Webcams", icon: "mdi:webcam" };
    }
    static async generate(config, hass) {
      const view = await buildView(config, hass);
      return { title: view.title, views: [view] };
    }
  }
  class ViewStrategy extends HTMLElement {
    static generate(config, hass) {
      return buildView(config, hass);
    }
  }

  const define = (name, type) => {
    if (!customElements.get(name)) customElements.define(name, type);
  };
  define("swiss-webcam-card", SwissWebcamCard);
  define("ll-strategy-dashboard-swiss-webcams", DashboardStrategy);
  define("ll-strategy-view-swiss-webcams", ViewStrategy);

  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === "swiss-webcam-card")) {
    window.customCards.push({
      type: "swiss-webcam-card",
      name: "Swiss Webcam Card",
      description: "A webcam picture or panorama to drag, with full screen",
      preview: true,
      documentationURL: "https://github.com/prusuino/ha_swiss_webcams#the-card",
    });
  }
  window.customStrategies = window.customStrategies || [];
  if (!window.customStrategies.some((s) => s.type === "swiss-webcams")) {
    window.customStrategies.push({
      type: "swiss-webcams",
      strategyType: "dashboard",
      name: "Swiss Webcams",
      description: "One card for every webcam of the integration",
    });
  }
})();
