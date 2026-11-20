/* Galerie : arborescence, import, catalogue interactif, visionneuse. */
"use strict";

(function () {
  const VIEW_KEY = "prisme:vue";

  const state = {
    tree: [],
    libraryTotal: 0,
    uncategorized: 0,
    viewTotal: 0,
    category: "all",
    term: "",
    sort: "recent",
    page: 1,
    perPage: 48,
    photos: [],
    hasMore: false,
    selection: new Set(),
    view: localStorage.getItem(VIEW_KEY) || "grid",
    lightbox: -1,
  };

  const dom = {
    tree: document.getElementById("tree"),
    grid: document.getElementById("grid"),
    empty: document.getElementById("empty-state"),
    breadcrumb: document.getElementById("breadcrumb"),
    title: document.getElementById("category-title"),
    meta: document.getElementById("category-meta"),
    summary: document.getElementById("library-summary"),
    selectionBar: document.getElementById("selection-bar"),
    selectionCount: document.getElementById("selection-count"),
    loadMore: document.getElementById("load-more"),
    dropzone: document.getElementById("dropzone"),
    uploadStatus: document.getElementById("upload-status"),
    fileInput: document.getElementById("file-input"),
    searchBox: document.getElementById("search-box"),
    sortSelect: document.getElementById("sort-select"),
    categoryForm: document.getElementById("category-form"),
    categoryName: document.getElementById("category-name"),
    categoryParentHint: document.getElementById("category-parent-hint"),
    moveModal: document.getElementById("move-modal"),
    moveTarget: document.getElementById("move-target"),
  };

  const lightbox = {
    root: document.getElementById("lightbox"),
    image: document.getElementById("lightbox-image"),
    caption: document.getElementById("lightbox-caption"),
    counter: document.getElementById("lightbox-counter"),
    open: document.getElementById("lightbox-open"),
  };

  /* --- arborescence ------------------------------------------------------ */
  function flatten(nodes, depth, out) {
    const list = out || [];
    (nodes || []).forEach((node) => {
      list.push({ id: node.id, name: node.name, parent_id: node.parent_id, photo_count: node.photo_count, depth: depth || 0 });
      flatten(node.children, (depth || 0) + 1, list);
    });
    return list;
  }

  function findCategory(id) {
    return flatten(state.tree).find((node) => String(node.id) === String(id)) || null;
  }

  function categoryPath(id) {
    const names = [];
    let current = findCategory(id);
    let guard = 0;
    while (current && guard < 40) {
      names.unshift(current.name);
      current = current.parent_id ? flatten(state.tree).find((node) => node.id === current.parent_id) : null;
      guard += 1;
    }
    return names;
  }

  function treeRow(node, depth) {
    const active = String(state.category) === String(node.id);
    const tools =
      node.id === "all" || node.id === "none"
        ? null
        : h(
            "div",
            { class: "tree-tools" },
            h("button", { type: "button", class: "icon-btn", title: "Renommer", dataset: { action: "rename", id: node.id } }, "✎"),
            h("button", { type: "button", class: "icon-btn is-danger", title: "Supprimer", dataset: { action: "delete", id: node.id } }, "×")
          );
    return h(
      "div",
      { class: "tree-row" + (active ? " is-active" : ""), style: "--depth:" + depth },
      h(
        "button",
        { type: "button", class: "tree-link", dataset: { category: node.id } },
        h("span", { class: "tree-name", text: node.name }),
        h("span", { class: "tree-count", text: node.photo_count || 0 })
      ),
      tools
    );
  }

  function renderTree() {
    dom.tree.replaceChildren();
    dom.tree.append(treeRow({ id: "all", name: "Toutes les images", photo_count: state.libraryTotal }, 0));
    const walk = (list, depth) =>
      (list || []).forEach((node) => {
        dom.tree.append(treeRow(node, depth));
        walk(node.children, depth + 1);
      });
    walk(state.tree, 0);
    dom.tree.append(treeRow({ id: "none", name: "Non classées", photo_count: state.uncategorized }, 0));
  }

  function renderHeading() {
    let title = "Toutes les images";
    let path = [];
    if (state.category === "none") {
      title = "Non classées";
      path = ["Non classées"];
    } else if (state.category !== "all") {
      const names = categoryPath(state.category);
      if (names.length) {
        title = names[names.length - 1];
        path = ["Galerie"].concat(names);
      }
    }
    dom.breadcrumb.textContent = path.length ? path.join(" / ") : "Galerie";
    dom.title.textContent = title;
    dom.meta.textContent = state.viewTotal + " image" + (state.viewTotal > 1 ? "s" : "") + " dans cette vue";
    dom.summary.textContent =
      state.libraryTotal + " image" + (state.libraryTotal > 1 ? "s" : "") + " · " + state.tree.length + " catégorie" + (state.tree.length > 1 ? "s" : "") + " racine";
    dom.categoryParentHint.hidden = true;
    if (state.category !== "all" && state.category !== "none") {
      const category = findCategory(state.category);
      if (category) {
        dom.categoryParentHint.textContent = "Sous-catégorie de « " + category.name + " ».";
        dom.categoryParentHint.hidden = false;
      }
    }
  }

  /* --- affichage --------------------------------------------------------- */
  function applyView() {
    dom.grid.classList.toggle("view-catalogue", state.view === "catalogue");
    dom.grid.classList.toggle("view-grid", state.view !== "catalogue");
    document.querySelectorAll("[data-view]").forEach((button) => {
      button.classList.toggle("is-active", button.dataset.view === state.view);
    });
  }

  function photoCard(photo, index) {
    const selected = state.selection.has(photo.id);
    return h(
      "article",
      { class: "photo-card" + (selected ? " is-selected" : ""), dataset: { id: photo.id }, style: "--i:" + Math.min(index, 22) },
      h(
        "div",
        { class: "card-media" },
        h(
          "a",
          { href: "/image/" + photo.id, dataset: { lightbox: String(index) } },
          h("img", { src: photo.thumb, alt: photo.name, loading: "lazy" })
        ),
        h(
          "label",
          { class: "card-check", title: "Sélectionner" },
          h("input", { type: "checkbox", checked: selected, dataset: { select: photo.id }, "aria-label": "Sélectionner " + photo.name })
        ),
        h(
          "div",
          { class: "card-actions" },
          h("a", { class: "mini-link", href: photo.download, title: "Télécharger" }, icon("download", 13)),
          h("button", { type: "button", class: "icon-btn is-danger", title: "Supprimer", dataset: { action: "delete-photo", id: photo.id } }, icon("trash", 13))
        )
      ),
      h(
        "div",
        { class: "card-body" },
        h("a", { class: "card-title", href: "/image/" + photo.id, text: photo.name }),
        h("p", { class: "card-meta", text: photo.width + " × " + photo.height + " · " + fmtSize(photo.size) })
      )
    );
  }

  function renderGrid() {
    dom.grid.replaceChildren();
    state.photos.forEach((photo, index) => dom.grid.append(photoCard(photo, index)));
    dom.empty.hidden = state.photos.length !== 0;
    dom.loadMore.hidden = !state.hasMore;
    applyView();
    updateSelectionBar();
  }

  function updateSelectionBar() {
    const count = state.selection.size;
    dom.selectionBar.hidden = count === 0;
    dom.selectionCount.textContent = count + " sélectionnée" + (count > 1 ? "s" : "");
  }

  /* --- visionneuse ------------------------------------------------------- */
  function openLightbox(index) {
    if (!state.photos.length) return;
    state.lightbox = (index + state.photos.length) % state.photos.length;
    const photo = state.photos[state.lightbox];
    lightbox.image.src = photo.url;
    lightbox.image.alt = photo.name;
    lightbox.caption.textContent = photo.name;
    lightbox.counter.textContent = state.lightbox + 1 + " / " + state.photos.length;
    lightbox.open.href = "/image/" + photo.id;
    lightbox.root.hidden = false;
    document.body.classList.add("is-locked");
  }

  function closeLightbox() {
    lightbox.root.hidden = true;
    state.lightbox = -1;
    document.body.classList.remove("is-locked");
  }

  function stepLightbox(delta) {
    if (state.lightbox < 0) return;
    openLightbox(state.lightbox + delta);
  }

  /* --- chargements ------------------------------------------------------- */
  async function loadCategories() {
    const data = await API.get("/api/categories");
    state.tree = data.tree;
    state.libraryTotal = data.total;
    state.uncategorized = data.uncategorized;
    renderTree();
    renderHeading();
  }

  async function loadPhotos(reset) {
    if (reset) {
      state.page = 1;
      state.photos = [];
    }
    const params = new URLSearchParams({
      category_id: state.category,
      page: String(state.page),
      per_page: String(state.perPage),
      sort: state.sort,
    });
    if (state.term) params.set("q", state.term);

    const data = await API.get("/api/images?" + params.toString());
    state.photos = reset ? data.images : state.photos.concat(data.images);
    state.viewTotal = data.total;
    state.hasMore = data.has_more;
    renderGrid();
    renderHeading();
  }

  async function refresh() {
    await loadCategories();
    await loadPhotos(true);
  }

  /* --- import ------------------------------------------------------------ */
  async function upload(files) {
    const list = Array.from(files || []).filter((file) => file.type.indexOf("image/") === 0);
    if (!list.length) {
      toast("Aucun fichier image dans la sélection.", "error");
      return;
    }

    const form = new FormData();
    list.forEach((file) => form.append("files", file));
    if (state.category !== "all" && state.category !== "none") {
      form.append("category_id", state.category);
    }

    dom.uploadStatus.hidden = false;
    dom.uploadStatus.textContent =
      "Envoi de " + list.length + " image" + (list.length > 1 ? "s" : "") + " et calcul des descripteurs…";
    try {
      const data = await API.postForm("/api/images", form);
      toast(data.images.length + " image" + (data.images.length > 1 ? "s" : "") + " ajoutée" + (data.images.length > 1 ? "s" : "") + ".");
      if (data.errors && data.errors.length) {
        toast(data.errors.length + " fichier(s) ignoré(s) : " + data.errors[0].error, "error");
      }
      await refresh();
    } catch (error) {
      toast(error.message, "error");
    } finally {
      dom.uploadStatus.hidden = true;
    }
  }

  /* --- catégories -------------------------------------------------------- */
  async function createCategory(name) {
    const parent = state.category !== "all" && state.category !== "none" ? Number(state.category) : null;
    const data = await API.post("/api/categories", { name, parent_id: parent });
    state.category = String(data.category.id);
    await refresh();
    toast("Catégorie « " + data.category.name + " » créée.");
  }

  async function renameCategory(id) {
    const category = findCategory(id);
    if (!category) return;
    const name = window.prompt("Nouveau nom de la catégorie :", category.name);
    if (!name || name.trim() === category.name) return;
    try {
      await API.patch("/api/categories/" + id, { name: name.trim() });
      await refresh();
      toast("Catégorie renommée.");
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function deleteCategory(id) {
    const category = findCategory(id);
    if (!category) return;
    const confirmed = window.confirm(
      "Supprimer la catégorie « " + category.name + " » ?\nLes images et les sous-catégories remontent d'un niveau."
    );
    if (!confirmed) return;
    try {
      await API.remove("/api/categories/" + id);
      if (String(state.category) === String(id)) state.category = "all";
      await refresh();
      toast("Catégorie supprimée.");
    } catch (error) {
      toast(error.message, "error");
    }
  }

  /* --- sélection --------------------------------------------------------- */
  function deleteSelection() {
    if (!state.selection.size) return;
    const confirmed = window.confirm(
      "Supprimer définitivement " + state.selection.size + " image" + (state.selection.size > 1 ? "s" : "") + " ?"
    );
    if (!confirmed) return;
    API.remove("/api/images", { ids: Array.from(state.selection) })
      .then(async (data) => {
        state.selection.clear();
        await refresh();
        toast(data.deleted + " image(s) supprimée(s).");
      })
      .catch((error) => toast(error.message, "error"));
  }

  function openMoveModal() {
    dom.moveTarget.replaceChildren(h("option", { value: "none", text: "Non classées" }));
    flatten(state.tree).forEach((node) => {
      dom.moveTarget.append(h("option", { value: String(node.id), text: "— ".repeat(node.depth) + node.name }));
    });
    dom.moveTarget.value = state.category !== "all" ? String(state.category) : "none";
    dom.moveModal.hidden = false;
  }

  async function moveSelection() {
    const value = dom.moveTarget.value;
    try {
      await API.patch("/api/images", {
        ids: Array.from(state.selection),
        category_id: value === "none" ? null : Number(value),
      });
      dom.moveModal.hidden = true;
      state.selection.clear();
      await refresh();
      toast("Images déplacées.");
    } catch (error) {
      toast(error.message, "error");
    }
  }

  /* --- événements -------------------------------------------------------- */
  function bindEvents() {
    document.getElementById("upload-button").addEventListener("click", () => dom.fileInput.click());
    dom.fileInput.addEventListener("change", () => {
      upload(dom.fileInput.files);
      dom.fileInput.value = "";
    });

    document.getElementById("new-category").addEventListener("click", () => {
      dom.categoryForm.hidden = false;
      renderHeading();
      dom.categoryName.focus();
    });
    dom.categoryForm.querySelector("[data-cancel]").addEventListener("click", () => {
      dom.categoryForm.hidden = true;
      dom.categoryForm.reset();
    });
    dom.categoryForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const name = dom.categoryName.value.trim();
      if (!name) return;
      try {
        await createCategory(name);
        dom.categoryForm.reset();
        dom.categoryForm.hidden = true;
      } catch (error) {
        toast(error.message, "error");
      }
    });

    dom.tree.addEventListener("click", (event) => {
      const tool = event.target.closest("[data-action]");
      if (tool) {
        event.stopPropagation();
        if (tool.dataset.action === "rename") renameCategory(tool.dataset.id);
        if (tool.dataset.action === "delete") deleteCategory(tool.dataset.id);
        return;
      }
      const link = event.target.closest("[data-category]");
      if (!link) return;
      state.category = String(link.dataset.category);
      state.selection.clear();
      state.term = "";
      dom.searchBox.value = "";
      loadPhotos(true).catch((error) => toast(error.message, "error"));
    });

    document.querySelectorAll("[data-view]").forEach((button) => {
      button.addEventListener("click", () => {
        state.view = button.dataset.view;
        localStorage.setItem(VIEW_KEY, state.view);
        applyView();
      });
    });

    dom.grid.addEventListener("change", (event) => {
      const checkbox = event.target.closest("[data-select]");
      if (!checkbox) return;
      const id = Number(checkbox.dataset.select);
      const card = checkbox.closest(".photo-card");
      if (checkbox.checked) {
        state.selection.add(id);
        card.classList.add("is-selected");
      } else {
        state.selection.delete(id);
        card.classList.remove("is-selected");
      }
      updateSelectionBar();
    });

    dom.grid.addEventListener("click", (event) => {
      const action = event.target.closest("[data-action='delete-photo']");
      if (action) {
        event.preventDefault();
        const id = Number(action.dataset.id);
        if (!window.confirm("Supprimer cette image ?")) return;
        API.remove("/api/images/" + id)
          .then(async () => {
            state.selection.delete(id);
            await refresh();
            toast("Image supprimée.");
          })
          .catch((error) => toast(error.message, "error"));
        return;
      }

      const opener = event.target.closest("[data-lightbox]");
      if (opener) {
        event.preventDefault();
        openLightbox(Number(opener.dataset.lightbox));
      }
    });

    document.getElementById("lightbox-close").addEventListener("click", closeLightbox);
    document.getElementById("lightbox-prev").addEventListener("click", () => stepLightbox(-1));
    document.getElementById("lightbox-next").addEventListener("click", () => stepLightbox(1));
    lightbox.root.addEventListener("click", (event) => {
      if (event.target === lightbox.root) closeLightbox();
    });
    document.addEventListener("keydown", (event) => {
      if (lightbox.root.hidden) return;
      if (event.key === "Escape") closeLightbox();
      if (event.key === "ArrowLeft") stepLightbox(-1);
      if (event.key === "ArrowRight") stepLightbox(1);
    });

    document.getElementById("clear-selection").addEventListener("click", () => {
      state.selection.clear();
      document.querySelectorAll(".photo-card.is-selected").forEach((card) => card.classList.remove("is-selected"));
      document.querySelectorAll("[data-select]").forEach((box) => (box.checked = false));
      updateSelectionBar();
    });
    document.getElementById("delete-selection").addEventListener("click", deleteSelection);
    document.getElementById("download-selection").addEventListener("click", () => {
      if (!state.selection.size) return;
      window.location.href = "/api/images/archive?ids=" + Array.from(state.selection).join(",");
    });
    document.getElementById("move-button").addEventListener("click", openMoveModal);
    document.getElementById("confirm-move").addEventListener("click", moveSelection);

    dom.sortSelect.addEventListener("change", () => {
      state.sort = dom.sortSelect.value;
      loadPhotos(true).catch((error) => toast(error.message, "error"));
    });

    let searchTimer = null;
    dom.searchBox.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.term = dom.searchBox.value.trim();
        loadPhotos(true).catch((error) => toast(error.message, "error"));
      }, 300);
    });

    dom.loadMore.addEventListener("click", () => {
      state.page += 1;
      loadPhotos(false).catch((error) => toast(error.message, "error"));
    });

    let dragDepth = 0;
    dom.dropzone.addEventListener("dragenter", (event) => {
      event.preventDefault();
      dragDepth += 1;
      dom.dropzone.classList.add("is-dragging");
    });
    dom.dropzone.addEventListener("dragover", (event) => event.preventDefault());
    dom.dropzone.addEventListener("dragleave", () => {
      dragDepth -= 1;
      if (dragDepth <= 0) dom.dropzone.classList.remove("is-dragging");
    });
    dom.dropzone.addEventListener("drop", (event) => {
      event.preventDefault();
      dragDepth = 0;
      dom.dropzone.classList.remove("is-dragging");
      upload(event.dataTransfer.files);
    });
  }

  async function start() {
    bindEvents();
    try {
      await loadCategories();
      await loadPhotos(true);
    } catch (error) {
      toast(error.message, "error");
    }
  }

  start();
})();
