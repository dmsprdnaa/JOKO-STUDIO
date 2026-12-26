import * as THREE from "three";

const PALETTE = {
  skinBase: 0xf2cca0,
  skinSh: 0xd6a679,
  eyeBandBase: 0x8f5230,
  eyeBandSh: 0x6b3a20,
  helmBase: 0x6d747e,
  helmSh: 0x4a5058,
  helmCross: 0x8b939e,
  helmMud: 0x6e442a,
  headsetBlue: 0x267ad6,
  headsetDark: 0x174b8a,
  vestBase: 0x5e646e,
  vestSh: 0x3e434a,
  vestCross: 0x818995,
  packBase: 0x593b2a,
  packSh: 0x3b261a,
  beltBase: 0x5e3c24,
  beltSh: 0x3d2616,
  pantsNear: 0x47494d,
  pantsFar: 0x2f3134,
  bootNear: 0x4d311e,
  bootFar: 0x2e1c11,
  steelBase: 0x7b8590,
  steelSh: 0x485058,
  woodGrip: 0x6e4226
};

export function createToonGradientTexture(steps = 2) {
  const count = Math.max(2, Math.min(4, Math.round(steps)));
  const data = new Uint8Array(count * 4);
  for (let i = 0; i < count; i++) {
    const t = i / (count - 1);
    const v = Math.round(206 + t * (255 - 206));
    data[i * 4] = v;
    data[i * 4 + 1] = v;
    data[i * 4 + 2] = v;
    data[i * 4 + 3] = 255;
  }
  const tex = new THREE.DataTexture(data, count, 1, THREE.RGBAFormat);
  tex.minFilter = THREE.NearestFilter;
  tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  return tex;
}

function makeMat(hex, gradientMap, mapTex = null) {
  const opts = {
    color: mapTex ? 0xffffff : hex,
    gradientMap,
    side: THREE.FrontSide
  };
  if (mapTex) opts.map = mapTex;
  return new THREE.MeshToonMaterial(opts);
}

function makeBox(w, h, d, mat, x = 0, y = 0, z = 0) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  mesh.position.set(x, y, z);
  mesh.castShadow = false;
  mesh.receiveShadow = false;
  return mesh;
}

function createCanvasTex(drawFn, size = 32) {
  const cvs = document.createElement("canvas");
  cvs.width = size;
  cvs.height = size;
  const ctx = cvs.getContext("2d");
  ctx.imageSmoothingEnabled = false;
  drawFn(ctx, size);
  const tex = new THREE.CanvasTexture(cvs);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.minFilter = THREE.NearestFilter;
  tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  return tex;
}

function buildHelmetTextures() {
  const topTex = createCanvasTex((ctx) => {
    ctx.fillStyle = "#6D747E";
    ctx.fillRect(0, 0, 32, 32);
    ctx.fillStyle = "#6E442A";
    ctx.fillRect(6, 7, 7, 5);
    ctx.fillRect(19, 17, 6, 6);
  });

  const sideCrossTex = createCanvasTex((ctx) => {
    ctx.fillStyle = "#6D747E";
    ctx.fillRect(0, 0, 32, 32);
    ctx.fillStyle = "#6E442A";
    ctx.fillRect(4, 5, 5, 5);
    ctx.fillStyle = "#8B939E";
    ctx.fillRect(14, 10, 4, 13);
    ctx.fillRect(9, 14, 14, 4);
  });

  const backTex = createCanvasTex((ctx) => {
    ctx.fillStyle = "#4A5058";
    ctx.fillRect(0, 0, 32, 32);
    ctx.fillStyle = "#6E442A";
    ctx.fillRect(10, 9, 6, 6);
  });

  return { topTex, sideCrossTex, backTex };
}

function buildVestChestTexture() {
  return createCanvasTex((ctx) => {
    ctx.fillStyle = "#5E646E";
    ctx.fillRect(0, 0, 32, 32);
    ctx.fillStyle = "#818995";
    ctx.fillRect(13, 6, 6, 20);
    ctx.fillRect(7, 12, 18, 6);
  });
}

/**
 * 64x64 Normal-Proportion Human Tactical Rig (~49 px tall, ~1:4.4 head-to-body ratio, NO chibi):
 * - Legs+boots: 0.86 u (~20 px, 4-5 px thick per leg)
 * - Torso+vest+belt: 0.69 u (~16 px tall x ~14 px shoulder width > ~9.5 px head width)
 * - Visible neck: 0.09 u (~2 px tall x ~4.5 px wide)
 * - Slim head+helmet: 0.45 u (~11 px tall x ~9.5 px wide), NO antenna, flush thin headset accent
 * - Calm 0px static Idle, unified single-spine 12-frame Run without phase-delay wobble
 */
