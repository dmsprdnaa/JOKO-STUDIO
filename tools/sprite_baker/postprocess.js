// Offscreen 2D pixel-art post-processing for 64x64 Normal-Proportion Tactical Survivor:
// strict 2-tone palette snap, despeckle, deterministic mouth-dot protection, outer-only 1px crisp dark outline.

export const TACTICAL_PALETTE = [
  // Kulit bawah & leher (2)
  "#F2CCA0", "#D6A679",
  // Bayangan area mata/alis (2)
  "#8F5230", "#6B3A20",
  // Helm slate-abu + logo/bercak lumpur (4)
  "#6D747E", "#4A5058", "#8B939E", "#6E442A",
  // Aksen headset tipis (2)
  "#267AD6", "#174B8A",
  // Rompi taktis (3)
  "#5E646E", "#3E434A", "#818995",
  // Ransel & Sabuk/Pouches (3)
  "#5E3C24", "#593B2A", "#3B261A",
  // Celana kargo dekat / jauh (2)
  "#47494D", "#2F3134",
  // Bot dekat / jauh (2)
  "#4D311E", "#2E1C11",
  // Revolver baja & gagang kayu (3)
  "#7B8590", "#485058", "#6E4226"
];

export const REVOLVER_PALETTE = [
  "#7B8590", "#485058", "#6E4226", "#F2CCA0", "#D6A679"
];

