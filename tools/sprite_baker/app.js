import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { ForestSurvivorRig } from "./rig.js";
import { CustomModelManager } from "./custom_loader.js";
import {
  SpriteBaker,
  SHEET_COLUMNS,
  RUN_RELOAD_COLUMNS,
  scaleCanvasNearest,
  extractIdleAnglesPreview,
  extractRunSyncPreview
} from "./baker.js";

const DIRECTIONS_16 = [
  { id: "S", label: "S (Depan) · 0°", row: 0, flip: false },
  { id: "S-SE", label: "S-SE · 22.5°", row: 1, flip: false },
  { id: "SE", label: "SE · 45°", row: 2, flip: false },
  { id: "E-SE", label: "E-SE · 67.5°", row: 3, flip: false },
  { id: "E", label: "E (Samping) · 90°", row: 4, flip: false },
  { id: "E-NE", label: "E-NE · 112.5°", row: 5, flip: false },
  { id: "NE", label: "NE · 135°", row: 6, flip: false },
  { id: "N-NE", label: "N-NE · 157.5°", row: 7, flip: false },
  { id: "N", label: "N (Belakang) · 180°", row: 8, flip: false },
  { id: "N-NW", label: "N-NW (Flip) · -157.5°", row: 7, flip: true },
  { id: "NW", label: "NW (Flip) · -135°", row: 6, flip: true },
  { id: "W-NW", label: "W-NW (Flip) · -112.5°", row: 5, flip: true },
  { id: "W", label: "W (Flip) · -90°", row: 4, flip: true },
  { id: "W-SW", label: "W-SW (Flip) · -67.5°", row: 3, flip: true },
  { id: "SW", label: "SW (Flip) · -45°", row: 2, flip: true },
  { id: "S-SW", label: "S-SW (Flip) · -22.5°", row: 1, flip: true }
];

const DIRECTIONS_8 = [
  { id: "S", label: "S (Depan) · 0°", row: 0, flip: false },
  { id: "SE", label: "SE · 45°", row: 1, flip: false },
  { id: "E", label: "E (Samping) · 90°", row: 2, flip: false },
  { id: "NE", label: "NE · 135°", row: 3, flip: false },
  { id: "N", label: "N (Belakang) · 180°", row: 4, flip: false },
  { id: "NW", label: "NW (Flip) · -135°", row: 3, flip: true },
  { id: "W", label: "W (Flip) · -90°", row: 2, flip: true },
  { id: "SW", label: "SW (Flip) · -45°", row: 1, flip: true }
];

const CLIP_RANGES = {
  idle: { sheet: "main", start: 0, count: 4 },
  run: { sheet: "main", start: 4, count: 12 },
  dodge: { sheet: "main", start: 16, count: 6 },
  reload: { sheet: "main", start: 22, count: 6 },
  run_reload: { sheet: "run_reload", start: 0, count: 12 }
};

const state = {
  sourceMode: "procedural", // "procedural" | "custom"
  targetMode: "player",     // "player" | "revolver"
  activeClip: "run",
  selectedDirIdx: 4,
  fps: 15,
  playing3D: true,
  simTime: 0,
  animFrameIdx: 0,
  animAccum: 0,
  bgMode: "forest",
  settings: {
    cellSize: 64,
    rowCount: 9,
    pitchDeg: -20.5,
    toonSteps: 2,
    leanDeg: 9.5,
    strideAmp: 1.0,
    darkenFarLimbs: true,
    paletteSnap: true,
    despeckle: true,
    outlineEnabled: true,
    outlineDarken: 0.60
  },
  customClips: { idle: -1, run: -1, dodge: -1 },
  lastMainBake: null,
  lastRunReloadBake: null,
  lastWeaponBake: null
};

const rig = new ForestSurvivorRig(state.settings.toonSteps);
const customManager = new CustomModelManager();
const baker = new SpriteBaker();

const viewportContainer = document.getElementById("viewport3dContainer");
const liveScene = new THREE.Scene();

const liveRenderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true });
liveRenderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
liveRenderer.outputColorSpace = THREE.SRGBColorSpace;
liveRenderer.toneMapping = THREE.NoToneMapping;
viewportContainer.appendChild(liveRenderer.domElement);

const liveCam = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
liveCam.position.set(2.4, 2.1, 4.1);

const orbit = new OrbitControls(liveCam, liveRenderer.domElement);
orbit.enableDamping = true;
orbit.target.set(0, 1.05, 0);

liveScene.add(new THREE.AmbientLight(0xffffff, 0.78));
const liveKey = new THREE.DirectionalLight(0xfffaf0, 0.76);
liveKey.position.set(-4, 9, 9);
liveScene.add(liveKey);

const gridHelper = new THREE.GridHelper(4, 8, 0x4c9a6b, 0x2b3640);
liveScene.add(gridHelper);

const floorMat = new THREE.MeshBasicMaterial({ color: 0x1d252b, transparent: true, opacity: 0.55 });
const floorPlane = new THREE.Mesh(new THREE.CircleGeometry(1.5, 24), floorMat);
floorPlane.rotation.x = -Math.PI / 2;
floorPlane.position.y = -0.002;
liveScene.add(floorPlane);

const liveModelHolder = new THREE.Group();
liveScene.add(liveModelHolder);

function syncLiveViewportModel() {
  while (liveModelHolder.children.length > 0) {
    liveModelHolder.remove(liveModelHolder.children[0]);
  }
  if (state.targetMode === "revolver") {
    liveModelHolder.add(rig.revolverRoot);
    orbit.target.set(0, 0.22, 0);
  } else if (state.sourceMode === "procedural") {
    liveModelHolder.add(rig.root);
    orbit.target.set(0, 1.05, 0);
  } else {
    liveModelHolder.add(customManager.container);
    orbit.target.set(0, 1.05, 0);
  }
}

function resizeLiveViewport() {
  const w = Math.max(200, viewportContainer.clientWidth);
  const h = Math.max(200, viewportContainer.clientHeight);
  liveCam.aspect = w / h;
  liveCam.updateProjectionMatrix();
  liveRenderer.setSize(w, h);
}
window.addEventListener("resize", resizeLiveViewport);
resizeLiveViewport();

const compassGrid = document.getElementById("compassGrid");
const heroPreviewCanvas = document.getElementById("heroPreviewCanvas");
const heroCtx = heroPreviewCanvas.getContext("2d");
heroCtx.imageSmoothingEnabled = false;
const sheetPreviewCanvas = document.getElementById("sheetPreviewCanvas");
const sheetPreviewCtx = sheetPreviewCanvas.getContext("2d");
const heroPreviewBox = document.getElementById("heroPreviewBox");

const fpsSlider = document.getElementById("previewFps");
if (fpsSlider) {
  fpsSlider.max = "22";
  fpsSlider.value = String(state.fps);
  document.getElementById("previewFpsVal").textContent = String(state.fps);
}

let dirCards = [];

function getActiveDirections() {
  if (state.targetMode === "revolver") return DIRECTIONS_8;
  return state.settings.rowCount === 5 ? DIRECTIONS_8 : DIRECTIONS_16;
}

function rebuildCompassGrid() {
  compassGrid.innerHTML = "";
  dirCards = [];
  const dirs = getActiveDirections();
  if (state.selectedDirIdx >= dirs.length) {
    state.selectedDirIdx = state.settings.rowCount === 5 ? 2 : 4;
  }
  dirs.forEach((d, idx) => {
    const card = document.createElement("button");
    card.className = `compass-cell bg-${state.bgMode}` + (idx === state.selectedDirIdx ? " active" : "");
    const cvs = document.createElement("canvas");
    cvs.width = 64;
    cvs.height = 64;
    const label = document.createElement("span");
    label.textContent = d.id;
    card.appendChild(cvs);
    card.appendChild(label);
    card.addEventListener("click", () => {
      state.selectedDirIdx = idx;
      dirCards.forEach((c, i) => c.card.classList.toggle("active", i === idx));
      render2DPreviewFrame();
    });
    compassGrid.appendChild(card);
    dirCards.push({ card, canvas: cvs, ctx: cvs.getContext("2d"), dir: d });
  });
}