export class ForestSurvivorRig {
  constructor(toonSteps = 2) {
    this.gradientMap = createToonGradientTexture(toonSteps);
    this.root = new THREE.Group();
    this.root.name = "Root";

    this.materials = [];
    this.textures = [];
    this.limbMats = { L: [], R: [] };

    this._buildCharacter();
    this.revolverRoot = this._buildRevolverMesh(false);
  }

  setToonSteps(steps) {
    const next = createToonGradientTexture(steps);
    this.gradientMap.dispose();
    this.gradientMap = next;
    for (const mat of this.materials) {
      mat.gradientMap = next;
      mat.needsUpdate = true;
    }
  }

  _track(mat, limbTag = null, farHex = null) {
    mat.userData.nearColor = mat.color.clone();
    mat.userData.farColor = farHex !== null ? new THREE.Color(farHex) : mat.color.clone().multiplyScalar(0.70);
    this.materials.push(mat);
    if (limbTag === "L") this.limbMats.L.push(mat);
    if (limbTag === "R") this.limbMats.R.push(mat);
    return mat;
  }

  updateFarLimbShading(yawRad, enabled) {
    const leftZ = -Math.sin(yawRad);
    const rightZ = Math.sin(yawRad);

    const applyList = (list, useFar) => {
      for (const m of list) {
        m.color.copy(useFar ? m.userData.farColor : m.userData.nearColor);
      }
    };

    applyList(this.limbMats.L, Boolean(enabled && leftZ < -0.18));
    applyList(this.limbMats.R, Boolean(enabled && rightZ < -0.18));
  }

  setBakeMode(_isBaking) {}

