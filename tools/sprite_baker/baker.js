import * as THREE from "three";
import { postProcessFrame } from "./postprocess.js";

// 16 compass directions mapped onto 9 unique rows (0..180 deg, flip_h for the 7 mirror angles)
export const COMPASS_ANGLES_9 = [
  { row: 0, label: "S (Depan · 0°)", yawDeg: 0 },
  { row: 1, label: "S-SE (22.5°)", yawDeg: 22.5 },
  { row: 2, label: "SE (45°)", yawDeg: 45 },
  { row: 3, label: "E-SE (67.5°)", yawDeg: 67.5 },
  { row: 4, label: "E (Samping · 90°)", yawDeg: 90 },
  { row: 5, label: "E-NE (112.5°)", yawDeg: 112.5 },
  { row: 6, label: "NE (135°)", yawDeg: 135 },
  { row: 7, label: "N-NE (157.5°)", yawDeg: 157.5 },
  { row: 8, label: "N (Belakang · 180°)", yawDeg: 180 }
];

export const COMPASS_ANGLES_5 = [
  { row: 0, label: "S (Depan)", yawDeg: 0 },
  { row: 1, label: "SE", yawDeg: 45 },
  { row: 2, label: "E (Samping)", yawDeg: 90 },
  { row: 3, label: "NE", yawDeg: 135 },
  { row: 4, label: "N (Belakang)", yawDeg: 180 }
];

// Main sheet: 28 columns -> Idle(0..3) | Run(4..15) | Dodge(16..21) | Reload(22..27)
export const SHEET_COLUMNS = [
  ...Array.from({ length: 4 }, (_, i) => ({ col: i, clip: "idle", t: i / 4, name: `Idle ${i}` })),
  ...Array.from({ length: 12 }, (_, i) => ({
    col: 4 + i,
    clip: "run",
    t: i / 12,
    name: [
      "Contact L", "Down L", "MidPass L", "HiPass L", "PushOff L", "Flight L",
      "Contact R", "Down R", "MidPass R", "HiPass R", "PushOff R", "Flight R"
    ][i]
  })),
  ...Array.from({ length: 6 }, (_, i) => ({
    col: 16 + i,
    clip: "dodge",
    t: i / 6,
    name: ["Crouch", "Dive", "Slide", "Skid", "PushUp", "Recover"][i]
  })),
  ...Array.from({ length: 6 }, (_, i) => ({
    col: 22 + i,
    clip: "reload",
    t: i / 6,
    name: ["Lower", "OpenCyl", "ReachAmmo", "Insert", "CloseCyl", "AimReady"][i]
  }))
];

// Separate Run-Reload sheet: 12 columns -> single-spine 12f Run + continuous arms Reload
export const RUN_RELOAD_COLUMNS = Array.from({ length: 12 }, (_, i) => ({
  col: i,
  clip: "run_reload",
  t: i / 12,
  name: `RunReload ${i}`
}));

/**
 * Offscreen Three.js WebGL baker calibrated for 64x64 cell size (~49px normal-proportion tactical human).
 */
export class SpriteBaker {
  constructor() {
    this.renderer = new THREE.WebGLRenderer({
      alpha: true,
      antialias: false,
      preserveDrawingBuffer: true
    });
    this.renderer.setPixelRatio(1);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.NoToneMapping;
    this.renderer.shadowMap.enabled = false;
    this.renderer.setClearColor(0x000000, 0);

    this.scene = new THREE.Scene();

    // orthoHalfH = 1.33 -> 2.045u hero projects cleanly to ~49px inside 64x64 cell grounded at y=63!
    this.orthoCam = new THREE.OrthographicCamera(-1.33, 1.33, 1.33, -1.33, 0.1, 50);

    this.ambientLight = new THREE.AmbientLight(0xffffff, 0.78);
    this.scene.add(this.ambientLight);

    this.keyLight = new THREE.DirectionalLight(0xfffaf0, 0.76);
    this.keyLight.castShadow = false;
    this.scene.add(this.keyLight);

    this.pivot = new THREE.Group();
    this.scene.add(this.pivot);

    this._tmpVec = new THREE.Vector3();
  }