function applyBgClass(mode) {
  state.bgMode = mode;
  const cls = `bg-${mode}`;
  for (const el of [heroPreviewBox, ...dirCards.map((d) => d.card)]) {
    el.classList.remove("bg-checker", "bg-forest", "bg-night", "bg-neutral");
    el.classList.add(cls);
  }
}

function getBakeConfig() {
  return {
    cellSize: state.settings.cellSize,
    rowCount: state.settings.rowCount,
    pitchDeg: state.settings.pitchDeg,
    paletteSnap: state.sourceMode === "procedural" ? state.settings.paletteSnap : false,
    despeckle: state.sourceMode === "procedural" ? state.settings.despeckle : false,
    outlineEnabled: state.settings.outlineEnabled,
    outlineDarken: state.settings.outlineDarken,
    darkenFarLimbs: state.settings.darkenFarLimbs,
    leanDeg: state.settings.leanDeg,
    strideAmp: state.settings.strideAmp,
    mode: state.sourceMode,
    customClips: state.customClips
  };
}

function runBake() {
  const t0 = performance.now();
  const cfg = getBakeConfig();
  const activeSource = state.sourceMode === "procedural" ? rig : customManager;

  state.lastMainBake = baker.bakeMainSheet(activeSource, cfg);
  state.lastRunReloadBake = baker.bakeRunReloadSheet(activeSource, cfg);
  state.lastWeaponBake = baker.bakeWeaponSheet(rig.revolverRoot, {
    cellSize: 24,
    pitchDeg: cfg.pitchDeg,
    paletteSnap: state.settings.paletteSnap,
    outlineEnabled: state.settings.outlineEnabled,
    outlineDarken: cfg.outlineDarken
  });

  syncLiveViewportModel();

  const sheetToShow = state.targetMode === "revolver"
    ? state.lastWeaponBake.sheetCanvas
    : (state.activeClip === "run_reload"
      ? state.lastRunReloadBake.sheetCanvas
      : state.lastMainBake.sheetCanvas);

  const previewScale = state.targetMode === "revolver" ? 4 : 2;
  sheetPreviewCanvas.width = sheetToShow.width * previewScale;
  sheetPreviewCanvas.height = sheetToShow.height * previewScale;
  sheetPreviewCtx.imageSmoothingEnabled = false;
  sheetPreviewCtx.clearRect(0, 0, sheetPreviewCanvas.width, sheetPreviewCanvas.height);
  sheetPreviewCtx.drawImage(sheetToShow, 0, 0, sheetPreviewCanvas.width, sheetPreviewCanvas.height);

  document.getElementById("sheetDimLabel").textContent = `${sheetToShow.width} x ${sheetToShow.height} px`;
  document.getElementById("btnExportPlayerSheet").textContent =
    `Export player_sheet.png (${state.lastMainBake.sheetCanvas.width}x${state.lastMainBake.sheetCanvas.height})`;
  document.getElementById("btnExportRunReloadSheet").textContent =
    `Export player_run_reload_sheet.png (${state.lastRunReloadBake.sheetCanvas.width}x${state.lastRunReloadBake.sheetCanvas.height})`;

  const elapsed = (performance.now() - t0).toFixed(1);
  document.getElementById("bakeStats").textContent = `Baked ${elapsed} ms`;
  render2DPreviewFrame();
}

const tempCellCanvas = document.createElement("canvas");
const tempCellCtx = tempCellCanvas.getContext("2d");

function drawCellFlipped(ctx, imgData, targetW, targetH, flipX) {
  tempCellCanvas.width = imgData.width;
  tempCellCanvas.height = imgData.height;
  tempCellCtx.putImageData(imgData, 0, 0);

  ctx.save();
  ctx.imageSmoothingEnabled = false;
  ctx.clearRect(0, 0, targetW, targetH);
  if (flipX) {
    ctx.translate(targetW, 0);
    ctx.scale(-1, 1);
  }
  ctx.drawImage(tempCellCanvas, 0, 0, targetW, targetH);
  ctx.restore();
}