  _buildCharacter() {
    const g = this.gradientMap;

    const mSkin = this._track(makeMat(PALETTE.skinBase, g));
    const mSkinSh = this._track(makeMat(PALETTE.skinSh, g));
    const mEyeBand = this._track(makeMat(PALETTE.eyeBandBase, g));
    const mHelmBase = this._track(makeMat(PALETTE.helmBase, g));
    const mHelmSh = this._track(makeMat(PALETTE.helmSh, g));
    const mHeadBlue = this._track(makeMat(PALETTE.headsetBlue, g));

    const mVest = this._track(makeMat(PALETTE.vestBase, g));
    const mVestSh = this._track(makeMat(PALETTE.vestSh, g));
    const mPack = this._track(makeMat(PALETTE.packBase, g));
    const mPackSh = this._track(makeMat(PALETTE.packSh, g));
    const mBelt = this._track(makeMat(PALETTE.beltBase, g));
    const mBeltSh = this._track(makeMat(PALETTE.beltSh, g));

    const { topTex, sideCrossTex, backTex } = buildHelmetTextures();
    const chestTex = buildVestChestTexture();
    this.textures.push(topTex, sideCrossTex, backTex, chestTex);

    const mHelmTopUV = this._track(makeMat(0xffffff, g, topTex));
    const mHelmSideUV = this._track(makeMat(0xffffff, g, sideCrossTex));
    const mHelmBackUV = this._track(makeMat(0xffffff, g, backTex));
    const mVestChestUV = this._track(makeMat(0xffffff, g, chestTex));

    const makeSideMats = (tag) => ({
      vest: this._track(makeMat(PALETTE.vestBase, g), tag, PALETTE.vestSh),
      skin: this._track(makeMat(PALETTE.skinBase, g), tag, PALETTE.skinBase),
      pants: this._track(makeMat(PALETTE.pantsNear, g), tag, PALETTE.pantsFar),
      boot: this._track(makeMat(PALETTE.bootNear, g), tag, PALETTE.bootFar)
    });
    const mL = makeSideMats("L");
    const mR = makeSideMats("R");

    // Standing height at orthoHalfH = 1.29 -> 2.09 u (~49 px inside 64x64):
    // 1. Legs + Boots = 0.86 u (~20 px: thigh 0.39 + shin 0.34 + boot 0.13)
    this.hips = new THREE.Group();
    this.hips.name = "Hips";
    this.hips.position.set(0, 0.86, 0);
    this.root.add(this.hips);

    // Belt & pelvis block (~0.11 u high) + side pouches kept slim within 0.54 u torso width
    this.hips.add(makeBox(0.49, 0.11, 0.29, mBelt, 0, 0.04, 0));
    this.hips.add(makeBox(0.08, 0.11, 0.15, mBeltSh, -0.25, 0.01, 0.03));
    this.hips.add(makeBox(0.08, 0.11, 0.15, mBeltSh, 0.25, 0.01, 0.03));
    this.hips.add(makeBox(0.16, 0.10, 0.09, mBeltSh, 0, 0.0, -0.17));

    // 2. Torso: broad athletic shoulders (~0.56 u = ~14 px wide, 0.69 u = ~16 px total hips->collar)
    this.torso = new THREE.Group();
    this.torso.name = "Torso";
    this.torso.position.set(0, 0.09, 0);
    this.hips.add(this.torso);

    const chestMesh = new THREE.Mesh(
      new THREE.BoxGeometry(0.51, 0.52, 0.31),
      [mVest, mVest, mVestSh, mVestSh, mVestChestUV, mVestSh]
    );
    chestMesh.position.set(0, 0.26, 0);
    chestMesh.castShadow = false;
    chestMesh.receiveShadow = false;
    this.torso.add(chestMesh);

    // Upper shoulder yoke clearly wider than head (0.56 u = ~14 px vs head 0.38 u = ~9.5 px!)
    this.torso.add(makeBox(0.56, 0.16, 0.32, mVest, 0, 0.49, 0));
    // Dark tactical collar ring framing visible skin neck
    this.torso.add(makeBox(0.26, 0.05, 0.25, mVestSh, 0, 0.585, 0));

    // Slim Backpack locked on torso back (width 0.34 < 0.56 shoulders so invisible from Front!)
    this.backpack = new THREE.Group();
    this.backpack.name = "Backpack";
    this.backpack.position.set(0, 0.30, -0.22);
    this.torso.add(this.backpack);
    this.backpack.add(makeBox(0.34, 0.44, 0.15, mPack, 0, 0, 0));
    this.backpack.add(makeBox(0.32, 0.10, 0.14, mPackSh, 0, 0.18, -0.01));

    // 3. Visible Neck (~2 px tall x ~4-5 px wide): 0.09 u tall x 0.19 u wide
    this.neck = new THREE.Group();
    this.neck.name = "Neck";
    this.neck.position.set(0, 0.60, 0.0);
    this.torso.add(this.neck);
    this.neck.add(makeBox(0.19, 0.11, 0.19, mSkinSh, 0, 0.05, 0));

    // 4. Slim Head + Helmet (~11 px tall = 0.47 u, ~9.5 px wide = 0.38 u — NEVER wider than shoulders!)
    this.head = new THREE.Group();
    this.head.name = "Head";
    this.head.position.set(0, 0.09, 0.01);
    this.neck.add(this.head);

    // Lower jaw/chin (~3 px) + Warm brown eye-shadow band (~2.5 px) — NO eyes, NO nose
    this.head.add(makeBox(0.32, 0.14, 0.32, mSkin, 0, 0.08, 0.01));
    this.head.add(makeBox(0.33, 0.12, 0.33, mEyeBand, 0, 0.20, 0.01));

    this.mouthAnchor = new THREE.Object3D();
    this.mouthAnchor.name = "MouthAnchor";
    this.mouthAnchor.position.set(-0.035, 0.055, 0.18);
    this.head.add(this.mouthAnchor);

    // Slim Tactical Helmet Dome (height ~5.2 px + jaw/shadow ~5.8 px = ~11 px total head+helmet!)
    const helmDome = new THREE.Mesh(
      new THREE.BoxGeometry(0.38, 0.14, 0.37),
      [mHelmSideUV, mHelmSideUV, mHelmTopUV, mHelmSh, mHelmTopUV, mHelmBackUV]
    );
    helmDome.position.set(0, 0.315, -0.005);
    helmDome.castShadow = false;
    helmDome.receiveShadow = false;
    this.head.add(helmDome);

    this.head.add(makeBox(0.30, 0.04, 0.30, mHelmBase, 0, 0.405, -0.005)); // Total standing height = ~49 px inside 64x64!
    this.head.add(makeBox(0.39, 0.035, 0.09, mHelmSh, 0, 0.255, 0.175));

    // Flush thin blue headset strip (~1 px flat along sides, total width <= shoulder width)
    this.head.add(makeBox(0.025, 0.11, 0.11, mHeadBlue, -0.195, 0.175, -0.01));
    this.head.add(makeBox(0.025, 0.11, 0.11, mHeadBlue, 0.195, 0.175, -0.01));

    // 5. Arms (~14-15 px reach = 0.56 u shoulder-to-tip, ~3.5-4 px = 0.15 u thick)
    const buildArm = (isLeft, mats) => {
      const sign = isLeft ? 1 : -1;
      const shoulder = new THREE.Group();
      shoulder.name = isLeft ? "ShoulderL" : "ShoulderR";
      shoulder.position.set(sign * 0.31, 0.50, 0);
      this.torso.add(shoulder);

      const arm = new THREE.Group();
      arm.name = isLeft ? "ArmL" : "ArmR";
      shoulder.add(arm);

      arm.add(makeBox(0.155, 0.14, 0.16, mats.vest, 0, -0.06, 0));
      arm.add(makeBox(0.135, 0.15, 0.145, mats.skin, 0, -0.18, 0));

      const forearm = new THREE.Group();
      forearm.name = isLeft ? "ForearmL" : "ForearmR";
      forearm.position.set(0, -0.25, 0);
      arm.add(forearm);

      forearm.add(makeBox(0.13, 0.23, 0.135, mats.skin, 0, -0.11, 0));

      const hand = new THREE.Group();
      hand.name = isLeft ? "HandL" : "HandR";
      hand.position.set(0, -0.24, 0.01);
      forearm.add(hand);

      hand.add(makeBox(0.13, 0.11, 0.13, mats.skin, 0, 0, 0));

      return { shoulder, arm, forearm, hand };
    };

    const leftArm = buildArm(true, mL);
    const rightArm = buildArm(false, mR);
    this.shoulderL = leftArm.shoulder;
    this.armL = leftArm.arm;
    this.forearmL = leftArm.forearm;
    this.handL = leftArm.hand;
    this.shoulderR = rightArm.shoulder;
    this.armR = rightArm.arm;
    this.forearmR = rightArm.forearm;
    this.handR = rightArm.hand;

    // Revolver mounted cleanly inside HandR
    this.heldRevolver = this._buildRevolverMesh(true);
    this.heldRevolver.rotation.set(Math.PI / 2, 0, 0);
    this.heldRevolver.position.set(0.01, -0.02, 0.025);
    this.heldRevolver.scale.setScalar(0.84);
    this.handR.add(this.heldRevolver);

    // 6. Sturdy Athletic Human Legs (~20 px = 0.86 u: thigh 0.39 + shin 0.34 + boot 0.13, ~4-5 px thick)
    const buildLeg = (isLeft, mats) => {
      const sign = isLeft ? 1 : -1;
      const hip = new THREE.Group();
      hip.name = isLeft ? "HipL" : "HipR";
      hip.position.set(sign * 0.145, 0.0, 0);
      this.hips.add(hip);

      const leg = new THREE.Group();
      leg.name = isLeft ? "LegL" : "LegR";
      hip.add(leg);

      leg.add(makeBox(0.18, 0.39, 0.195, mats.pants, 0, -0.195, 0));

      const knee = new THREE.Group();
      knee.name = isLeft ? "KneeL" : "KneeR";
      knee.position.set(0, -0.39, 0);
      leg.add(knee);

      knee.add(makeBox(0.165, 0.34, 0.175, mats.pants, 0, -0.17, 0));

      const foot = new THREE.Group();
      foot.name = isLeft ? "FootL" : "FootR";
      foot.position.set(0, -0.34, 0);
      knee.add(foot);

      // Boot sole ends cleanly at y = 0.86 - 0.39 - 0.34 - 0.13 = 0.00!
      foot.add(makeBox(0.175, 0.13, 0.24, mats.boot, 0, -0.065, 0.035));

      return { hip, leg, knee, foot };
    };

    const leftLeg = buildLeg(true, mL);
    const rightLeg = buildLeg(false, mR);
    this.hipL = leftLeg.hip;
    this.legL = leftLeg.leg;
    this.kneeL = leftLeg.knee;
    this.footL = leftLeg.foot;
    this.hipR = rightLeg.hip;
    this.legR = rightLeg.leg;
    this.kneeR = rightLeg.knee;
    this.footR = rightLeg.foot;
  }