  _configureCameraAndLights(pitchDeg, orthoHalfH, targetY, anchorBottomPx, cellSize) {
    const absPitchRad = THREE.MathUtils.degToRad(Math.abs(pitchDeg));
    const cosP = Math.cos(absPitchRad);
    const sinP = Math.sin(absPitchRad);

    let lookY = targetY;
    if (anchorBottomPx !== null) {
      const viewH = orthoHalfH * 2.0;
      const fracFromCenter = 0.5 - anchorBottomPx / cellSize;
      const vOriginDesired = fracFromCenter * viewH;
      lookY = -vOriginDesired / Math.max(0.1, cosP);
    }

    this.orthoCam.left = -orthoHalfH;
    this.orthoCam.right = orthoHalfH;
    this.orthoCam.top = orthoHalfH;
    this.orthoCam.bottom = -orthoHalfH;
    this.orthoCam.updateProjectionMatrix();

    const dist = 12.0;
    this.orthoCam.position.set(0, lookY + dist * sinP, dist * cosP);
    this.orthoCam.lookAt(0, lookY, 0);
    this.orthoCam.updateMatrixWorld(true);

    this.keyLight.position.set(-4.0, lookY + 9.0, 9.0);
  }

  _projectObjToPixel(obj3d, cellSize) {
    obj3d.getWorldPosition(this._tmpVec);
    this._tmpVec.project(this.orthoCam);
    return {
      x: (this._tmpVec.x * 0.5 + 0.5) * cellSize,
      y: (-this._tmpVec.y * 0.5 + 0.5) * cellSize
    };
  }

  _attachExclusive(object3d) {
    while (this.pivot.children.length > 0) {
      this.pivot.remove(this.pivot.children[0]);
    }
    if (object3d) {
      this.pivot.add(object3d);
    }
  }

  _captureRawPixels(width, height) {
    this.renderer.setSize(width, height, false);
    this.renderer.clear(true, true, true);
    this.renderer.render(this.scene, this.orthoCam);

    const gl = this.renderer.getContext();
    const raw = new Uint8Array(width * height * 4);
    gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, raw);

    const flipped = new Uint8ClampedArray(width * height * 4);
    const rowBytes = width * 4;
    for (let y = 0; y < height; y++) {
      const srcRow = (height - 1 - y) * rowBytes;
      const dstRow = y * rowBytes;
      flipped.set(raw.subarray(srcRow, srcRow + rowBytes), dstRow);
    }
    return flipped;
  }

  _bakeColumnSpec(source, colSpecs, settings) {
    const {
      cellSize = 64,
      rowCount = 9,
      pitchDeg = -20.5,
      orthoHalfH = 1.33,
      paletteSnap = true,
      despeckle = true,
      outlineEnabled = true,
      outlineDarken = 0.60,
      darkenFarLimbs = true,
      leanDeg = 9.5,
      strideAmp = 1.0,
      mode = "procedural",
      customClips = {}
    } = settings;

    const targetObj = mode === "procedural" ? source.root : source.container;
    this._attachExclusive(targetObj);
    if (mode === "procedural" && source.setBakeMode) {
      source.setBakeMode(true);
    }

    const anchorBottomPx = outlineEnabled ? cellSize - 1.55 : cellSize - 0.35;
    this._configureCameraAndLights(pitchDeg, orthoHalfH, 1.0, anchorBottomPx, cellSize);

    const angles = rowCount === 5 ? COMPASS_ANGLES_5 : COMPASS_ANGLES_9;
    const cols = colSpecs.length;
    const rows = angles.length;
    const sheetCanvas = document.createElement("canvas");
    sheetCanvas.width = cols * cellSize;
    sheetCanvas.height = rows * cellSize;
    const ctx = sheetCanvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;

    const cellCanvas = document.createElement("canvas");
    cellCanvas.width = cellSize;
    cellCanvas.height = cellSize;
    const cellCtx = cellCanvas.getContext("2d");
    cellCtx.imageSmoothingEnabled = false;

    const framesGrid = [];

    for (let r = 0; r < rows; r++) {
      const rowData = [];
      const angle = angles[r];
      const yawRad = THREE.MathUtils.degToRad(angle.yawDeg);
      this.pivot.rotation.set(0, yawRad, 0);

      if (mode === "procedural") {
        source.updateFarLimbShading(yawRad, darkenFarLimbs);
      }

      for (let c = 0; c < cols; c++) {
        const spec = colSpecs[c];
        let mouthScreen = null;

        if (mode === "procedural") {
          source.applyPose(spec.clip, spec.t, { leanDeg, strideAmp });
          this.pivot.updateMatrixWorld(true);

          if (angle.yawDeg <= 67.5 && source.mouthAnchor) {
            const mp = this._projectObjToPixel(source.mouthAnchor, cellSize);
            mouthScreen = { x: mp.x, y: mp.y, wide: angle.yawDeg < 30.0 };
          }
        } else {
          const clipIdx = customClips[spec.clip] ?? customClips.idle ?? -1;
          source.sampleClip(clipIdx, spec.t);
        }

        const raw = this._captureRawPixels(cellSize, cellSize);
        const processed = postProcessFrame(raw, cellSize, cellSize, {
          alphaCutoff: 128,
          paletteSnap: mode === "procedural" ? paletteSnap : false,
          paletteMode: "player",
          despeckle: mode === "procedural" ? despeckle : false,
          outlineEnabled,
          outlineDarken,
          mouthScreen
        });

        cellCtx.putImageData(processed, 0, 0);
        ctx.drawImage(cellCanvas, c * cellSize, r * cellSize);
        rowData.push(processed);
      }
      framesGrid.push(rowData);
    }

    this.pivot.rotation.set(0, 0, 0);
    if (mode === "procedural") {
      if (source.setBakeMode) source.setBakeMode(false);
      source.updateFarLimbShading(0, false);
      source.applyPose("idle", 0);
    }
    this._attachExclusive(null);

    return { sheetCanvas, framesGrid, cellSize, cols, rows, angles };
  }

  bakeMainSheet(source, settings) {
    return this._bakeColumnSpec(source, SHEET_COLUMNS, settings);
  }

  bakeRunReloadSheet(source, settings) {
    return this._bakeColumnSpec(source, RUN_RELOAD_COLUMNS, settings);
  }

  bakeWeaponSheet(revolverRoot, settings) {
    const {
      cellSize = 24,
      pitchDeg = -20.5,
      paletteSnap = true,
      outlineEnabled = true,
      outlineDarken = 0.60
    } = settings;

    this._attachExclusive(revolverRoot);
    this._configureCameraAndLights(pitchDeg, 0.56, 0.21, null, cellSize);

    const cols = 5;
    const sheetCanvas = document.createElement("canvas");
    sheetCanvas.width = cols * cellSize;
    sheetCanvas.height = cellSize;
    const ctx = sheetCanvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;

    const cellCanvas = document.createElement("canvas");
    cellCanvas.width = cellSize;
    cellCanvas.height = cellSize;
    const cellCtx = cellCanvas.getContext("2d");
    cellCtx.imageSmoothingEnabled = false;

    for (let c = 0; c < cols; c++) {
      const yawRad = THREE.MathUtils.degToRad(COMPASS_ANGLES_5[c].yawDeg);
      this.pivot.rotation.set(0, yawRad, 0);
      const raw = this._captureRawPixels(cellSize, cellSize);
      const processed = postProcessFrame(raw, cellSize, cellSize, {
        alphaCutoff: 128,
        paletteSnap,
        paletteMode: "revolver",
        despeckle: false,
        outlineEnabled,
        outlineDarken
      });
      cellCtx.putImageData(processed, 0, 0);
      ctx.drawImage(cellCanvas, c * cellSize, 0);
    }

    this.pivot.rotation.set(0, 0, 0);
    this._attachExclusive(null);
    return { sheetCanvas, cellSize, cols };
  }

  dispose() {
    this.renderer.dispose();
  }
}