function render2DPreviewFrame() {
  if (!state.lastMainBake) return;

  if (state.targetMode === "revolver") {
    const weap = state.lastWeaponBake;
    const wSize = weap.cellSize;
    const wCtx = weap.sheetCanvas.getContext("2d");
    for (let i = 0; i < dirCards.length; i++) {
      const card = dirCards[i];
      const imgData = wCtx.getImageData(card.dir.row * wSize, 0, wSize, wSize);
      drawCellFlipped(card.ctx, imgData, card.canvas.width, card.canvas.height, card.dir.flip);
      if (i === state.selectedDirIdx) {
        drawCellFlipped(heroCtx, imgData, heroPreviewCanvas.width, heroPreviewCanvas.height, card.dir.flip);
        document.getElementById("heroLabel").textContent = `Revolver · ${card.dir.label}`;
      }
    }
    return;
  }

  const range = CLIP_RANGES[state.activeClip];
  const col = range.start + (state.animFrameIdx % range.count);
  const grid = range.sheet === "run_reload"
    ? state.lastRunReloadBake.framesGrid
    : state.lastMainBake.framesGrid;
  const colMeta = range.sheet === "run_reload" ? RUN_RELOAD_COLUMNS[col] : SHEET_COLUMNS[col];

  for (let i = 0; i < dirCards.length; i++) {
    const card = dirCards[i];
    if (!grid[card.dir.row]) continue;
    const frameData = grid[card.dir.row][col];
    drawCellFlipped(card.ctx, frameData, card.canvas.width, card.canvas.height, card.dir.flip);
    if (i === state.selectedDirIdx) {
      drawCellFlipped(heroCtx, frameData, heroPreviewCanvas.width, heroPreviewCanvas.height, card.dir.flip);
      document.getElementById("heroLabel").textContent = `${card.dir.label} · ${colMeta.name}`;
    }
  }
}

function downloadCanvas(canvas, filename) {
  const link = document.createElement("a");
  link.download = filename;
  link.href = canvas.toDataURL("image/png");
  link.click();
}

// --- UI Bindings ---
document.querySelectorAll("#sourceTabs .seg-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#sourceTabs .seg-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.sourceMode = btn.dataset.source;
    document.getElementById("customModelGroup").classList.toggle("hidden", state.sourceMode !== "custom");
    document.getElementById("rigAnimGroup").classList.toggle("hidden", state.sourceMode !== "procedural");
    syncLiveViewportModel();
    runBake();
  });
});

document.querySelectorAll("#targetTabs .seg-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#targetTabs .seg-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.targetMode = btn.dataset.target;
    rebuildCompassGrid();
    syncLiveViewportModel();
    runBake();
  });
});

document.querySelectorAll("#clipTabs .seg-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#clipTabs .seg-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.activeClip = btn.dataset.clip;
    state.animFrameIdx = 0;
    state.simTime = 0;
    render2DPreviewFrame();
  });
});

document.getElementById("bgMode").addEventListener("change", (e) => applyBgClass(e.target.value));
document.getElementById("previewFps").addEventListener("input", (e) => {
  state.fps = Number(e.target.value);
  document.getElementById("previewFpsVal").textContent = String(state.fps);
});

document.getElementById("btnPlayPause").addEventListener("click", (e) => {
  state.playing3D = !state.playing3D;
  e.target.textContent = state.playing3D ? "Pause 3D" : "Play 3D";
});

document.getElementById("btnResetOrbit").addEventListener("click", () => {
  liveCam.position.set(2.4, 2.1, 4.1);
  orbit.target.set(0, state.targetMode === "revolver" ? 0.22 : 1.05, 0);
  orbit.update();
});

document.getElementById("btnRebake").addEventListener("click", runBake);

function bindSlider(id, labelId, suffix, onChange) {
  const el = document.getElementById(id);
  const lbl = document.getElementById(labelId);
  el.addEventListener("input", () => {
    const val = Number(el.value);
    lbl.textContent = suffix === "%" ? `${val}%` : (suffix === "°" ? `${val}°` : val.toFixed(2));
    onChange(val);
    runBake();
  });
}