  _buildRevolverMesh(attachedToHand = false) {
    const g = this.gradientMap;
    const tag = attachedToHand ? "R" : null;
    const mSteel = this._track(makeMat(PALETTE.steelBase, g), tag, PALETTE.steelSh);
    const mSteelSh = this._track(makeMat(PALETTE.steelSh, g), tag, PALETTE.steelSh);
    const mWood = this._track(makeMat(PALETTE.woodGrip, g), tag, PALETTE.woodGrip);

    const rev = new THREE.Group();
    rev.name = attachedToHand ? "HeldRevolver" : "RevolverRoot";

    const gun = new THREE.Group();
    gun.position.set(0, attachedToHand ? 0.02 : 0.22, 0.02);
    rev.add(gun);

    gun.add(makeBox(0.105, 0.13, 0.44, mSteel, 0, 0.085, 0.23));
    gun.add(makeBox(0.08, 0.06, 0.28, mSteelSh, 0, 0.015, 0.19));
    gun.add(makeBox(0.115, 0.14, 0.22, mSteelSh, 0, 0.05, -0.04));

    const grip = new THREE.Group();
    grip.position.set(0, -0.07, -0.13);
    grip.rotation.x = -0.32;
    grip.add(makeBox(0.095, 0.22, 0.13, mWood, 0, 0, 0));
    gun.add(grip);

    if (!attachedToHand) {
      const mHand = this._track(makeMat(PALETTE.skinBase, g));
      gun.add(makeBox(0.13, 0.14, 0.15, mHand, 0, -0.04, -0.11));
    }

    return rev;
  }