export function scaleCanvasNearest(sourceCanvas, factor) {
  const out = document.createElement("canvas");
  out.width = sourceCanvas.width * factor;
  out.height = sourceCanvas.height * factor;
  const ctx = out.getContext("2d");
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(sourceCanvas, 0, 0, out.width, out.height);
  return out;
}

/**
 * Generates player_idle_angles_64_preview: all 9 compass rows of Frame 0 (Idle) side by side horizontally.
 */
export function extractIdleAnglesPreview(mainSheetCanvas, cellSize = 64, totalRows = 9) {
  const out = document.createElement("canvas");
  out.width = totalRows * cellSize;
  out.height = cellSize;
  const ctx = out.getContext("2d");
  ctx.imageSmoothingEnabled = false;

  for (let r = 0; r < totalRows; r++) {
    ctx.drawImage(
      mainSheetCanvas,
      0, r * cellSize, cellSize, cellSize,
      r * cellSize, 0, cellSize, cellSize
    );
  }
  return out;
}

/**
 * Generates player_run_sync_64_preview: rows S(0), SE(2), E(4), NE(6), N(8) for Run cols 4..15 aligned on baseline y=63.
 */
export function extractRunSyncPreview(mainSheetCanvas, cellSize = 64, totalRows = 9) {
  const rowsToKeep = totalRows === 5 ? [0, 1, 2, 3, 4] : [0, 2, 4, 6, 8];
  const out = document.createElement("canvas");
  out.width = 12 * cellSize;
  out.height = rowsToKeep.length * cellSize;
  const ctx = out.getContext("2d");
  ctx.imageSmoothingEnabled = false;

  for (let rr = 0; rr < rowsToKeep.length; rr++) {
    const srcRow = rowsToKeep[rr];
    ctx.drawImage(
      mainSheetCanvas,
      4 * cellSize, srcRow * cellSize, 12 * cellSize, cellSize,
      0, rr * cellSize, 12 * cellSize, cellSize
    );
  }
  return out;
}