bindSlider("pitchSlider", "pitchVal", "°", (v) => { state.settings.pitchDeg = v; });
document.getElementById("toonStepsSlider").addEventListener("input", (e) => {
  const val = Number(e.target.value);
  document.getElementById("toonStepsVal").textContent = String(val);
  state.settings.toonSteps = val;
  rig.setToonSteps(val);
  runBake();
});

document.getElementById("compassRowsSelect").addEventListener("change", (e) => {
  state.settings.rowCount = Number(e.target.value);
  state.selectedDirIdx = state.settings.rowCount === 5 ? 2 : 4;
  rebuildCompassGrid();
  runBake();
});

document.getElementById("cellSizeSelect").addEventListener("change", (e) => {
  state.settings.cellSize = Number(e.target.value);
  runBake();
});

document.getElementById("chkDarkenFar").addEventListener("change", (e) => {
  state.settings.darkenFarLimbs = e.target.checked;
  runBake();
});

bindSlider("leanSlider", "leanVal", "°", (v) => { state.settings.leanDeg = v; });
bindSlider("strideSlider", "strideVal", "", (v) => { state.settings.strideAmp = v; });

document.getElementById("chkPaletteSnap").addEventListener("change", (e) => {
  state.settings.paletteSnap = e.target.checked;
  runBake();
});

document.getElementById("chkDespeckle").addEventListener("change", (e) => {
  state.settings.despeckle = e.target.checked;
  runBake();
});

document.getElementById("chkOutline").addEventListener("change", (e) => {
  state.settings.outlineEnabled = e.target.checked;
  runBake();
});

bindSlider("outlineDarkSlider", "outlineDarkVal", "%", (v) => { state.settings.outlineDarken = v / 100; });

function populateClipDropdowns(clips) {
  const ids = ["mapClipIdle", "mapClipRun", "mapClipDodge"];
  ids.forEach((id, slotIdx) => {
    const sel = document.getElementById(id);
    sel.innerHTML = "";
    const noneOpt = document.createElement("option");
    noneOpt.value = "-1";
    noneOpt.textContent = "(Bind Pose / None)";
    sel.appendChild(noneOpt);

    clips.forEach((c) => {
      const opt = document.createElement("option");
      opt.value = String(c.index);
      opt.textContent = `${c.name} (${c.duration.toFixed(2)}s)`;
      sel.appendChild(opt);
    });

    const keys = ["idle", "run", "dodge"];
    const key = keys[slotIdx];
    const match = clips.find((c) => c.name.toLowerCase().includes(key))
      || clips.find((c) => slotIdx === 2 && (c.name.toLowerCase().includes("roll") || c.name.toLowerCase().includes("dash")))
      || clips[Math.min(slotIdx, Math.max(0, clips.length - 1))];
    const val = match ? match.index : -1;
    sel.value = String(val);
    state.customClips[key] = val;

    sel.onchange = () => {
      state.customClips[key] = Number(sel.value);
      runBake();
    };
  });
}

document.getElementById("customFileInput").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  try {
    document.getElementById("customFileName").textContent = "Memuat " + file.name + "...";
    const info = await customManager.loadFile(file);
    document.getElementById("customFileName").textContent = info.name;
    document.getElementById("customScale").value = String(customManager.scale);
    document.getElementById("customScaleVal").textContent = customManager.scale.toFixed(2);
    populateClipDropdowns(info.clips);
    syncLiveViewportModel();
    runBake();
  } catch (err) {
    document.getElementById("customFileName").textContent = "Error: " + err.message;
    console.error(err);
  }
});

bindSlider("customScale", "customScaleVal", "", (v) => customManager.setScale(v));
bindSlider("customYRot", "customYRotVal", "°", (v) => customManager.setYOffsetDeg(v));
document.getElementById("btnAutoCenter").addEventListener("click", () => {
  const res = customManager.autoCenterAndFit();
  document.getElementById("customScale").value = String(res.scale);
  document.getElementById("customScaleVal").textContent = res.scale.toFixed(2);
  runBake();
});