  resetPose() {
    this.hips.position.set(0, 0.86, 0);
    this.hips.rotation.set(0, 0, 0);
    this.torso.rotation.set(0, 0, 0);
    this.torso.position.set(0, 0.09, 0);
    this.neck.rotation.set(0, 0, 0);
    this.head.rotation.set(0, 0, 0);
    this.backpack.position.set(0, 0.30, -0.22);
    this.backpack.rotation.set(0, 0, 0);
    this.heldRevolver.rotation.set(Math.PI / 2, 0, 0);

    for (const grp of [this.armL, this.forearmL, this.handL, this.armR, this.forearmR, this.handR, this.legL, this.kneeL, this.footL, this.legR, this.kneeR, this.footR]) {
      grp.rotation.set(0, 0, 0);
    }
  }

  /**
   * Two-handed close combat revolver grip strictly locked to upper torso (zero independent phase lag).
   */
  _applyTwoHandGrip(spineForwardRad = 0.0) {
    this.armR.rotation.set(-0.46 - spineForwardRad * 0.65, 0.26, -0.03);
    this.forearmR.rotation.set(-1.05, 0.12, 0.0);
    this.handR.rotation.set(0.0, -0.28, 0.0);

    this.armL.rotation.set(-0.52 - spineForwardRad * 0.65, -0.44, 0.08);
    this.forearmL.rotation.set(-1.08, -0.28, -0.08);
    this.handL.rotation.set(0.0, 0.20, 0.0);
  }

