import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { FBXLoader } from "three/addons/loaders/FBXLoader.js";
import { createToonGradientTexture } from "./rig.js";

/**
 * Loads user-uploaded .glb / .gltf / .fbx character models and provides deterministic AnimationMixer sampling.
 */
export class CustomModelManager {
  constructor() {
    this.gltfLoader = new GLTFLoader();
    this.fbxLoader = new FBXLoader();
    this.container = new THREE.Group();
    this.container.name = "CustomModelRoot";
    this.model = null;
    this.mixer = null;
    this.clips = [];
    this.actions = new Map();
    this.scale = 1.0;
    this.yOffsetDeg = 0;
    this.baseBox = null;
    this.gradientMap = createToonGradientTexture(3);
  }

  async loadFile(file) {
    const ext = file.name.split(".").pop().toLowerCase();
    const url = URL.createObjectURL(file);

    try {
      this.clear();
      let sceneObj = null;
      let animations = [];

      if (ext === "glb" || ext === "gltf") {
        const gltf = await this.gltfLoader.loadAsync(url);
        sceneObj = gltf.scene || gltf.scenes[0];
        animations = gltf.animations || [];
      } else if (ext === "fbx") {
        const fbx = await this.fbxLoader.loadAsync(url);
        sceneObj = fbx;
        animations = fbx.animations || [];
      } else {
        throw new Error(`Unsupported file format: .${ext}. Use .glb, .gltf, or .fbx.`);
      }

      this.model = sceneObj;
      this.clips = animations;
      this.container.add(this.model);

      // Keep crisp texture sampling & optional toon-friendly response
      this.model.traverse((child) => {
        if (child.isMesh) {
          const mats = Array.isArray(child.material) ? child.material : [child.material];
          for (const m of mats) {
            if (!m) continue;
            if (m.map) {
              m.map.magFilter = THREE.NearestFilter;
              m.map.needsUpdate = true;
            }
          }
        }
      });

      this.mixer = new THREE.AnimationMixer(this.model);
      for (let i = 0; i < this.clips.length; i++) {
        const clip = this.clips[i];
        const action = this.mixer.clipAction(clip);
        this.actions.set(i, action);
      }

      this.autoCenterAndFit();
      return {
        name: file.name,
        clips: this.clips.map((c, idx) => ({
          index: idx,
          name: c.name || `Clip ${idx + 1}`,
          duration: c.duration
        }))
      };
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  autoCenterAndFit(targetHeight = 1.85) {
    if (!this.model) return { scale: 1.0 };
    this.model.scale.setScalar(1);
    this.model.position.set(0, 0, 0);
    this.container.updateMatrixWorld(true);

    const box = new THREE.Box3().setFromObject(this.model);
    const size = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(size);
    box.getCenter(center);

    const fitScale = size.y > 0.001 ? targetHeight / size.y : 1.0;
    this.scale = Number(fitScale.toFixed(3));
    this.applyTransform();
    return { scale: this.scale };
  }

  applyTransform() {
    if (!this.model) return;
    this.model.scale.setScalar(this.scale);
    this.model.rotation.set(0, THREE.MathUtils.degToRad(this.yOffsetDeg), 0);
    this.model.position.set(0, 0, 0);
    this.container.updateMatrixWorld(true);

    // Measure post-scale bbox to center X/Z and snap lowest vertex to y = 0
    const box = new THREE.Box3().setFromObject(this.model);
    const center = new THREE.Vector3();
    box.getCenter(center);
    this.model.position.set(-center.x, -box.min.y, -center.z);
    this.container.updateMatrixWorld(true);
  }

  setScale(scale) {
    this.scale = Math.max(0.01, scale);
    this.applyTransform();
  }

  setYOffsetDeg(deg) {
    this.yOffsetDeg = deg;
    this.applyTransform();
  }

  /**
   * Deterministic AnimationMixer sampling without playing live time drift.
   */
  sampleClip(clipIndex, tNormalized) {
    if (!this.mixer || clipIndex < 0 || clipIndex >= this.clips.length) {
      return;
    }
    this.mixer.stopAllAction();
    const clip = this.clips[clipIndex];
    const action = this.actions.get(clipIndex);
    if (!action || !clip) return;

    action.reset();
    action.enabled = true;
    action.setEffectiveWeight(1.0);
    action.play();
    const duration = Math.max(0.0001, clip.duration);
    const clampedT = ((tNormalized % 1) + 1) % 1;
    action.time = clampedT * duration;
    this.mixer.update(0);
    this.container.updateMatrixWorld(true);
  }

  clear() {
    if (this.mixer) {
      this.mixer.stopAllAction();
      this.mixer = null;
    }
    this.actions.clear();
    this.clips = [];
    if (this.model) {
      this.container.remove(this.model);
      this.model = null;
    }
  }
}