document.getElementById("btnExportPlayerSheet").addEventListener("click", () => {
  if (state.lastMainBake) downloadCanvas(state.lastMainBake.sheetCanvas, "player_sheet.png");
});
document.getElementById("btnExportRunReloadSheet").addEventListener("click", () => {
  if (state.lastRunReloadBake) downloadCanvas(state.lastRunReloadBake.sheetCanvas, "player_run_reload_sheet.png");
});
document.getElementById("btnExportIdleAnglesPreview").addEventListener("click", () => {
  if (state.lastMainBake) {
    const strip = extractIdleAnglesPreview(state.lastMainBake.sheetCanvas, state.lastMainBake.cellSize, state.lastMainBake.rows);
    downloadCanvas(scaleCanvasNearest(strip, 4), "player_idle_angles_64_preview.png");
  }
});
document.getElementById("btnExportRunSyncPreview").addEventListener("click", () => {
  if (state.lastMainBake) {
    const strip = extractRunSyncPreview(state.lastMainBake.sheetCanvas, state.lastMainBake.cellSize, state.lastMainBake.rows);
    downloadCanvas(scaleCanvasNearest(strip, 4), "player_run_sync_64_preview.png");
  }
});

window.__SPRITE_BAKER_API__ = {
  runBake,
  getExportDataUrls() {
    runBake();
    const pCanvas = state.lastMainBake.sheetCanvas;
    const rrCanvas = state.lastRunReloadBake.sheetCanvas;
    const idleAnglesPrev = scaleCanvasNearest(
      extractIdleAnglesPreview(pCanvas, state.lastMainBake.cellSize, state.lastMainBake.rows),
      4
    );
    const runSyncPrev = scaleCanvasNearest(
      extractRunSyncPreview(pCanvas, state.lastMainBake.cellSize, state.lastMainBake.rows),
      4
    );
    return {
      player_sheet: {
        width: pCanvas.width,
        height: pCanvas.height,
        dataUrl: pCanvas.toDataURL("image/png")
      },
      player_run_reload_sheet: {
        width: rrCanvas.width,
        height: rrCanvas.height,
        dataUrl: rrCanvas.toDataURL("image/png")
      },
      player_idle_angles_64_preview: {
        width: idleAnglesPrev.width,
        height: idleAnglesPrev.height,
        dataUrl: idleAnglesPrev.toDataURL("image/png")
      },
      player_run_sync_64_preview: {
        width: runSyncPrev.width,
        height: runSyncPrev.height,
        dataUrl: runSyncPrev.toDataURL("image/png")
      }
    };
  }
};

let prevNow = performance.now();
function tick(now) {
  const dt = Math.min(0.1, (now - prevNow) / 1000);
  prevNow = now;

  if (state.playing3D && state.targetMode === "player") {
    const cycleDur = state.activeClip === "run" ? 0.78 : (state.activeClip === "run_reload" || state.activeClip === "reload" ? 1.25 : 0.95);
    state.simTime = (state.simTime + dt / cycleDur) % 1.0;

    if (state.sourceMode === "procedural") {
      rig.applyPose(state.activeClip, state.simTime, {
        leanDeg: state.settings.leanDeg,
        strideAmp: state.settings.strideAmp
      });
    } else {
      customManager.sampleClip(state.customClips[state.activeClip] ?? -1, state.simTime);
    }
  } else if (state.targetMode === "revolver") {
    rig.revolverRoot.rotation.y += dt * 0.8;
  }

  state.animAccum += dt;
  const frameStep = 1.0 / Math.max(1, state.fps);
  if (state.animAccum >= frameStep) {
    state.animAccum %= frameStep;
    state.animFrameIdx++;
    render2DPreviewFrame();
  }

  orbit.update();
  liveRenderer.render(liveScene, liveCam);
  requestAnimationFrame(tick);
}

rebuildCompassGrid();
syncLiveViewportModel();
runBake();
requestAnimationFrame(tick);