  /**
   * Unified Single-Spine 12-frame Run lower-body + spine bounce (~2 px total bounce, balanced ±35° stride).
   */
  _applySingleSpineRun12(t, params) {
    const { strideAmp = 1.0, leanDeg = 9.5 } = params;
    const phase = t * Math.PI * 2;
    const doublePhase = phase * 2.0;

    // Subtle crisp 2px full-range vertical bounce (Down -1px, Passing 0px, Push-off +1px)
    const verticalWave = Math.cos(doublePhase - 4.19);
    this.hips.position.y = 0.825 + 0.045 * verticalWave;

    const leanRad = THREE.MathUtils.degToRad(leanDeg);
    const strideCos = Math.cos(phase);

    // Unified hip + torso forward lean (~9.5 deg total) and clean counter-twist
    this.hips.rotation.x = leanRad * 0.35;
    this.hips.rotation.y = 0.10 * strideCos * strideAmp;
    this.torso.rotation.x = leanRad * 0.65;
    this.torso.rotation.y = -0.10 * strideCos * strideAmp;
    // Neck & head move directly as part of spine without awkward wobbling or lag
    this.neck.rotation.x = -leanRad * 0.35;
    this.head.rotation.x = -leanRad * 0.25;

    // Backpack follows torso solidly (tiny 0-1px settle max)
    this.backpack.position.y = 0.30 + 0.008 * verticalWave;

    // Balanced stride angles (±35 deg = 0.61 rad max thigh swing for tall 20px legs!)
    const legLPhase = phase - 0.26;
    const legLDrive = Math.cos(legLPhase);
    const legRDrive = -legLDrive;
    const maxThighSwing = THREE.MathUtils.degToRad(35.0) * strideAmp;

    this.legL.rotation.x = -legLDrive * maxThighSwing;
    this.legR.rotation.x = -legRDrive * maxThighSwing;

    // Natural knee flexion at Passing and Down impact
    const liftL = Math.max(0.0, Math.sin(legLPhase));
    const liftR = Math.max(0.0, Math.sin(legLPhase + Math.PI));
    const downL = Math.max(0.0, Math.sin(legLPhase - 0.45));
    const downR = Math.max(0.0, Math.sin(legLPhase + Math.PI - 0.45));

    this.kneeL.rotation.x = 0.10 + 0.68 * liftL * strideAmp + 0.24 * downL;
    this.kneeR.rotation.x = 0.10 + 0.68 * liftR * strideAmp + 0.24 * downR;

    // Balanced heel-to-toe ankle roll
    this.footL.rotation.x = -0.26 * legLDrive - 0.24 * this.kneeL.rotation.x + 0.18 * liftL;
    this.footR.rotation.x = -0.26 * legRDrive - 0.24 * this.kneeR.rotation.x + 0.18 * liftR;

    return leanRad;
  }

  /**
   * 6-stage Tactical Revolver Reload (stationary legs, clear arms-only reload motion).
   */
  _applyUpperBodyReloadContinuous(u, leanComp = 0.0) {
    if (u < 0.18) {
      this.armR.rotation.set(-0.22 - leanComp * 0.5, 0.22, -0.04);
      this.forearmR.rotation.set(-0.62, 0.08, 0.0);
      this.handR.rotation.set(0.24, -0.20, 0.0);
      this.armL.rotation.set(-0.26 - leanComp * 0.5, -0.42, 0.08);
      this.forearmL.rotation.set(-0.68, -0.24, -0.08);
    } else if (u < 0.38) {
      this.armR.rotation.set(-0.26 - leanComp * 0.5, 0.22, 0.06);
      this.forearmR.rotation.set(-0.78, 0.06, 0.24);
      this.handR.rotation.set(0.26, -0.15, 0.36);
      this.heldRevolver.rotation.set(Math.PI / 2, 0, -0.44);
      this.armL.rotation.set(-0.34 - leanComp * 0.5, -0.14, 0.38);
      this.forearmL.rotation.set(-0.88, -0.12, -0.18);
    } else if (u < 0.58) {
      this.armR.rotation.set(-0.28 - leanComp * 0.5, 0.20, 0.04);
      this.forearmR.rotation.set(-0.82, 0.08, 0.16);
      this.handR.rotation.set(0.24, -0.12, 0.30);
      this.heldRevolver.rotation.set(Math.PI / 2, 0, -0.34);
      this.armL.rotation.set(0.20, 0.08, 0.44);
      this.forearmL.rotation.set(-0.68, 0.22, -0.42);
    } else if (u < 0.76) {
      this.armR.rotation.set(-0.28 - leanComp * 0.5, 0.22, 0.04);
      this.forearmR.rotation.set(-0.84, 0.08, 0.14);
      this.handR.rotation.set(0.20, -0.14, 0.22);
      this.heldRevolver.rotation.set(Math.PI / 2, 0, -0.22);
      this.armL.rotation.set(-0.44 - leanComp * 0.5, -0.32, 0.20);
      this.forearmL.rotation.set(-1.12, -0.22, -0.22);
    } else if (u < 0.90) {
      this.armR.rotation.set(-0.38 - leanComp * 0.5, 0.24, -0.04);
      this.forearmR.rotation.set(-0.96, 0.12, 0.0);
      this.handR.rotation.set(0.08, -0.24, 0.0);
      this.armL.rotation.set(-0.44 - leanComp * 0.5, -0.42, 0.10);
      this.forearmL.rotation.set(-0.98, -0.24, -0.10);
    } else {
      this._applyTwoHandGrip(leanComp);
    }
  }

