/* Helpers communs : appels API, creation de DOM, notifications. */
"use strict";

const API = (function () {
  async function request(url, options) {
    const response = await fetch(url, Object.assign({ credentials: "same-origin" }, options || {}));
    const type = response.headers.get("content-type") || "";
    let data = null;
    if (type.indexOf("application/json") !== -1) {
      data = await response.json();
    }
    if (!response.ok) {
      const message = (data && (data.message || data.error)) || "Erreur " + response.status;
      const error = new Error(message);
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  return {
    get: (url) => request(url),
    post: (url, body) =>
      request(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
      }),
    postForm: (url, form) => request(url, { method: "POST", body: form }),
    patch: (url, body) =>
      request(url, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}),
      }),
    remove: (url, body) =>
      request(url, {
        method: "DELETE",
        headers: body ? { "Content-Type": "application/json" } : {},
        body: body ? JSON.stringify(body) : undefined,
      }),
  };
})();

/** Petit constructeur de DOM, pour eviter les chaines HTML. */
function h(tag, attrs) {
  const node = document.createElement(tag);
  const attributes = attrs || {};
  Object.keys(attributes).forEach((key) => {
    const value = attributes[key];
    if (value === null || value === undefined || value === false) return;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key === "dataset") Object.assign(node.dataset, value);
    else if (key === "style") node.setAttribute("style", value);
    else if (key.slice(0, 2) === "on" && typeof value === "function") {
      node.addEventListener(key.slice(2).toLowerCase(), value);
    } else if (value === true) node.setAttribute(key, "");
    else node.setAttribute(key, value);
  });
  for (let index = 2; index < arguments.length; index += 1) {
    const children = [].concat(arguments[index]);
    children.forEach((child) => {
      if (child === null || child === undefined || child === false) return;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    });
  }
  return node;
}

let toastTimer = null;

function toast(message, kind) {
  const element = document.getElementById("toast");
  if (!element) return;
  element.textContent = message;
  element.classList.toggle("is-error", kind === "error");
  element.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    element.hidden = true;
  }, kind === "error" ? 5200 : 3200);
}

function fmtSize(bytes) {
  const value = Number(bytes) || 0;
  if (value < 1024) return value + " o";
  if (value < 1024 * 1024) return (value / 1024).toFixed(0) + " Ko";
  return (value / (1024 * 1024)).toFixed(1).replace(".", ",") + " Mo";
}

function fmtNumber(value, digits) {
  return Number(value).toFixed(digits === undefined ? 2 : digits).replace(".", ",");
}

/** Icones utilisees par les vues construites en JavaScript (contenu statique). */
const ICON_PATHS = {
  image: '<rect x="3.8" y="4.8" width="16.4" height="14.4" rx="1.4"/><circle cx="8.8" cy="9.6" r="1.5"/><path d="m4.4 16.6 4.3-4.2 3.4 3.3 3.1-3.1 4.6 4.4"/>',
  download: '<path d="M12 4.5v11.2M7.6 11.3 12 15.7l4.4-4.4"/><path d="M4.5 16.2v2.5c0 .7.6 1.3 1.3 1.3h12.4c.7 0 1.3-.6 1.3-1.3v-2.5"/>',
  trash: '<path d="M4.8 6.6h14.4M9.4 6.6V4.9h5.2v1.7M7 6.6l.8 12.1c0 .8.6 1.4 1.4 1.4h5.6c.8 0 1.4-.6 1.4-1.4L17 6.6"/>',
  folder: '<path d="M4 7.2c0-.9.7-1.6 1.6-1.6h3.1l1.8 2.1h7.9c.9 0 1.6.7 1.6 1.6v8.3c0 .9-.7 1.6-1.6 1.6H5.6c-.9 0-1.6-.7-1.6-1.6Z"/>',
};

function icon(name, size) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", size || 15);
  svg.setAttribute("height", size || 15);
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.6");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("icon");
  svg.innerHTML = ICON_PATHS[name] || "";
  return svg;
}

/* Fermeture des fenetres modales (boutons [data-close] et touche Echap). */
document.addEventListener("click", (event) => {
  const closer = event.target.closest("[data-close]");
  if (closer) {
    const modal = closer.closest(".modal");
    if (modal) modal.hidden = true;
  }
  if (event.target.classList.contains("modal")) {
    event.target.hidden = true;
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    document.querySelectorAll(".modal:not([hidden])").forEach((modal) => {
      modal.hidden = true;
    });
  }
});

/* Apparition progressive des blocs marques .reveal. */
function initReveal() {
  const elements = document.querySelectorAll(".reveal");
  if (!elements.length) return;
  if (!("IntersectionObserver" in window)) {
    elements.forEach((element) => element.classList.add("is-in"));
    return;
  }
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-in");
        observer.unobserve(entry.target);
      });
    },
    { threshold: 0.12, rootMargin: "0px 0px -60px 0px" }
  );
  elements.forEach((element) => observer.observe(element));
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initReveal);
} else {
  initReveal();
}
