"use strict";

const byId = id => document.getElementById(id);
const scenes = {
  park: {
    name: "Park Panorama",
    original: ["assets/slider/park_src.jpg", "assets/slider/park_smsp.jpg"],
    stretch: ["assets/slider/park_src_stretch.jpg", "assets/slider/park_smsp_stretch.jpg"],
    source: "Park · Structure-aware base",
    title: "Look above the towers",
    description: "Faint patches break up the blue gradient. Move the line above the towers, then inspect the leaves in their original colors.",
    metrics: [["Hard mask · rim L", "79.47"], ["Soft matte · rim L", "82.65"], ["Gap ΔE · soft → recall", "4.84 → 1.98"]],
    link: ["#canopy", "Inspect the treetops ↓"]
  },
  city: {
    name: "City Sky",
    original: ["assets/slider/city_src.jpg", "assets/slider/city_smsp.jpg"],
    stretch: ["assets/slider/city_src_stretch.jpg", "assets/slider/city_smsp_stretch.jpg"],
    matte: "assets/slider/city_matte.png",
    title: "Watch the skyline",
    description: "The open sky becomes smooth. Follow the tower silhouettes and check the faint wisps of cloud close to the horizon.",
    scores: ["93.6%", "0.9998", "0.10%"]
  },
  lake: {
    name: "Lake",
    original: ["assets/slider/lake_src.jpg", "assets/slider/lake_smsp.jpg"],
    stretch: ["assets/slider/lake_src_stretch.jpg", "assets/slider/lake_smsp_stretch.jpg"],
    matte: "assets/slider/lake_matte.png",
    title: "Trace the mountain ridge",
    description: "Follow the sky down to the ridge. Open the matte to see which parts of the scene receive the fitted gradient.",
    scores: ["95.0%", "0.9986", "0.01%"]
  },
  cloud: {
    name: "Cloud Sky",
    original: ["assets/slider/cloud_src.jpg", "assets/slider/cloud_smsp.jpg"],
    stretch: ["assets/slider/cloud_src_stretch.jpg", "assets/slider/cloud_smsp_stretch.jpg"],
    matte: "assets/slider/cloud_matte.png",
    title: "The clouds disappear",
    description: "The gate accepts this sky. The large drop in variation hides a failure, as the field smooths away the altocumulus.",
    scores: ["96.6%", "0.9397", "0.00%"],
    link: ["#limitations", "Why the gate misses clouds ↓"]
  },
  bluewall: {
    name: "Blue Wall",
    original: ["assets/slider/bluewall_src.jpg", "assets/slider/bluewall_smsp.jpg"],
    stretch: ["assets/slider/bluewall_src_stretch.jpg", "assets/slider/bluewall_smsp_stretch.jpg"],
    matte: "assets/slider/bluewall_matte.png",
    title: "Two shades of blue",
    description: "The matte covers the sky above the wall. Inspect the blue paint and the building edges as the divider passes.",
    scores: ["41.0%", "0.9987", "0.03%"]
  },
  fog: {
    name: "Fog",
    original: ["assets/slider/fog_src.jpg", "assets/slider/fog_smsp.jpg"],
    stretch: ["assets/slider/fog_src_stretch.jpg", "assets/slider/fog_smsp_stretch.jpg"],
    title: "The gate leaves fog alone",
    description: "The fitted sky cannot describe the mist. Residuals exceed the gate limits, so the sky-only output keeps every input pixel.",
    scores: ["n/a", "1.0000", "0"]
  }
};

const studies = {
  halo: {
    title: "The halo a global score misses",
    text: "The hard mask retains 98.60% of strong-edge energy. Look closely at the gray-blue blocks hugging the outer leaves.",
    label: "Original colors · before gap recall",
    views: {
      split: ["assets/slider/canopy_soft.jpg", "soft matte", "The two composites differ by ΔE 4.02 at the rim and just 0.13 in open sky."],
      input: ["assets/slider/canopy_input.jpg", "input", "Use the unprocessed sky between the outer leaves as the color reference."],
      hard: ["assets/slider/canopy_hard.jpg", "hard mask", "The rim loses 3.45 L units. Sky excluded by the mask keeps the darker whole-frame treatment."],
      soft: ["assets/slider/canopy_soft.jpg", "soft matte", "Partial weights smooth the transition from open sky to leaves. The rim stays close to its input lightness."],
      diff: ["assets/slider/canopy_diff.jpg", "overlay", "Red marks excluded sky with soft weight above 0.3. The count covers the upper 78% of Park, beyond this crop."]
    }
  },
  gaps: {
    title: "The sky between branches",
    text: "Each step uses the same stretch. Follow the gap at upper right. Lower ΔE means a closer color match to nearby open sky.",
    label: "Same levels stretch · fixed gap region",
    views: {
      input: ["assets/slider/gaps_input.jpg", "input", "The input sets a reference of ΔE 2.04 between the gaps and open sky."],
      soft: ["assets/slider/gaps_soft.jpg", "soft matte", "The open sky changes while enclosed gaps retain their original patches. The discontinuity grows."],
      density: ["assets/slider/gaps_density.jpg", "leaf density", "Dense foliage identifies small holes. Just a few branches cross the larger opening at upper right, so the test misses it."],
      smsp: ["assets/slider/gaps_smsp.jpg", "guarded SMSP", "Connected sky recovers the larger patch. A chroma limit checks each step to protect nearby light objects."]
    }
  }
};

