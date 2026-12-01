/* Recherche simple et retour de pertinence (Query Vector Modification). */
"use strict";

(function () {
  const BLOCKS = [
    ["color_histogram", "Histogramme de couleur", 0.15],
    ["color_moments", "Moments de couleur", 0.05],
    ["dominant_colors", "Couleurs dominantes", 0.05],
    ["glcm", "Texture (co-occurrence)", 0.35],
    ["lbp", "Texture (LBP)", 0.4],
  ];

  const state = {
    query: null, // { kind: "photo"|"file", id, name, thumb, url, file }
    session: null,
    round: 0,
    total: 0,
    relevant: new Set(),
    irrelevant: new Set(),
    busy: false,
  };

  const dom = {
    preview: document.getElementById("query-preview"),
    fileInput: document.getElementById("query-file"),
    weightRows: document.getElementById("weight-rows"),
    status: document.getElementById("search-status"),
    resultsGrid: document.getElementById("results-grid"),
    resultsEmpty: document.getElementById("results-empty"),
    resultsTitle: document.getElementById("results-title"),
    resultsMeta: document.getElementById("results-meta"),
    roundBadge: document.getElementById("round-badge"),
    feedbackPanel: document.getElementById("feedback-panel"),
    resetButton: document.getElementById("reset-search"),
    pickerModal: document.getElementById("picker-modal"),
    pickerGrid: document.getElementById("picker-grid"),
    pickerStatus: document.getElementById("picker-status"),
    pickerCategory: document.getElementById("picker-category"),
    pickerTerm: document.getElementById("picker-term"),
    pickerMore: document.getElementById("picker-more"),
  };

  /* --- poids -------------------------------------------------------------- */
  function buildWeightRows() {
    BLOCKS.forEach(([key, label, value]) => {
      const slider = h("input", { type: "range", min: "0", max: "1", step: "0.05", value: String(value), dataset: { block: key }, id: "w-" + key });
      const output = h("output", { text: fmtNumber(value, 2) });
      slider.addEventListener("input", () => {
        output.textContent = fmtNumber(Number(slider.value), 2);
      });
      dom.weightRows.append(
        h("div", { class: "weight-row" }, h("label", { for: "w-" + key, text: label }), slider, output)
      );
    });
  }

  function collectWeights() {
    const weights = {};
    dom.weightRows.querySelectorAll("[data-block]").forEach((slider) => {
      weights[slider.dataset.block] = Number(slider.value);
    });
    return weights;
  }

  /* --- image de référence -------------------------------------------------- */
  function renderPreview() {
    if (!state.query) {
      dom.preview.replaceChildren(h("p", { class: "hint", text: "Aucune image de référence" }));
      return;
    }
    dom.preview.replaceChildren(
      h("img", { src: state.query.thumb || state.query.url, alt: state.query.name }),
      h("p", { class: "hint", text: state.query.name })
    );
  }

  /* Sélecteur : filtre par catégorie (et sous-catégories), par nom, pagination. */
  const picker = { page: 0, loading: false, categoriesLoaded: false, timer: null };

  function selectQuery(photo) {
    state.query = { kind: "photo", id: photo.id, name: photo.name, thumb: photo.thumb };
    dom.pickerModal.hidden = true;
    renderPreview();
    clearResults();
    dom.status.textContent = "Image de référence choisie. Lancez la recherche.";
  }

  async function loadPickerCategories() {
    if (picker.categoriesLoaded) return;
    try {
      const data = await API.get("/api/categories");
      const add = (nodes, depth) => {
        nodes.forEach((node) => {
          const prefix = depth ? "  ".repeat(depth) + "└ " : "";
          dom.pickerCategory.append(
            h("option", { value: String(node.id), text: prefix + node.name + " (" + node.photo_count + ")" })
          );
          add(node.children || [], depth + 1);
        });
      };
      add(data.tree || [], 0);
      if (data.uncategorized) {
        dom.pickerCategory.append(h("option", { value: "none", text: "Non classées (" + data.uncategorized + ")" }));
      }
      picker.categoriesLoaded = true;
    } catch (error) {
      /* le filtre reste sur « Toutes les catégories » */
    }
  }

  async function loadPickerPage(reset) {
    if (picker.loading) return;
    picker.loading = true;
    if (reset) {
      picker.page = 0;
      dom.pickerGrid.replaceChildren();
    }
    dom.pickerStatus.hidden = false;
    dom.pickerStatus.textContent = "Chargement…";
    dom.pickerMore.hidden = true;

    const params = new URLSearchParams({
      per_page: "60",
      page: String(picker.page + 1),
      sort: "name",
      category_id: dom.pickerCategory.value,
      recursive: "1",
    });
    const term = dom.pickerTerm.value.trim();
    if (term) params.set("q", term);

    try {
      const data = await API.get("/api/images?" + params.toString());
      picker.page += 1;
      data.images.forEach((photo) => {
        dom.pickerGrid.append(
          h(
            "button",
            { type: "button", title: photo.name, onclick: () => selectQuery(photo) },
            h("img", { src: photo.thumb, alt: photo.name, loading: "lazy" })
          )
        );
      });
      if (!data.total) {
        dom.pickerStatus.textContent = term || dom.pickerCategory.value !== "all"
          ? "Aucune image ne correspond à ce filtre."
          : "La galerie est vide : importez d'abord des images.";
      } else {
        const shown = dom.pickerGrid.children.length;
        dom.pickerStatus.textContent = shown + " image(s) affichée(s) sur " + data.total;
      }
      dom.pickerMore.hidden = !data.has_more;
    } catch (error) {
      dom.pickerStatus.textContent = error.message;
    } finally {
      picker.loading = false;
    }
  }

  async function openPicker() {
    dom.pickerModal.hidden = false;
    await loadPickerCategories();
    loadPickerPage(true);
  }

  /* /recherche?image=<id> : image de référence choisie depuis la fiche image */
  async function preselectFromUrl() {
    const id = Number(new URLSearchParams(window.location.search).get("image"));
    if (!id) return;
    try {
      const data = await API.get("/api/images/" + id);
      selectQuery(data.image);
      runSearch();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  /* --- résultats ----------------------------------------------------------- */
  function resultCard(item) {
    const photo = item.image;
    const card = h(
      "article",
      { class: "result-card", dataset: { id: photo.id } },
      h(
        "div",
        { class: "result-media" },
        h("a", { href: "/image/" + photo.id }, h("img", { src: photo.thumb, alt: photo.name, loading: "lazy" })),
        h("span", { class: "score", text: fmtNumber(item.score, 1) + " %" })
      ),
      h(
        "div",
        { class: "result-body" },
        h("a", { class: "card-title", href: "/image/" + photo.id, text: photo.name }),
        h(
          "div",
          { class: "judge" },
          h("button", { type: "button", class: "chip", dataset: { judge: "relevant", id: photo.id } }, "pertinente"),
          h("button", { type: "button", class: "chip", dataset: { judge: "irrelevant", id: photo.id } }, "hors sujet")
        )
      )
    );
    return card;
  }

  function renderJudgeState() {
    dom.resultsGrid.querySelectorAll(".result-card").forEach((card) => {
      const id = Number(card.dataset.id);
      card.classList.toggle("is-relevant", state.relevant.has(id));
      card.classList.toggle("is-irrelevant", state.irrelevant.has(id));
      card.querySelectorAll("[data-judge]").forEach((chip) => {
        const on = chip.dataset.judge === "relevant" ? state.relevant.has(id) : state.irrelevant.has(id);
        chip.classList.toggle("is-on", on);
      });
    });
  }

  function applyResults(data) {
    state.session = data.session_id;
    state.round = data.round;
    state.total = data.results.length;
    state.relevant.clear();
    state.irrelevant.clear();

    dom.resultsGrid.replaceChildren();
    data.results.forEach((item) => dom.resultsGrid.append(resultCard(item)));
    dom.resultsEmpty.hidden = data.results.length !== 0;
    dom.resultsEmpty.textContent = data.results.length ? "" : "Aucune image comparable dans la galerie.";

    dom.resultsTitle.textContent = data.results.length + " image" + (data.results.length > 1 ? "s" : "") + " proche" + (data.results.length > 1 ? "s" : "");
    dom.resultsMeta.textContent = "Requête : " + data.query.label + " · poids des descripteurs appliqués";
    dom.roundBadge.hidden = false;
    dom.roundBadge.textContent = "Tour " + data.round;
    dom.feedbackPanel.hidden = data.results.length === 0;
    dom.resetButton.hidden = false;
  }

  function clearResults() {
    state.session = null;
    state.round = 0;
    state.total = 0;
    state.relevant.clear();
    state.irrelevant.clear();
    dom.resultsGrid.replaceChildren();
    dom.resultsEmpty.hidden = false;
    dom.resultsEmpty.textContent = "Les résultats s'afficheront ici.";
    dom.resultsTitle.textContent = "Aucune recherche";
    dom.resultsMeta.textContent = "";
    dom.roundBadge.hidden = true;
    dom.feedbackPanel.hidden = true;
    dom.resetButton.hidden = true;
    dom.status.textContent = "";
  }

  /* --- appels -------------------------------------------------------------- */
  async function runSearch() {
    if (!state.query) {
      toast("Choisissez d'abord une image de référence.", "error");
      return;
    }
    if (state.busy) return;
    state.busy = true;
    dom.status.textContent = "Recherche en cours…";

    try {
      const weights = collectWeights();
      let data;
      if (state.query.kind === "file") {
        const form = new FormData();
        form.append("file", state.query.file);
        form.append("weights", JSON.stringify(weights));
        form.append("k", "24");
        data = await API.postForm("/api/search", form);
      } else {
        data = await API.post("/api/search", { image_id: state.query.id, weights: weights, k: 24 });
      }
      applyResults(data);
      dom.status.textContent = data.results.length
        ? "Résultats classés par distance croissante aux descripteurs."
        : "Aucune image comparable : la galerie ne contient pas d'autre image.";
    } catch (error) {
      toast(error.message, "error");
      dom.status.textContent = error.message;
    } finally {
      state.busy = false;
    }
  }

  async function refine() {
    if (!state.session) {
      toast("Lancez d'abord une recherche.", "error");
      return;
    }
    if (!state.relevant.size && !state.irrelevant.size) {
      toast("Cochez au moins une image comme pertinente ou hors sujet.", "error");
      return;
    }
    if (state.busy) return;
    state.busy = true;
    dom.status.textContent = "Modification du vecteur de requête…";

    try {
      const data = await API.post("/api/search/feedback", {
        session_id: state.session,
        relevant: Array.from(state.relevant),
        irrelevant: Array.from(state.irrelevant),
      });
      const refined = state.relevant.size + state.irrelevant.size;
      applyResults(data);
      toast("Tour " + data.round + " : vecteur de requête corrigé à partir de " + refined + " image(s).");
      dom.status.textContent =
        "q' = (α·q + β·moyenne(pertinentes) − γ·moyenne(non pertinentes)) / (α + β − γ), puis recherche relancée.";
    } catch (error) {
      toast(error.message, "error");
      dom.status.textContent = error.message;
    } finally {
      state.busy = false;
    }
  }

  /* --- événements ---------------------------------------------------------- */
  function bindEvents() {
    document.getElementById("pick-photo").addEventListener("click", openPicker);
    dom.pickerCategory.addEventListener("change", () => loadPickerPage(true));
    dom.pickerTerm.addEventListener("input", () => {
      clearTimeout(picker.timer);
      picker.timer = setTimeout(() => loadPickerPage(true), 300);
    });
    dom.pickerMore.addEventListener("click", () => loadPickerPage(false));
    document.getElementById("upload-query").addEventListener("click", () => dom.fileInput.click());
    dom.fileInput.addEventListener("change", () => {
      const file = dom.fileInput.files && dom.fileInput.files[0];
      if (!file) return;
      if (state.query && state.query.url) URL.revokeObjectURL(state.query.url);
      state.query = {
        kind: "file",
        name: file.name,
        file: file,
        url: URL.createObjectURL(file),
      };
      renderPreview();
      dom.fileInput.value = "";
      clearResults();
      dom.status.textContent = "Image envoyée comme requête. Lancez la recherche.";
    });

    document.getElementById("run-search").addEventListener("click", runSearch);
    document.getElementById("refine-search").addEventListener("click", refine);
    dom.resetButton.addEventListener("click", clearResults);

    dom.resultsGrid.addEventListener("click", (event) => {
      const chip = event.target.closest("[data-judge]");
      if (!chip) return;
      const id = Number(chip.dataset.id);
      const target = chip.dataset.judge === "relevant" ? state.relevant : state.irrelevant;
      const other = chip.dataset.judge === "relevant" ? state.irrelevant : state.relevant;
      if (target.has(id)) target.delete(id);
      else {
        target.add(id);
        other.delete(id);
      }
      renderJudgeState();
    });
  }

  function start() {
    buildWeightRows();
    bindEvents();
    renderPreview();
    preselectFromUrl();
  }

  start();
})();
