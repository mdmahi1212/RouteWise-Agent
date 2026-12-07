// Procedural 3D models for the warehouse: racks, obstacles, packages, robots.
// Each static model merges its parts into one or two meshes with vertex
// colors, so a large warehouse stays at a few hundred draw calls.
import * as THREE from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

import { ROBOT_COLORS } from "./palette.js";
export { ROBOT_COLORS };

const steelMaterial = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.45, metalness: 0.55 });
const goodsMaterial = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0.0 });
const plasticMaterial = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55, metalness: 0.05 });

const CARDBOARD = ["#c49a6c", "#b8895a", "#d2ab7c", "#a8794a", "#c9a475"];

// ---------- helpers ----------
export function seeded(seed) {
  let t = seed >>> 0;
  return () => {
    t += 0x6d2b79f5;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

function part(geometry, color, x = 0, y = 0, z = 0, rotation = null) {
  const g = geometry.index ? geometry.toNonIndexed() : geometry.clone();
  if (rotation) g.applyMatrix4(new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(...rotation)));
  g.translate(x, y, z);
  const c = new THREE.Color(color);
  const colors = new Float32Array(g.attributes.position.count * 3);
  for (let i = 0; i < colors.length; i += 3) {
    colors[i] = c.r; colors[i + 1] = c.g; colors[i + 2] = c.b;
  }
  g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  return g;
}

function box(w, h, d, color, x, y, z, rotation) {
  return part(new THREE.BoxGeometry(w, h, d), color, x, y, z, rotation);
}

function mesh(parts, material, { cast = true, receive = true } = {}) {
  const m = new THREE.Mesh(mergeGeometries(parts), material);
  m.castShadow = cast;
  m.receiveShadow = receive;
  for (const g of parts) g.dispose();
  return m;
}

function shade(hex, amount) {
  return new THREE.Color(hex).offsetHSL(0, 0, amount).getStyle();
}

// ---------- shelf rack ----------
// Shelves are drawn with GPU instancing: one rack frame shared by every
// shelf, plus a few variants of the goods stored on it.
export const SHELF_GOODS_VARIANTS = 6;
export { steelMaterial, goodsMaterial };
let shelfGeometryCache = null;

export function shelfGeometries() {
  if (shelfGeometryCache) return shelfGeometryCache;
  const H = 1.72;
  const steel = [];
  for (const sx of [-0.42, 0.42]) {
    for (const sz of [-0.42, 0.42]) steel.push(box(0.06, H, 0.06, "#1f4f99", sx, H / 2, sz));
  }
  const levels = [0.14, 0.7, 1.26];
  for (const y of levels) {
    steel.push(box(0.9, 0.07, 0.05, "#f76707", 0, y, -0.42));
    steel.push(box(0.9, 0.07, 0.05, "#f76707", 0, y, 0.42));
    steel.push(box(0.84, 0.025, 0.84, "#aeb6c2", 0, y + 0.045, 0));
  }
  steel.push(box(0.9, 0.05, 0.05, "#173d78", 0, H - 0.02, -0.42));
  steel.push(box(0.9, 0.05, 0.05, "#173d78", 0, H - 0.02, 0.42));
  const goods = [];
  for (let v = 0; v < SHELF_GOODS_VARIANTS; v++) goods.push(mergeGeometries(shelfGoods(v * 7919 + 3, levels)));
  shelfGeometryCache = { steel: mergeGeometries(steel), goods };
  return shelfGeometryCache;
}

function shelfGoods(seed, levels) {
  const rand = seeded(seed);
  const goods = [];
  for (const y of levels) {
    let x = -0.38;
    while (x < 0.3) {
      const w = 0.18 + rand() * 0.22;
      if (x + w > 0.4) break;
      const h = 0.16 + rand() * 0.3;
      const d = 0.35 + rand() * 0.42;
      const tote = rand() < 0.15;
      const color = tote ? (rand() < 0.5 ? "#3b6fb6" : "#64748b") : CARDBOARD[Math.floor(rand() * CARDBOARD.length)];
      if (rand() > 0.12) {
        goods.push(box(w - 0.02, h, d, color, x + w / 2, y + 0.06 + h / 2, (rand() - 0.5) * (0.8 - d)));
        if (!tote && h > 0.22) goods.push(box(w - 0.015, 0.012, 0.05, "#e9d8b4", x + w / 2, y + 0.06 + h, 0));
      }
      x += w + 0.015;
    }
  }
  return goods;
}

// ---------- obstacles ----------
let hazardTexture = null;
function hazardDecal() {
  if (!hazardTexture) {
    const c = document.createElement("canvas");
    c.width = c.height = 128;
    const g = c.getContext("2d");
    g.fillStyle = "#facc15";
    g.fillRect(0, 0, 128, 128);
    g.fillStyle = "#111827";
    for (let i = -128; i < 256; i += 24) {
      g.beginPath();
      g.moveTo(i, 0); g.lineTo(i + 12, 0); g.lineTo(i + 12 - 128, 128); g.lineTo(i - 128, 128);
      g.closePath(); g.fill();
    }
    g.globalCompositeOperation = "destination-out";
    g.fillRect(14, 14, 100, 100);
    hazardTexture = new THREE.CanvasTexture(c);
    hazardTexture.colorSpace = THREE.SRGBColorSpace;
    hazardTexture.anisotropy = 4;
  }
  const decal = new THREE.Mesh(
    new THREE.PlaneGeometry(0.96, 0.96),
    new THREE.MeshStandardMaterial({ map: hazardTexture, transparent: true, roughness: 0.8 })
  );
  decal.rotation.x = -Math.PI / 2;
  decal.position.y = 0.006;
  decal.receiveShadow = true;
  return decal;
}

function crate(size, x, y, z, rotY) {
  const wood = "#9a6a3a";
  const slat = "#6f4824";
  const parts = [box(size, size, size, wood, 0, 0, 0)];
  const s = size / 2 + 0.006;
  for (const yy of [-size * 0.32, size * 0.32]) {
    parts.push(box(size + 0.012, size * 0.12, 0.012, slat, 0, yy, s));
    parts.push(box(size + 0.012, size * 0.12, 0.012, slat, 0, yy, -s));
    parts.push(box(0.012, size * 0.12, size + 0.012, slat, s, yy, 0));
    parts.push(box(0.012, size * 0.12, size + 0.012, slat, -s, yy, 0));
  }
  parts.push(box(size * 0.12, 0.012, size + 0.012, slat, 0, s, 0));
  const m = new THREE.Matrix4().makeRotationY(rotY).setPosition(x, y, z);
  for (const p of parts) p.applyMatrix4(m);
  return parts;
}

export function createObstacle(variant, seed) {
  const rand = seeded(seed);
  const group = new THREE.Group();
  group.add(hazardDecal());
  let parts = [];
  if (variant === "cone") {
    const spots = [[-0.2, -0.18], [0.2, -0.15], [0, 0.2]];
    for (const [x, z] of spots) {
      parts.push(box(0.26, 0.03, 0.26, "#ea580c", x, 0.015, z));
      parts.push(part(new THREE.ConeGeometry(0.1, 0.46, 20), "#f97316", x, 0.26, z));
      parts.push(part(new THREE.CylinderGeometry(0.066, 0.078, 0.08, 20), "#f8fafc", x, 0.25, z));
      parts.push(part(new THREE.CylinderGeometry(0.035, 0.045, 0.05, 20), "#f8fafc", x, 0.4, z));
    }
    group.add(mesh(parts, plasticMaterial));
  } else if (variant === "barrier") {
    for (const x of [-0.38, 0.38]) {
      parts.push(box(0.12, 0.05, 0.34, "#374151", x, 0.025, 0));
      parts.push(box(0.05, 0.72, 0.05, "#d1d5db", x, 0.38, 0));
    }
    const segments = 7;
    const width = 0.84 / segments;
    for (let i = 0; i < segments; i++) {
      const color = i % 2 === 0 ? "#facc15" : "#111827";
      const x = -0.42 + width * (i + 0.5);
      parts.push(box(width, 0.11, 0.05, color, x, 0.62, 0));
      parts.push(box(width, 0.08, 0.05, i % 2 === 0 ? "#111827" : "#facc15", x, 0.34, 0));
    }
    parts.push(part(new THREE.SphereGeometry(0.04, 12, 8), "#ef4444", -0.38, 0.76, 0));
    parts.push(part(new THREE.SphereGeometry(0.04, 12, 8), "#ef4444", 0.38, 0.76, 0));
    group.add(mesh(parts, plasticMaterial));
    group.rotation.y = rand() < 0.5 ? 0 : Math.PI / 2;
  } else if (variant === "pallet") {
    for (let i = 0; i < 5; i++) parts.push(box(0.86, 0.025, 0.13, "#c8a26b", 0, 0.115, -0.36 + i * 0.18));
    for (const x of [-0.36, 0, 0.36]) {
      for (const z of [-0.36, 0, 0.36]) parts.push(box(0.12, 0.08, 0.12, "#a9814d", x, 0.06, z));
    }
    for (const x of [-0.36, 0, 0.36]) parts.push(box(0.12, 0.02, 0.86, "#b8925c", x, 0.01, 0));
    const goods = [];
    for (const x of [-0.19, 0.19]) {
      for (const z of [-0.19, 0.19]) {
        const levels = 1 + Math.floor(rand() * 2);
        for (let l = 0; l < levels; l++) {
          goods.push(box(0.36, 0.3, 0.36, CARDBOARD[Math.floor(rand() * CARDBOARD.length)], x, 0.28 + l * 0.31, z));
        }
      }
    }
    group.add(mesh(parts, goodsMaterial));
    group.add(mesh(goods, goodsMaterial));
    const wrap = new THREE.Mesh(
      new THREE.BoxGeometry(0.8, 0.64, 0.8),
      new THREE.MeshPhysicalMaterial({ color: "#dbeafe", transparent: true, opacity: 0.16, roughness: 0.1, depthWrite: false })
    );
    wrap.position.y = 0.45;
    group.add(wrap);
  } else {
    parts = parts.concat(crate(0.62, (rand() - 0.5) * 0.1, 0.31, (rand() - 0.5) * 0.1, rand() * 0.4));
    if (rand() < 0.7) parts = parts.concat(crate(0.44, (rand() - 0.5) * 0.1, 0.84, (rand() - 0.5) * 0.1, rand() * 1.2));
    group.add(mesh(parts, goodsMaterial));
  }
  return group;
}

// ---------- pickup package ----------
let beamTexture = null;
function beamAlpha() {
  if (!beamTexture) {
    const c = document.createElement("canvas");
    c.width = 4; c.height = 128;
    const g = c.getContext("2d");
    const grad = g.createLinearGradient(0, 0, 0, 128);
    grad.addColorStop(0, "#000");
    grad.addColorStop(1, "#fff");
    g.fillStyle = grad;
    g.fillRect(0, 0, 4, 128);
    beamTexture = new THREE.CanvasTexture(c);
  }
  return beamTexture;
}

export function createPackageMesh(size = 0.34) {
  const color = "#c9955a";
  const parts = [
    box(size, size * 0.85, size, color, 0, 0, 0),
    box(size + 0.006, size * 0.85 + 0.006, 0.06, "#e9d8b4", 0, 0, 0),
    box(0.05, 0.004, size * 0.5, "#f8fafc", size * 0.22, size * 0.425 + 0.003, size * 0.15),
  ];
  return mesh(parts, goodsMaterial);
}

export function createPickup() {
  const group = new THREE.Group();
  const color = new THREE.Color("#b7793d");

  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.3, 0.4, 48),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.95, side: THREE.DoubleSide })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.012;
  group.add(ring);

  const beam = new THREE.Mesh(
    new THREE.CylinderGeometry(0.33, 0.33, 1.5, 32, 1, true),
    new THREE.MeshBasicMaterial({
      color, transparent: true, opacity: 0.16, alphaMap: beamAlpha(),
      depthWrite: false, side: THREE.DoubleSide,
    })
  );
  beam.position.y = 0.75;
  group.add(beam);

  const pkg = createPackageMesh();
  pkg.position.y = 0.32;
  group.add(pkg);

  group.userData = { ring, beam, pkg, phase: Math.random() * Math.PI * 2 };
  return group;
}