function bindGroup(attribute, select) {
  const buttons = [...document.querySelectorAll(`[data-${attribute}]`)];
  buttons.forEach(button => button.addEventListener("click", () => select(button.dataset[attribute])));
  return value => {
    for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset[attribute] === value));
  };
}

document.querySelectorAll(".compare").forEach(stage => {
  const slider = stage.querySelector("input");
  function position() {
    stage.style.setProperty("--split", slider.value + "%");
    slider.setAttribute("aria-valuetext", slider.value + "% " + stage.querySelector(".before").textContent);
  }
  slider.addEventListener("input", position);
  stage.addEventListener("dblclick", () => {
    slider.value = 50;
    position();
  });
  position();
});

let scene = "park";
let level = "stretch";
const markScene = bindGroup("scene", key => { scene = key; showScene(); });
const markLevel = bindGroup("level", key => { level = key; showScene(); });
const stage = byId("main-compare");
let request = 0;

async function showScene() {
  const token = ++request;
  const info = scenes[scene];
  const [input, output] = info[level];
  markScene(scene);
  markLevel(level);
  stage.setAttribute("aria-busy", "true");
  // Decode both views before swapping. A rapid switch must never mix two scenes.
  try {
    await Promise.all([input, output].map(src => {
      const image = new Image();
      image.src = src;
      return image.decode();
    }));
  } catch {
    if (token === request) {
      byId("scene-description").textContent = "Unable to open the comparison. Select a scene to retry.";
      stage.removeAttribute("aria-busy");
    }
    return;
  }
  if (token !== request) return;
  const rejected = scene === "fog";
  const stretched = level === "stretch";
  const left = stage.querySelector(".left");
  const right = stage.querySelector(".right");
  left.src = byId("open-source").href = input;
  right.src = byId("open-result").href = output;
  left.alt = info.name + " input" + (stretched ? " with contrast stretch" : "");
  right.alt = info.name + " output" + (stretched ? " with the same stretch" : "");
  stage.querySelector(".after").textContent = rejected ? "Unchanged" : "SMSP";
  byId("levels-note").textContent = stretched ? "Same levels stretch" : "Original colors";
  const matte = byId("open-matte");
  matte.hidden = !info.matte;
  if (info.matte) matte.href = info.matte;
  else matte.removeAttribute("href");
  byId("scene-source").textContent = info.source || (info.name + " · Sky-only · " + (rejected ? "Reject" : "Accept"));
  byId("scene-title").textContent = info.title;
  byId("scene-description").textContent = info.description;
  const metrics = info.metrics || ["Drop in M", "Edge retention", "Changed outside matte"].map((key, i) => [key, info.scores[i]]);
  byId("scene-metrics").replaceChildren(...metrics.map(([name, value]) => {
    const item = document.createElement("div");
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = name;
    dd.textContent = value;
    item.append(dt, dd);
    return item;
  }));
  const [url, text] = info.link || ["#stress", "All stress cases ↓"];
  byId("scene-link").href = url;
  byId("scene-link").textContent = text;
  stage.removeAttribute("aria-busy");
}

byId("show-cloud").addEventListener("click", () => {
  scene = "cloud";
  level = "original";
  showScene();
});

let study = "halo";
const selected = {halo: "split", gaps: "input"};
const markStudy = bindGroup("study", key => {
  study = key;
  showStudy();
});
for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => {
    selected[study] = button.dataset.view;
    showStudy();
  });
}

function showStudy() {
  const info = studies[study];
  const view = selected[study];
  const [url, label, text] = info.views[view];
  markStudy(study);
  for (const key of Object.keys(studies)) {
    const steps = byId(key === "halo" ? "halo-steps" : "gap-steps");
    steps.hidden = key !== study;
    for (const button of steps.children) {
      button.setAttribute("aria-pressed", String(button.dataset.view === selected[key]));
    }
  }
  byId("rim-compare").hidden = view !== "split";
  byId("single-view").hidden = view === "split";
  byId("detail-image").src = byId("detail-link").href = url;
  byId("detail-image").alt = info.title + " · " + label;
  byId("detail-link").textContent = "Open " + label + " ↗";
  byId("detail-label").textContent = info.label;
  byId("detail-note").textContent = text;
  byId("study-title").textContent = info.title;
  byId("study-text").textContent = info.text;
}

const copyButton = byId("copy-bib");
let feedback;
copyButton.addEventListener("click", async () => {
  const code = byId("bib-code");
  let copied = false;
  try {
    await navigator.clipboard.writeText(code.textContent.trim());
    copied = true;
  } catch {
    const range = document.createRange();
    range.selectNodeContents(code);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    try { copied = document.execCommand("copy"); } catch { /* Leave the citation selected. */ }
    if (copied) selection.removeAllRanges();
  }
  copyButton.textContent = copied ? "Copied!" : "Selected · copy manually";
  clearTimeout(feedback);
  feedback = setTimeout(() => { copyButton.textContent = "Copy BibTeX"; }, 2400);
});
