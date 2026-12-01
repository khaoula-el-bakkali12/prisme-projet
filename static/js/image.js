/* Fiche d'une image : descripteurs, transformations et images proches. */
"use strict";

(function () {
  const root = document.getElementById("detail");
  const photoId = Number(root.dataset.photo);

  const dom = {
    cropOverlay: document.getElementById("crop-overlay"),
    stage: document.getElementById("photo-stage"),
    descriptors: document.getElementById("descriptors"),
    descriptorsStatus: document.getElementById("descriptors-status"),
    similarGrid: document.getElementById("similar-grid"),
    similarStatus: document.getElementById("similar-status"),
    transformParams: null,
  };

  let similarLoaded = false;

  /* --- descripteurs ------------------------------------------------------ */
  const CHANNEL_COLORS = { r: "#b4544a", g: "#6a8757", b: "#4a6584" };

  function dominantBlock(palette) {
    return h(
      "div",
      { class: "descriptor-block" },
      h(
        "div",
        { class: "descriptor-head" },
        h("h3", { text: "Couleurs dominantes" }),
        h("span", { class: "hint", text: "k-means, 5 classes" })
      ),
      h(
        "div",
        { class: "palette" },
        palette.map((color) => h("span", { style: "background:" + color.hex + ";flex:" + color.weight + " 1 0%" }))
      ),
      h(
        "ul",
        { class: "palette-legend" },
        palette.map((color) =>
          h(
            "li",
            {},
            h("span", { class: "swatch", style: "background:" + color.hex }),
            h("span", { text: color.hex.toUpperCase() }),
            h("span", { class: "hint", text: Math.round(color.weight * 100) + " %" })
          )
        )
      )
    );
  }

  function histogramBlock(histogram) {
    const rows = ["r", "g", "b"].map((channel) => {
      const values = histogram[channel] || [];
      const max = Math.max.apply(null, values.concat([0.0001]));
      return h(
        "div",
        { class: "hist-row", title: "Canal " + channel.toUpperCase() },
        h("span", { class: "hist-letter", text: channel.toUpperCase() }),
        h(
          "div",
          { class: "histogram" },
          values.map((value) =>
            h("i", { style: "height:" + Math.max(1, (value / max) * 100) + "%;background:" + CHANNEL_COLORS[channel] })
          )
        )
      );
    });

    return h(
      "div",
      { class: "descriptor-block" },
      h(
        "div",
        { class: "descriptor-head" },
        h("h3", { text: "Histogramme de couleur" }),
        h("span", { class: "hint", text: "16 classes par canal" })
      ),
      h("div", { class: "histograms" }, rows)
    );
  }

  function momentsBlock(moments) {
    const row = (channel) =>
      h(
        "tr",
        {},
        h("th", { text: channel.toUpperCase() }),
        h("td", { text: fmtNumber(moments.mean[channel], 1) }),
        h("td", { text: fmtNumber(moments.std[channel], 1) }),
        h("td", { text: fmtNumber(moments.skewness[channel], 2) })
      );

    return h(
      "div",
      { class: "descriptor-block" },
      h(
        "div",
        { class: "descriptor-head" },
        h("h3", { text: "Moments de couleur" }),
        h("span", { class: "hint", text: "0 à 255" })
      ),
      h(
        "table",
        { class: "stat-table" },
        h("thead", {}, h("tr", {}, h("th", { text: "Canal" }), h("th", { text: "Moyenne" }), h("th", { text: "Écart-type" }), h("th", { text: "Asymétrie" }))),
        h("tbody", {}, ["r", "g", "b"].map(row))
      )
    );
  }

  function glcmBlock(glcm) {
    const properties = [
      ["contrast", "Contraste"],
      ["correlation", "Corrélation"],
      ["energy", "Énergie"],
      ["homogeneity", "Homogénéité"],
      ["dissimilarity", "Dissemblance"],
    ];
    const directions = glcm.directions || ["0°", "45°", "90°", "135°"];

    const header = h("tr", {}, h("th", { text: "Propriété" }), directions.map((label) => h("th", { text: label })));
    const rows = properties.map(([key, label]) => {
      const values = glcm[key] || [];
      const max = Math.max.apply(null, values.map((value) => Math.abs(value)).concat([0.0001]));
      return h(
        "tr",
        {},
        h("th", { text: label }),
        values.map((value) =>
          h("td", {
            class: "heat",
            style: "background:rgba(61,92,78," + (0.06 + 0.34 * (Math.abs(value) / max)).toFixed(3) + ")",
            title: fmtNumber(value, 4),
            text: fmtNumber(value, 2),
          })
        )
      );
    });

    return h(
      "div",
      { class: "descriptor-block" },
      h(
        "div",
        { class: "descriptor-head" },
        h("h3", { text: "Texture — co-occurrence" }),
        h("span", { class: "hint", text: "4 directions · 32 niveaux" })
      ),
      h("table", { class: "stat-table" }, h("thead", {}, header), h("tbody", {}, rows))
    );
  }

  function lbpBlock(lbp) {
    const values = lbp.histogram || [];
    const max = Math.max.apply(null, values.concat([0.0001]));
    return h(
      "div",
      { class: "descriptor-block" },
      h(
        "div",
        { class: "descriptor-head" },
        h("h3", { text: "Texture — motifs binaires locaux" }),
        h("span", { class: "hint", text: (lbp.bins || 59) + " classes uniformes" })
      ),
      h(
        "div",
        { class: "lbp-chart" },
        values.map((value) => h("i", { style: "height:" + Math.max(1, (value / max) * 100) + "%", title: fmtNumber(value, 4) }))
      ),
      h(
        "div",
        { class: "lbp-caption" },
        h("span", { text: "motif uniforme" }),
        h("span", { text: "non uniforme" })
      )
    );
  }

  function renderDescriptors(display) {
    dom.descriptors.replaceChildren(
      dominantBlock(display.dominant || []),
      histogramBlock(display.histogram || {}),
      momentsBlock(display.moments),
      glcmBlock(display.glcm || {}),
      lbpBlock(display.lbp || {}),
      h("p", {
        class: "hint",
        text:
          "Calculés sur une version réduite (" +
          display.analyzed_size.join(" × ") +
          " px) — " +
          display.computed_at,
      })
    );
    dom.descriptorsStatus.hidden = true;
  }

  async function loadDescriptors() {
    try {
      // service REST de calcul des descripteurs (accepte aussi plusieurs images)
      const data = await API.post("/api/descriptors", { ids: [photoId], include_vectors: false });
      renderDescriptors(data.descriptors[0].display);
    } catch (error) {
      dom.descriptorsStatus.textContent = error.message;
    }
  }

  /* --- transformations ---------------------------------------------------- */
  function updateOverlay() {
    const form = document.querySelector('form.transform[data-op="crop"]');
    if (!form || form.closest("#panel-transform").hidden) {
      dom.cropOverlay.hidden = true;
      return;
    }
    const x = Number(form.querySelector("[name=x]").value) || 0;
    const y = Number(form.querySelector("[name=y]").value) || 0;
    const width = Math.min(100 - x, Number(form.querySelector("[name=width]").value) || 1);
    const height = Math.min(100 - y, Number(form.querySelector("[name=height]").value) || 1);
    dom.cropOverlay.hidden = false;
    dom.cropOverlay.style.left = x + "%";
    dom.cropOverlay.style.top = y + "%";
    dom.cropOverlay.style.width = width + "%";
    dom.cropOverlay.style.height = height + "%";
  }

  function readParams(form) {
    const params = {};
    form.querySelectorAll("input[name], select[name]").forEach((input) => {
      params[input.name] = input.type === "range" || input.type === "number" ? Number(input.value) : input.value;
    });
    return params;
  }

  function bindTransformForms() {
    const cropForm = document.querySelector('form.transform[data-op="crop"]');
    cropForm.querySelectorAll("input").forEach((input) => input.addEventListener("input", updateOverlay));

    const scale = document.querySelector('form[data-op="resize"] [name=scale]');
    const scaleOutput = document.getElementById("scale-value");
    scale.addEventListener("input", () => (scaleOutput.textContent = scale.value + " %"));
    scaleOutput.textContent = scale.value + " %";

    const angle = document.querySelector('form[data-op="rotate"] [name=angle]');
    const angleOutput = document.getElementById("angle-value");
    angle.addEventListener("input", () => (angleOutput.textContent = angle.value + "°"));
    angleOutput.textContent = angle.value + "°";

    document.querySelectorAll("form.transform").forEach((form) => {
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = form.querySelector("button[type=submit]");
        button.disabled = true;
        try {
          const data = await API.post("/api/images/" + photoId + "/transform", {
            op: form.dataset.op,
            params: readParams(form),
          });
          toast("Image " + data.label + " créée.");
          window.location.href = "/image/" + data.image.id;
        } catch (error) {
          toast(error.message, "error");
        } finally {
          button.disabled = false;
        }
      });
    });
  }

  /* --- images similaires -------------------------------------------------- */
  function similarCard(item) {
    return h(
      "article",
      { class: "photo-card" },
      h(
        "div",
        { class: "card-media" },
        h("a", { href: "/image/" + item.image.id }, h("img", { src: item.image.thumb, alt: item.image.name, loading: "lazy" }))
      ),
      h(
        "div",
        { class: "card-body" },
        h("a", { class: "card-title", href: "/image/" + item.image.id, text: item.image.name }),
        h("p", { class: "card-meta", text: "similarité " + item.score + " %" })
      )
    );
  }

  async function loadSimilar() {
    if (similarLoaded) return;
    similarLoaded = true;
    dom.similarStatus.hidden = false;
    dom.similarStatus.textContent = "Recherche des images proches…";
    try {
      const data = await API.get("/api/images/" + photoId + "/similar?k=8");
      dom.similarGrid.replaceChildren();
      data.results.forEach((item) => dom.similarGrid.append(similarCard(item)));
      dom.similarStatus.textContent = data.results.length
        ? "Classement par distance croissante aux descripteurs."
        : "Aucune autre image comparable dans la galerie.";
    } catch (error) {
      dom.similarStatus.textContent = error.message;
      similarLoaded = false;
    }
  }

  /* --- onglets ------------------------------------------------------------ */
  function bindTabs() {
    document.querySelectorAll(".tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".tab").forEach((item) => item.classList.toggle("is-active", item === tab));
        ["descriptors", "transform", "similar"].forEach((name) => {
          document.getElementById("panel-" + name).hidden = name !== tab.dataset.tab;
        });
        updateOverlay();
        if (tab.dataset.tab === "similar") loadSimilar();
      });
    });
  }

  /* --- actions ------------------------------------------------------------ */
  function bindActions() {
    document.getElementById("rename-button").addEventListener("click", async () => {
      const title = document.getElementById("photo-title");
      const name = window.prompt("Nouveau nom de l'image :", title.textContent.trim());
      if (!name || !name.trim()) return;
      try {
        const data = await API.patch("/api/images/" + photoId, { name: name.trim() });
        title.textContent = data.image.name;
        document.title = data.image.name + " — Prisme";
        toast("Image renommée.");
      } catch (error) {
        toast(error.message, "error");
      }
    });

    document.getElementById("delete-photo").addEventListener("click", async () => {
      if (!window.confirm("Supprimer définitivement cette image ?")) return;
      try {
        await API.remove("/api/images/" + photoId);
        window.location.href = "/galerie";
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }

  function start() {
    bindTabs();
    bindActions();
    bindTransformForms();
    loadDescriptors();
  }

  start();
})();