function hexToRgb(hex) {
  const num = parseInt(hex.replace("#", ""), 16);
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

function parsePalette(hexList) {
  return hexList.map((hex) => {
    const [r, g, b] = hexToRgb(hex);
    return { hex, r, g, b };
  });
}

const PARSED_TACTICAL_PALETTE = parsePalette(TACTICAL_PALETTE);
const PARSED_REVOLVER_PALETTE = parsePalette(REVOLVER_PALETTE);
const MOUTH_RGB = hexToRgb("#3D2212");
const OUTLINE_DARK_RGB = hexToRgb("#1D1614");

function nearestPaletteColor(r, g, b, palette) {
  let best = palette[0];
  let bestDist = Infinity;
  for (let i = 0; i < palette.length; i++) {
    const c = palette[i];
    const dr = r - c.r;
    const dg = g - c.g;
    const db = b - c.b;
    const dist = dr * dr + dg * dg + db * db;
    if (dist < bestDist) {
      bestDist = dist;
      best = c;
    }
  }
  return best;
}

function sameRgb(buf, idxA, idxB) {
  return buf[idxA] === buf[idxB] && buf[idxA + 1] === buf[idxB + 1] && buf[idxA + 2] === buf[idxB + 2];
}

export function postProcessFrame(rgba, width, height, options = {}) {
  const {
    alphaCutoff = 128,
    paletteSnap = true,
    paletteMode = "player",
    despeckle = true,
    outlineEnabled = true,
    outlineDarken = 0.60,
    mouthScreen = null // { x, y, wide: boolean }
  } = options;

  const out = new Uint8ClampedArray(width * height * 4);
  const palette = paletteMode === "revolver" ? PARSED_REVOLVER_PALETTE : PARSED_TACTICAL_PALETTE;

  // 1. Hard alpha cutoff + strict palette snap
  for (let i = 0; i < width * height; i++) {
    const idx = i * 4;
    if (rgba[idx + 3] < alphaCutoff) {
      out[idx] = 0;
      out[idx + 1] = 0;
      out[idx + 2] = 0;
      out[idx + 3] = 0;
      continue;
    }
    let r = rgba[idx];
    let g = rgba[idx + 1];
    let b = rgba[idx + 2];

    if (paletteSnap) {
      const snapped = nearestPaletteColor(r, g, b, palette);
      r = snapped.r;
      g = snapped.g;
      b = snapped.b;
    }

    out[idx] = r;
    out[idx + 1] = g;
    out[idx + 2] = b;
    out[idx + 3] = 255;
  }

  // 2. Despeckle isolated 1px noise speckles
  if (despeckle) {
    const src = new Uint8ClampedArray(out);
    const dirs = [[0, -1], [0, 1], [-1, 0], [1, 0]];

    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const idx = (y * width + x) * 4;
        if (src[idx + 3] === 0) continue;

        const neighborColors = [];
        for (let d = 0; d < 4; d++) {
          const nx = x + dirs[d][0];
          const ny = y + dirs[d][1];
          if (nx < 0 || nx >= width || ny < 0 || ny >= height) continue;
          const nIdx = (ny * width + nx) * 4;
          if (src[nIdx + 3] > 0) neighborColors.push(nIdx);
        }
        if (neighborColors.length < 3) continue;

        let domIdx = -1;
        let domCount = 0;
        for (let a = 0; a < neighborColors.length; a++) {
          let cnt = 0;
          for (let b = 0; b < neighborColors.length; b++) {
            if (sameRgb(src, neighborColors[a], neighborColors[b])) cnt++;
          }
          if (cnt > domCount) {
            domCount = cnt;
            domIdx = neighborColors[a];
          }
        }

        if (domIdx >= 0 && domCount >= 3 && !sameRgb(src, idx, domIdx)) {
          out[idx] = src[domIdx];
          out[idx + 1] = src[domIdx + 1];
          out[idx + 2] = src[domIdx + 2];
        }
      }
    }
  }

  // 3. Deterministic 1-2px mouth dot on front/quarter lower jaw (zero flicker)
  if (mouthScreen && mouthScreen.x >= 1 && mouthScreen.x < width - 1 && mouthScreen.y >= 1 && mouthScreen.y < height - 1) {
    const mx = Math.round(mouthScreen.x);
    const my = Math.round(mouthScreen.y);
    const mIdx = (my * width + mx) * 4;
    if (out[mIdx + 3] > 0) {
      out[mIdx] = MOUTH_RGB[0];
      out[mIdx + 1] = MOUTH_RGB[1];
      out[mIdx + 2] = MOUTH_RGB[2];
    }
    if (mouthScreen.wide && mx + 1 < width) {
      const mIdx2 = (my * width + (mx + 1)) * 4;
      if (out[mIdx2 + 3] > 0) {
        out[mIdx2] = MOUTH_RGB[0];
        out[mIdx2 + 1] = MOUTH_RGB[1];
        out[mIdx2 + 2] = MOUTH_RGB[2];
      }
    }
  }

  // 4. Outer-only 1px crisp dark outline
  if (outlineEnabled) {
    const src = new Uint8ClampedArray(out);
    const factor = Math.max(0.28, Math.min(0.55, 1.0 - outlineDarken));
    const dirs = [[0, 1], [-1, 0], [1, 0], [0, -1]];

    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const idx = (y * width + x) * 4;
        if (src[idx + 3] > 0) continue;

        let pickR = 0;
        let pickG = 0;
        let pickB = 0;
        let hit = false;

        for (let d = 0; d < dirs.length; d++) {
          const nx = x + dirs[d][0];
          const ny = y + dirs[d][1];
          if (nx < 0 || nx >= width || ny < 0 || ny >= height) continue;
          const nIdx = (ny * width + nx) * 4;
          if (src[nIdx + 3] > 0) {
            pickR = src[nIdx];
            pickG = src[nIdx + 1];
            pickB = src[nIdx + 2];
            hit = true;
            break;
          }
        }

        if (hit) {
          out[idx] = Math.max(OUTLINE_DARK_RGB[0], Math.round(pickR * factor));
          out[idx + 1] = Math.max(OUTLINE_DARK_RGB[1], Math.round(pickG * factor * 0.94));
          out[idx + 2] = Math.max(OUTLINE_DARK_RGB[2], Math.round(pickB * factor * 0.90));
          out[idx + 3] = 255;
        }
      }
    }
  }

  return new ImageData(out, width, height);
}