export function setPickupColor(pickup, hex) {
  const color = new THREE.Color(hex);
  pickup.userData.ring.material.color.copy(color);
  pickup.userData.beam.material.color.copy(color);
}

// ---------- robot ----------
let glowTexture = null;
function glow() {
  if (!glowTexture) {
    const c = document.createElement("canvas");
    c.width = c.height = 128;
    const g = c.getContext("2d");
    const grad = g.createRadialGradient(64, 64, 8, 64, 64, 64);
    grad.addColorStop(0, "rgba(255,255,255,0.9)");
    grad.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 128, 128);
    glowTexture = new THREE.CanvasTexture(c);
  }
  return glowTexture;
}

export function createRobot(hex) {
  const color = new THREE.Color(hex);
  const root = new THREE.Group();
  const body = new THREE.Group();
  root.add(body);

  const shell = new THREE.MeshStandardMaterial({ color: "#e8ecf2", roughness: 0.35, metalness: 0.25 });
  const dark = new THREE.MeshStandardMaterial({ color: "#1f2937", roughness: 0.6, metalness: 0.3 });
  const accent = new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.35, roughness: 0.4 });
  const headlight = new THREE.MeshStandardMaterial({ color: "#e0f2fe", emissive: "#e0f2fe", emissiveIntensity: 1.2 });
  const taillight = new THREE.MeshStandardMaterial({ color: "#ef4444", emissive: "#ef4444", emissiveIntensity: 1.0 });

  const add = (geometry, material, x, y, z, cast = true) => {
    const m = new THREE.Mesh(geometry, material);
    m.position.set(x, y, z);
    m.castShadow = cast;
    m.receiveShadow = true;
    body.add(m);
    return m;
  };

  add(new THREE.BoxGeometry(0.78, 0.07, 0.78), dark, 0, 0.095, 0);
  add(new THREE.BoxGeometry(0.72, 0.2, 0.72), shell, 0, 0.2, 0);
  add(new THREE.BoxGeometry(0.735, 0.035, 0.735), accent, 0, 0.235, 0, false);
  add(new THREE.BoxGeometry(0.6, 0.03, 0.6), dark, 0, 0.315, 0);
  // Lights: front is +z.
  for (const x of [-0.2, 0.2]) {
    add(new THREE.BoxGeometry(0.12, 0.04, 0.01), headlight, x, 0.18, 0.362, false);
    add(new THREE.BoxGeometry(0.1, 0.035, 0.01), taillight, x, 0.18, -0.362, false);
  }
  // Sensor mast with a spinning lidar head.
  add(new THREE.CylinderGeometry(0.018, 0.018, 0.28, 10), dark, 0, 0.46, -0.27);
  const lidar = new THREE.Group();
  lidar.position.set(0, 0.62, -0.27);
  body.add(lidar);
  const head = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.07, 0.07, 20), dark);
  head.castShadow = true;
  lidar.add(head);
  const eye = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.025, 0.02), accent);
  eye.position.set(0, 0, 0.065);
  lidar.add(eye);

  // Wheels in pivots so they can spin around the axle.
  const wheelMaterial = new THREE.MeshStandardMaterial({ color: "#0b0f19", roughness: 0.9 });
  const hubMaterial = new THREE.MeshStandardMaterial({ color: "#9ca3af", roughness: 0.4, metalness: 0.6 });
  const wheels = [];
  for (const x of [-0.34, 0.34]) {
    for (const z of [-0.24, 0.24]) {
      const pivot = new THREE.Group();
      pivot.position.set(x, 0.085, z);
      const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.085, 0.06, 20), wheelMaterial);
      tire.rotation.z = Math.PI / 2;
      tire.castShadow = true;
      const hub = new THREE.Mesh(new THREE.BoxGeometry(0.065, 0.11, 0.03), hubMaterial);
      pivot.add(tire, hub);
      body.add(pivot);
      wheels.push(pivot);
    }
  }

  const halo = new THREE.Mesh(
    new THREE.PlaneGeometry(1.5, 1.5),
    new THREE.MeshBasicMaterial({ map: glow(), color, transparent: true, opacity: 0.35, depthWrite: false })
  );
  halo.rotation.x = -Math.PI / 2;
  halo.position.y = 0.01;
  root.add(halo);

  const cargo = new THREE.Group();
  cargo.position.y = 0.33;
  body.add(cargo);

  root.userData = { body, lidar, wheels, cargo, halo, accent, yaw: 0, targetYaw: 0 };
  return root;
}

// ---------- home pad ----------
export function createHomePad(hex, label) {
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  g.fillStyle = "#ffffff";
  g.fillRect(0, 0, 256, 256);
  g.strokeStyle = hex;
  g.lineWidth = 14;
  g.strokeRect(14, 14, 228, 228);
  g.setLineDash([18, 14]);
  g.lineWidth = 4;
  g.strokeRect(40, 40, 176, 176);
  g.fillStyle = hex;
  g.font = "bold 64px Segoe UI, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(label, 128, 128);
  const texture = new THREE.CanvasTexture(c);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  const pad = new THREE.Mesh(
    new THREE.PlaneGeometry(0.96, 0.96),
    new THREE.MeshStandardMaterial({ map: texture, roughness: 0.7, transparent: true })
  );
  pad.rotation.x = -Math.PI / 2;
  pad.position.y = 0.008;
  pad.receiveShadow = true;
  return pad;
}