  /**
   * Samples deterministic tactical pose:
   * - Idle (0..3): Calm 0px completely static standing combat stance
   * - Run (4..15): Single-spine 12-frame stride with ~9.5 deg lean & zero independent phase drift
   * - Dodge (16..21): 6-frame crouch -> slide -> recovery
   * - Reload (22..27): 0px solid lower body, upper arms-only revolver reload
   * - Run-Reload (12f separate sheet): Single-spine 12-frame Run + smooth continuous Reload
   */
  applyPose(clipName, t, params = {}) {
    this.resetPose();
    const { leanDeg = 9.5, strideAmp = 1.0 } = params;

    if (clipName === "idle") {
      // Calm, steady EthrA idle: 0px body/head/weapon bounce, clean athletic split stance
      this.hips.position.y = 0.855;
      this.legL.rotation.x = -0.09;
      this.kneeL.rotation.x = 0.14;
      this.footL.rotation.x = -0.05;
      this.legR.rotation.x = 0.09;
      this.kneeR.rotation.x = 0.12;
      this.footR.rotation.x = -0.12;
      this._applyTwoHandGrip(0.0);
      return;
    }

    if (clipName === "run") {
      const leanRad = this._applySingleSpineRun12(t, { leanDeg, strideAmp });
      this._applyTwoHandGrip(leanRad);
      return;
    }

    if (clipName === "dodge") {
      const idx = Math.floor(t * 6) % 6;
      if (idx === 0) {
        this.hips.position.y = 0.66;
        this.hips.rotation.x = 0.12;
        this.torso.rotation.x = 0.24;
        this.head.rotation.x = -0.22;
        this.legR.rotation.x = -0.52;
        this.kneeR.rotation.x = 0.86;
        this.legL.rotation.x = 0.44;
        this.kneeL.rotation.x = 0.50;
        this._applyTwoHandGrip(0.36);
      } else if (idx === 1) {
        this.hips.position.y = 0.54;
        this.hips.rotation.x = -0.16;
        this.torso.rotation.x = 0.14;
        this.legR.rotation.x = -0.92;
        this.kneeR.rotation.x = 0.36;
        this.legL.rotation.x = 0.72;
        this.kneeL.rotation.x = 0.82;
        this._applyTwoHandGrip(0.14);
      } else if (idx === 2) {
        this.hips.position.y = 0.46;
        this.hips.rotation.x = -0.28;
        this.torso.rotation.x = -0.16;
        this.head.rotation.x = 0.24;
        this.legR.rotation.x = -1.10;
        this.kneeR.rotation.x = 0.18;
        this.legL.rotation.x = 0.80;
        this.kneeL.rotation.x = 1.00;
        this._applyTwoHandGrip(-0.18);
      } else if (idx === 3) {
        this.hips.position.y = 0.58;
        this.torso.rotation.x = 0.20;
        this.legR.rotation.x = -0.56;
        this.kneeR.rotation.x = 0.74;
        this.legL.rotation.x = 0.42;
        this.kneeL.rotation.x = 0.52;
        this._applyTwoHandGrip(0.20);
      } else if (idx === 4) {
        this.hips.position.y = 0.74;
        this.torso.rotation.x = 0.22;
        this.legR.rotation.x = -0.30;
        this.kneeR.rotation.x = 0.44;
        this.legL.rotation.x = 0.24;
        this.kneeL.rotation.x = 0.34;
        this._applyTwoHandGrip(0.22);
      } else {
        this.hips.position.y = 0.84;
        this.legL.rotation.x = -0.09;
        this.kneeL.rotation.x = 0.14;
        this.legR.rotation.x = 0.09;
        this.kneeR.rotation.x = 0.12;
        this._applyTwoHandGrip(0.0);
      }
      return;
    }

    if (clipName === "reload") {
      // Lower body stays 0px rock-solid; only arms animate Reload
      this.hips.position.y = 0.855;
      this.legL.rotation.x = -0.09;
      this.kneeL.rotation.x = 0.14;
      this.footL.rotation.x = -0.05;
      this.legR.rotation.x = 0.09;
      this.kneeR.rotation.x = 0.12;
      this.footR.rotation.x = -0.12;
      this._applyUpperBodyReloadContinuous(t, 0.0);
      return;
    }

    if (clipName === "run_reload") {
      const leanRad = this._applySingleSpineRun12(t, { leanDeg, strideAmp });
      this._applyUpperBodyReloadContinuous(t, leanRad);
    }
  }

  dispose() {
    this.gradientMap.dispose();
    for (const t of this.textures) t.dispose();
    for (const m of this.materials) m.dispose();
  }
}
