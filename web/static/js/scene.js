// Three.js warehouse world: floor, objects, robots, routes, search overlay,
// camera modes and tile picking. main.js owns the simulation state and
// calls into this class; this class owns everything that is drawn.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { CSS2DRenderer, CSS2DObject } from "three/addons/renderers/CSS2DRenderer.js";
import {
  ROBOT_COLORS, createHomePad, createObstacle, createPackageMesh,
  createPickup, createRobot, setPickupColor,
  SHELF_GOODS_VARIANTS, goodsMaterial, shelfGeometries, steelMaterial,
} from "./models.js";

const TAU = Math.PI * 2;

function cellSeed(r, c) {
  return (r * 7919 + c * 104729 + 17) >>> 0;
}

function label(text, className, color) {
  const el = document.createElement("div");
  el.className = "tag " + className;
  el.textContent = text;
  if (color) el.style.color = color;
  return new CSS2DObject(el);
}

function arrowTexture() {
  const c = document.createElement("canvas");
  c.width = 64; c.height = 64;
  const g = c.getContext("2d");
  g.fillStyle = "rgba(255,255,255,0.7)";
  g.fillRect(0, 22, 64, 20);
  g.fillStyle = "#fff";
  g.beginPath();
  g.moveTo(18, 10); g.lineTo(46, 32); g.lineTo(18, 54); g.lineTo(28, 32);
  g.closePath(); g.fill();
  const t = new THREE.CanvasTexture(c);
  t.wrapS = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function concreteTexture() {
  const size = 256;
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const g = c.getContext("2d");
  g.fillStyle = "#d4d8de";
  g.fillRect(0, 0, size, size);
  const img = g.getImageData(0, 0, size, size);
  for (let i = 0; i < img.data.length; i += 4) {
    const n = (Math.random() - 0.5) * 10;
    img.data[i] += n; img.data[i + 1] += n; img.data[i + 2] += n;
  }
  g.putImageData(img, 0, 0);
  // Tile seams.
  g.strokeStyle = "rgba(120,128,140,0.35)";
  g.lineWidth = 2;
  g.strokeRect(0, 0, size, size);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function stripeTexture() {
  const c = document.createElement("canvas");
  c.width = 128; c.height = 32;
  const g = c.getContext("2d");
  g.fillStyle = "#facc15";
  g.fillRect(0, 0, 128, 32);
  g.fillStyle = "#111827";
  for (let x = -32; x < 160; x += 32) {
    g.beginPath();
    g.moveTo(x, 32); g.lineTo(x + 16, 32); g.lineTo(x + 32, 0); g.lineTo(x + 16, 0);
    g.closePath(); g.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export class WarehouseScene {
  constructor(container, { onCellClick, onCellHover } = {}) {
    this.container = container;
    this.onCellClick = onCellClick || (() => {});
    this.onCellHover = onCellHover || (() => {});
    this.rows = 0;
    this.cols = 0;
    this.cellObjects = new Map();
    this.shelves = new Map(); // "r,c" -> { r, c, variant, flip, scale }
    this.shelfMeshes = [];
    this.pickups = new Map();
    this.robots = [];
    this.homePads = [];
    this.ribbons = [];
    this.effects = [];
    this.frameCallbacks = [];
    this.view = "orbit";
    this.followIndex = null;
    this.followHeight = 11;
    this.cameraGoal = null;
    this.clock = new THREE.Clock();

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.0;
    container.appendChild(this.renderer.domElement);

    this.labels = new CSS2DRenderer();
    this.labels.domElement.className = "label-layer";
    container.appendChild(this.labels.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color("#e6e9ee");
    this.scene.fog = new THREE.Fog("#e6e9ee", 60, 160);
    this.paused = false;

    this.camera = new THREE.PerspectiveCamera(42, 1, 0.1, 400);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.maxPolarAngle = 1.42;
    this.controls.minDistance = 3;
    this.renderer.domElement.addEventListener("wheel", (e) => this._followWheel(e), { passive: false });
    this.controls.maxDistance = 140;
    this.controls.mouseButtons = { LEFT: THREE.MOUSE.ROTATE, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.PAN };
    this.controls.addEventListener("start", () => { this.cameraGoal = null; });

    this._setupLights();
    this.world = new THREE.Group();
    this.scene.add(this.world);
    this.objectsGroup = new THREE.Group();
    this.overlayGroup = new THREE.Group();
    this.world.add(this.objectsGroup, this.overlayGroup);

    this.arrowMap = arrowTexture();
    this.concrete = concreteTexture();
    this.stripes = stripeTexture();
    this._setupCursor();

    this._setupPicking();
    new ResizeObserver(() => this._resize()).observe(container);
    this._resize();
    this.renderer.setAnimationLoop(() => this._frame());
  }

  // ---------- coordinates ----------
  toWorld(r, c, y = 0) {
    return new THREE.Vector3(c - this.cols / 2 + 0.5, y, r - this.rows / 2 + 0.5);
  }

  // ---------- setup ----------
  _setupLights() {
    this.scene.add(new THREE.HemisphereLight("#ffffff", "#aab2bf", 1.3));
    this.sun = new THREE.DirectionalLight("#ffffff", 2.0);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.sun.shadow.bias = -0.0004;
    this.sun.shadow.normalBias = 0.02;
    this.scene.add(this.sun, this.sun.target);
    const rim = new THREE.DirectionalLight("#ffffff", 0.45);
    rim.position.set(-30, 18, -25);
    this.scene.add(rim);
  }

  _setupCursor() {
    const plane = new THREE.PlaneGeometry(0.98, 0.98);
    plane.rotateX(-Math.PI / 2);
    this.cursorFill = new THREE.Mesh(plane, new THREE.MeshBasicMaterial({ color: "#1c6ed6", transparent: true, opacity: 0.2, depthWrite: false }));
    this.cursorEdge = new THREE.LineSegments(
      new THREE.EdgesGeometry(plane),
      new THREE.LineBasicMaterial({ color: "#1c6ed6", transparent: true, opacity: 0.9 })
    );
    this.cursor = new THREE.Group();
    this.cursor.add(this.cursorFill, this.cursorEdge);
    this.cursor.position.y = 0.02;
    this.cursor.visible = false;
    this.scene.add(this.cursor);
  }

  _setupPicking() {
    const dom = this.renderer.domElement;
    const raycaster = new THREE.Raycaster();
    const ground = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    const pointer = new THREE.Vector2();
    const hit = new THREE.Vector3();
    let down = null;

    const cellAt = (event) => {
      const rect = dom.getBoundingClientRect();
      pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
      raycaster.setFromCamera(pointer, this.camera);
      if (!raycaster.ray.intersectPlane(ground, hit)) return null;
      const c = Math.floor(hit.x + this.cols / 2);
      const r = Math.floor(hit.z + this.rows / 2);
      if (r < 0 || c < 0 || r >= this.rows || c >= this.cols) return null;
      return [r, c];
    };

    dom.addEventListener("pointermove", (event) => {
      const cell = cellAt(event);
      this.hoverCell = cell;
      this.onCellHover(cell);
    });
    dom.addEventListener("pointerleave", () => {
      this.hoverCell = null;
      this.onCellHover(null);
    });
    dom.addEventListener("pointerdown", (event) => { down = { x: event.clientX, y: event.clientY, button: event.button }; });
    dom.addEventListener("pointerup", (event) => {
      if (!down) return;
      const moved = Math.hypot(event.clientX - down.x, event.clientY - down.y);
      const button = down.button;
      down = null;
      if (moved > 5 || button === 1) return;
      const cell = cellAt(event);
      if (cell) this.onCellClick(cell[0], cell[1], button === 2 ? "erase" : "place");
    });
    dom.addEventListener("contextmenu", (event) => event.preventDefault());
  }

  _resize() {
    const { clientWidth: w, clientHeight: h } = this.container;
    if (!w || !h) return;
    this.renderer.setSize(w, h);
    this.labels.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  // ---------- floor ----------
  setGrid(rows, cols) {
    this.rows = rows;
    this.cols = cols;
    this.clearAll();
    if (this.floor) {
      this.world.remove(this.floor);
      this.floor.traverse((o) => { o.geometry?.dispose(); });
    }
    const floor = new THREE.Group();
    const margin = 0.6;

    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(400, 400),
      new THREE.MeshStandardMaterial({ color: "#dfe3e8", roughness: 1 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -0.13;
    ground.receiveShadow = true;
    floor.add(ground);

    const concrete = this.concrete.clone();
    concrete.repeat.set(cols, rows);
    concrete.needsUpdate = true;
    const slabMaterial = [
      new THREE.MeshStandardMaterial({ color: "#b9c0ca", roughness: 0.9 }),
      new THREE.MeshStandardMaterial({ color: "#b9c0ca", roughness: 0.9 }),
      new THREE.MeshStandardMaterial({ map: concrete, roughness: 0.85, metalness: 0.0 }),
      new THREE.MeshStandardMaterial({ color: "#b9c0ca" }),
      new THREE.MeshStandardMaterial({ color: "#b9c0ca", roughness: 0.9 }),
      new THREE.MeshStandardMaterial({ color: "#b9c0ca", roughness: 0.9 }),
    ];
    const slab = new THREE.Mesh(new THREE.BoxGeometry(cols, 0.12, rows), slabMaterial);
    slab.position.y = -0.06;
    slab.receiveShadow = true;
    floor.add(slab);

    // Safety stripe border around the floor.
    const addStripe = (length, x, z, rotate) => {
      const t = this.stripes.clone();
      t.repeat.set(length * 2, 1);
      t.needsUpdate = true;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(length, margin * 0.5), new THREE.MeshStandardMaterial({ map: t, roughness: 0.7 }));
      m.rotation.x = -Math.PI / 2;
      if (rotate) m.rotation.z = Math.PI / 2;
      m.position.set(x, 0.001, z);
      m.receiveShadow = true;
      floor.add(m);
    };
    const edge = margin * 0.25;
    const base = new THREE.Mesh(
      new THREE.BoxGeometry(cols + margin * 2, 0.12, rows + margin * 2),
      new THREE.MeshStandardMaterial({ color: "#c7cdd5", roughness: 0.9 })
    );
    base.position.y = -0.064;
    base.receiveShadow = true;
    floor.add(base);
    addStripe(cols + margin, 0, -rows / 2 - edge, false);
    addStripe(cols + margin, 0, rows / 2 + edge, false);
    addStripe(rows + margin, -cols / 2 - edge, 0, true);
    addStripe(rows + margin, cols / 2 + edge, 0, true);

    // Grid lines.
    const points = [];
    for (let r = 0; r <= rows; r++) points.push(-cols / 2, 0.004, r - rows / 2, cols / 2, 0.004, r - rows / 2);
    for (let c = 0; c <= cols; c++) points.push(c - cols / 2, 0.004, -rows / 2, c - cols / 2, 0.004, rows / 2);
    const lines = new THREE.BufferGeometry();
    lines.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
    floor.add(new THREE.LineSegments(lines, new THREE.LineBasicMaterial({ color: "#7d8796", transparent: true, opacity: 0.35 })));

    // Row and column rulers every 5 cells.
    for (let c = 0; c < cols; c += 5) floor.add(this._ruler(String(c), this.toWorld(-1, c, 0.01).setZ(-rows / 2 - margin - 0.35)));
    for (let r = 0; r < rows; r += 5) floor.add(this._ruler(String(r), this.toWorld(r, -1, 0.01).setX(-cols / 2 - margin - 0.35)));

    this.floor = floor;
    this.world.add(floor);

    // Shadow camera covers the whole floor.
    const span = Math.max(rows, cols) / 2 + 3;
    const cam = this.sun.shadow.camera;
    cam.left = -span; cam.right = span; cam.top = span; cam.bottom = -span;
    cam.near = 1; cam.far = span * 6;
    cam.updateProjectionMatrix();
    this.sun.position.set(span * 0.9, span * 2.2, span * 1.2);

    // Instanced shelves: one rack frame mesh plus one mesh per goods variant.
    for (const m of this.shelfMeshes) {
      this.objectsGroup.remove(m);
      m.dispose();
    }
    const geometries = shelfGeometries();
    const capacity = rows * cols;
    const makeInstanced = (geometry, material) => {
      const m = new THREE.InstancedMesh(geometry, material, capacity);
      m.count = 0;
      m.castShadow = true;
      m.receiveShadow = true;
      m.frustumCulled = false;
      this.objectsGroup.add(m);
      return m;
    };
    this.shelfMeshes = [makeInstanced(geometries.steel, steelMaterial)];
    for (const g of geometries.goods) this.shelfMeshes.push(makeInstanced(g, goodsMaterial));

    // Explored-tile overlay sized to the grid.
    if (this.explored) {
      this.overlayGroup.remove(this.explored);
      this.explored.dispose();
    }
    const tile = new THREE.PlaneGeometry(0.9, 0.9);
    tile.rotateX(-Math.PI / 2);
    this.explored = new THREE.InstancedMesh(
      tile,
      new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.55, depthWrite: false }),
      rows * cols
    );
    this.explored.count = 0;
    this.explored.position.y = 0.012;
    this.explored.frustumCulled = false;
    this.overlayGroup.add(this.explored);

    this.setView(this.view, true);
  }

  _ruler(text, position) {
    const c = document.createElement("canvas");
    c.width = 64; c.height = 64;
    const g = c.getContext("2d");
    g.fillStyle = "#6b7482";
    g.font = "600 32px Segoe UI, sans-serif";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText(text, 32, 34);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.6), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false }));
    m.rotation.x = -Math.PI / 2;
    m.position.copy(position);
    return m;
  }

  clearAll() {
    for (const obj of this.cellObjects.values()) this.objectsGroup.remove(obj);
    this.cellObjects.clear();
    this.shelves.clear();
    this._syncShelves();
    for (const id of [...this.pickups.keys()]) this.removePickup(id);
    this.setRobots([]);
    this.setRoutes([]);
    this.clearExplored();
  }

  // ---------- static objects ----------
  setCell(r, c, spec) {
    const key = r + "," + c;
    const old = this.cellObjects.get(key);
    if (old) {
      this.objectsGroup.remove(old);
      this.cellObjects.delete(key);
    }
    if (this.shelves.delete(key)) this._syncShelves();
    if (!spec) return;
    if (spec.type === "shelf") {
      const seed = cellSeed(r, c);
      const entry = { r, c, variant: seed % SHELF_GOODS_VARIANTS, flip: (seed >> 3) % 2, scale: spec.animate ? 0.01 : 1 };
      this.shelves.set(key, entry);
      if (spec.animate) {
        this._tween(0.35, (t) => {
          entry.scale = 0.01 + 0.99 * easeOutBack(t);
          this._syncShelves();
        });
      } else {
        this._syncShelvesSoon();
      }
      return;
    }
    const obj = createObstacle(spec.variant, cellSeed(r, c));
    obj.position.copy(this.toWorld(r, c));
    if (spec.animate) {
      obj.scale.setScalar(0.01);
      this._tween(0.35, (t) => obj.scale.setScalar(0.01 + 0.99 * easeOutBack(t)));
    }
    this.objectsGroup.add(obj);
    this.cellObjects.set(key, obj);
  }

  _syncShelvesSoon() {
    // Batch many setCell calls (loading a layout) into one update.
    if (this._shelfSyncQueued) return;
    this._shelfSyncQueued = true;
    queueMicrotask(() => {
      this._shelfSyncQueued = false;
      this._syncShelves();
    });
  }

  _syncShelves() {
    if (!this.shelfMeshes.length) return;
    const [steel, ...goods] = this.shelfMeshes;
    const counts = new Array(goods.length).fill(0);
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const s = new THREE.Vector3();
    const up = new THREE.Vector3(0, 1, 0);
    let i = 0;
    for (const e of this.shelves.values()) {
      q.setFromAxisAngle(up, e.flip * Math.PI);
      s.setScalar(e.scale);
      m.compose(this.toWorld(e.r, e.c), q, s);
      steel.setMatrixAt(i++, m);
      goods[e.variant].setMatrixAt(counts[e.variant]++, m);
    }
    steel.count = i;
    steel.instanceMatrix.needsUpdate = true;
    goods.forEach((mesh, v) => {
      mesh.count = counts[v];
      mesh.instanceMatrix.needsUpdate = true;
    });
  }

  // ---------- pickups ----------
  setPickup(id, r, c, animate = false) {
    this.removePickup(id);
    const group = createPickup();
    group.position.copy(this.toWorld(r, c));
    const tag = label(id, "pickup");
    tag.position.set(0, 0.95, 0);
    group.add(tag);
    group.userData.tag = tag;
    this.objectsGroup.add(group);
    this.pickups.set(id, group);
    if (animate) {
      group.scale.setScalar(0.01);
      this._tween(0.35, (t) => group.scale.setScalar(0.01 + 0.99 * easeOutBack(t)));
    }
  }

  removePickup(id) {
    const group = this.pickups.get(id);
    if (!group) return;
    group.remove(group.userData.tag);
    group.userData.tag.element.remove();
    this.objectsGroup.remove(group);
    this.pickups.delete(id);
  }

  setPickupOwner(id, robotIndex) {
    const group = this.pickups.get(id);
    if (group) setPickupColor(group, robotIndex == null ? "#b7793d" : ROBOT_COLORS[robotIndex]);
  }

  collectPickup(id, robotIndex, instant = false) {
    const group = this.pickups.get(id);
    const robot = this.robots[robotIndex];
    if (!group || !robot || group.userData.collected) return;
    group.userData.collected = true;
    group.userData.tag.element.classList.add("done");
    const { pkg, ring, beam } = group.userData;
    const cargo = robot.userData.cargo;
    const slot = cargo.children.length + (robot.userData.incoming || 0);

    if (instant) {
      const stacked = createPackageMesh(0.3);
      stacked.position.set(0, 0.14 + slot * 0.27, 0);
      stacked.rotation.y = (slot % 2) * 0.35;
      cargo.add(stacked);
      group.visible = false;
      return;
    }
    robot.userData.incoming = (robot.userData.incoming || 0) + 1;

    // Fly the package from the floor marker onto the robot's deck.
    const start = new THREE.Vector3();
    pkg.getWorldPosition(start);
    const flying = createPackageMesh(0.3);
    flying.position.copy(start);
    this.world.add(flying);
    pkg.visible = false;
    this._burst(group.position, ROBOT_COLORS[robotIndex]);
    this._tween(0.55, (t) => {
      if (!group.userData.collected) {
        flying.visible = false;
        return;
      }
      const end = new THREE.Vector3(0, 0.14 + slot * 0.27, 0);
      cargo.localToWorld(end);
      flying.position.lerpVectors(start, end, easeInOut(t));
      flying.position.y += Math.sin(t * Math.PI) * 0.8;
      flying.rotation.y = t * TAU * 0.5;
      ring.material.opacity = 0.95 * (1 - t);
      beam.material.opacity = 0.22 * (1 - t);
    }, () => {
      this.world.remove(flying);
      robot.userData.incoming -= 1;
      if (group.userData.collected === false) return; // Restored mid-flight.
      const stacked = createPackageMesh(0.3);
      stacked.position.set(0, 0.14 + slot * 0.27, 0);
      stacked.rotation.y = (slot % 2) * 0.35;
      cargo.add(stacked);
      group.visible = false;
    });
  }

  restorePickups() {
    for (const group of this.pickups.values()) {
      group.visible = true;
      group.userData.collected = false;
      group.userData.pkg.visible = true;
      group.userData.ring.material.opacity = 0.95;
      group.userData.beam.material.opacity = 0.22;
      group.userData.tag.element.classList.remove("done");
    }
    for (const robot of this.robots) robot.userData.cargo.clear();
  }

  // ---------- robots ----------
  setRobots(homes) {
    for (const robot of this.robots) {
      robot.userData.tag.element.remove();
      this.objectsGroup.remove(robot);
    }
    for (const pad of this.homePads) this.objectsGroup.remove(pad);
    this.robots = [];
    this.homePads = [];
    homes.forEach(([r, c], index) => {
      const color = ROBOT_COLORS[index];
      const pad = createHomePad(color, "R" + (index + 1));
      pad.position.add(this.toWorld(r, c));
      this.objectsGroup.add(pad);
      this.homePads.push(pad);

      const robot = createRobot(color);
      robot.position.copy(this.toWorld(r, c));
      const tag = label("R" + (index + 1), "robot", color);
      tag.position.set(0, 1.0, 0);
      robot.add(tag);
      robot.userData.tag = tag;
      robot.userData.lastPos = robot.position.clone();
      this.objectsGroup.add(robot);
      this.robots.push(robot);
    });
  }

  // Place robot i at a fractional grid position; heading follows movement.
  setRobotPose(index, row, col, heading = null) {
    const robot = this.robots[index];
    if (!robot) return;
    const p = this.toWorld(row, col);
    robot.position.x = p.x;
    robot.position.z = p.z;
    if (heading !== null) robot.userData.targetYaw = heading;
  }

  snapRobotYaw(index, yaw) {
    const robot = this.robots[index];
    if (!robot) return;
    robot.userData.targetYaw = yaw;
    robot.userData.yaw = yaw;
    robot.rotation.y = yaw;
  }

  // ---------- routes ----------
  setRoutes(routes) {
    for (const ribbon of this.ribbons) {
      this.overlayGroup.remove(ribbon);
      ribbon.geometry.dispose();
      ribbon.material.map?.dispose();
      ribbon.material.dispose();
    }
    this.ribbons = [];
    routes.forEach((route, index) => {
      if (!route || route.length < 2) return;
      const ribbon = this._ribbon(route, ROBOT_COLORS[index], 0.2, 0.016 + index * 0.003);
      if (ribbon) {
        this.overlayGroup.add(ribbon);
        this.ribbons.push(ribbon);
      }
    });
  }

  _ribbon(cells, color, width, y) {
    const pts = [];
    for (const [r, c] of cells) {
      const last = pts[pts.length - 1];
      if (!last || last.r !== r || last.c !== c) pts.push({ r, c });
    }
    if (pts.length < 2) return null;
    const v = pts.map(({ r, c }) => this.toWorld(r, c));
    const positions = [];
    const uvs = [];
    const indices = [];
    let distance = 0;
    for (let i = 0; i < v.length; i++) {
      const prev = v[Math.max(0, i - 1)];
      const next = v[Math.min(v.length - 1, i + 1)];
      const dir = new THREE.Vector3().subVectors(next, prev).setY(0).normalize();
      let normal = new THREE.Vector3(-dir.z, 0, dir.x);
      let scale = 1;
      if (i > 0 && i < v.length - 1) {
        const d1 = new THREE.Vector3().subVectors(v[i], prev).normalize();
        const d2 = new THREE.Vector3().subVectors(next, v[i]).normalize();
        const n1 = new THREE.Vector3(-d1.z, 0, d1.x);
        const miter = new THREE.Vector3(-d2.z, 0, d2.x).add(n1).normalize();
        scale = 1 / Math.max(0.5, miter.dot(n1));
        normal = miter;
      }
      if (i > 0) distance += v[i].distanceTo(v[i - 1]);
      const half = (width / 2) * scale;
      positions.push(v[i].x + normal.x * half, y, v[i].z + normal.z * half);
      positions.push(v[i].x - normal.x * half, y, v[i].z - normal.z * half);
      uvs.push(distance * 2.5, 1, distance * 2.5, 0);
      if (i > 0) {
        const a = (i - 1) * 2;
        indices.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
    geometry.setIndex(indices);
    const map = this.arrowMap.clone();
    map.needsUpdate = true;
    const material = new THREE.MeshBasicMaterial({
      color, map, transparent: true, depthWrite: false, side: THREE.DoubleSide,
    });
    const ribbon = new THREE.Mesh(geometry, material);
    ribbon.renderOrder = 2;
    return ribbon;
  }

  // ---------- search overlay ----------
  setExplored(cells, count, hex = "#1c7ed6") {
    if (this.exploredHex !== hex) {
      this.exploredHex = hex;
      this.explored.count = 0;
    }
    const m = new THREE.Matrix4();
    const color = new THREE.Color();
    const hot = new THREE.Color(hex);
    const cold = new THREE.Color(hex).lerp(new THREE.Color("#ffffff"), 0.7);
    const n = Math.min(count, cells.length);
    for (let i = this.explored.count; i < n; i++) {
      const [r, c] = cells[i];
      m.makeTranslation(this.toWorld(r, c));
      this.explored.setMatrixAt(i, m);
      color.copy(cold).lerp(hot, cells.length > 1 ? i / (cells.length - 1) : 0);
      this.explored.setColorAt(i, color);
    }
    if (n < this.explored.count) this.explored.count = n;
    this.explored.count = n;
    this.explored.instanceMatrix.needsUpdate = true;
    if (this.explored.instanceColor) this.explored.instanceColor.needsUpdate = true;
  }

  showSearchPath(path) {
    this.clearSearchPath();
    if (!path || path.length < 2) return;
    this.searchRibbon = this._ribbon(path, "#f59f00", 0.28, 0.03);
    this.overlayGroup.add(this.searchRibbon);
    const goal = path[path.length - 1];
    this._burst(this.toWorld(goal[0], goal[1]), "#f59f00");
  }

  clearSearchPath() {
    if (this.searchRibbon) {
      this.overlayGroup.remove(this.searchRibbon);
      this.searchRibbon.geometry.dispose();
      this.searchRibbon = null;
    }
  }

  clearExplored() {
    if (this.explored) this.explored.count = 0;
    this.clearSearchPath();
  }

  // ---------- cursor ----------
  setCursor(cell, color = "#2dd4bf") {
    if (!cell) {
      this.cursor.visible = false;
      return;
    }
    this.cursor.visible = true;
    this.cursor.position.x = this.toWorld(cell[0], cell[1]).x;
    this.cursor.position.z = this.toWorld(cell[0], cell[1]).z;
    this.cursorFill.material.color.set(color);
    this.cursorEdge.material.color.set(color);
  }

  // ---------- camera ----------
  setView(mode, instant = false) {
    this.view = mode;
    if (this.followIndex != null) return;
    // Pull back further when the viewport is narrow so the whole floor fits.
    const fit = Math.max(1, 1.3 / (this.camera.aspect || 1));
    const size = (Math.max(this.rows, this.cols) || 20) * fit;
    const c = this.controls;
    c.enabled = true;
    if (mode === "map") {
      c.enableRotate = false;
      // A small z offset keeps "north" up; straight overhead the azimuth is undefined.
      this.cameraGoal = { pos: new THREE.Vector3(0, size * 1.62, size * 0.03), target: new THREE.Vector3(0, 0, 0) };
    } else {
      c.enableRotate = true;
      this.cameraGoal = { pos: new THREE.Vector3(size * 0.5, size * 0.72, size * 0.88), target: new THREE.Vector3(0, -1, 0) };
    }
    if (instant) {
      this.camera.position.copy(this.cameraGoal.pos);
      c.target.copy(this.cameraGoal.target);
      this.cameraGoal = null;
      c.update();
    }
  }

  // Camera that tracks robot `index` from above (null turns it off).
  // The mouse wheel changes the height while following.
  setFollow(index) {
    this.followIndex = index;
    if (index == null) {
      this.setView(this.view);
      return;
    }
    this.controls.enabled = false;
    this.cameraGoal = { follow: true };
  }

  _followWheel(event) {
    if (this.followIndex == null) return;
    event.preventDefault();
    this.followHeight = Math.min(30, Math.max(4, this.followHeight * (event.deltaY > 0 ? 1.1 : 0.9)));
  }

  _updateCamera(dt) {
    const goal = this.cameraGoal;
    if (!goal) return;
    const k = 1 - Math.exp(-dt * 4.5);
    if (goal.follow) {
      const robot = this.robots[this.followIndex];
      if (!robot) return;
      const target = robot.position.clone().setY(0.2);
      // High above, slightly to the south, so north stays up and the robot
      // is seen from the top with a little perspective.
      const pos = target.clone().add(new THREE.Vector3(0, this.followHeight, this.followHeight * 0.38));
      this.camera.position.lerp(pos, k);
      this.controls.target.lerp(target, Math.min(1, k * 2));
      this.camera.lookAt(this.controls.target);
      return;
    }
    this.camera.position.lerp(goal.pos, k);
    this.controls.target.lerp(goal.target, k);
    if (this.camera.position.distanceTo(goal.pos) < 0.05) {
      this.camera.position.copy(goal.pos);
      this.controls.target.copy(goal.target);
      this.cameraGoal = null;
    }
  }

  // ---------- effects ----------
  _tween(duration, onUpdate, onDone) {
    this.effects.push({ t: 0, duration, onUpdate, onDone });
  }

  _burst(position, color) {
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.2, 0.28, 48),
      new THREE.MeshBasicMaterial({ color, transparent: true, side: THREE.DoubleSide, depthWrite: false })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.copy(position).setY(0.03);
    this.overlayGroup.add(ring);
    this._tween(0.7, (t) => {
      ring.scale.setScalar(1 + t * 3);
      ring.material.opacity = 1 - t;
    }, () => {
      this.overlayGroup.remove(ring);
      ring.geometry.dispose();
      ring.material.dispose();
    });
  }

  onFrame(callback) {
    this.frameCallbacks.push(callback);
  }

  _frame() {
    const dt = Math.min(this.clock.getDelta(), 0.1);
    const time = this.clock.elapsedTime;
    for (const callback of this.frameCallbacks) callback(dt);

    for (let i = this.effects.length - 1; i >= 0; i--) {
      const e = this.effects[i];
      e.t += dt;
      const t = Math.min(1, e.t / e.duration);
      e.onUpdate(t);
      if (t >= 1) {
        this.effects.splice(i, 1);
        e.onDone?.();
      }
    }

    for (const group of this.pickups.values()) {
      const { pkg, ring, phase } = group.userData;
      pkg.position.y = 0.34 + Math.sin(time * 2.2 + phase) * 0.06;
      pkg.rotation.y += dt * 0.8;
      ring.scale.setScalar(1 + Math.sin(time * 3 + phase) * 0.06);
    }

    for (const robot of this.robots) {
      const u = robot.userData;
      let delta = u.targetYaw - u.yaw;
      delta = Math.atan2(Math.sin(delta), Math.cos(delta));
      u.yaw += delta * (1 - Math.exp(-dt * 12));
      robot.rotation.y = u.yaw;
      const moved = robot.position.distanceTo(u.lastPos);
      u.lastPos.copy(robot.position);
      for (const wheel of u.wheels) wheel.rotation.x += moved / 0.085;
      u.lidar.rotation.y += dt * 6;
      // Small body bob while driving.
      u.body.position.y = moved > 0.0005 ? Math.sin(time * 30) * 0.004 : 0;
      u.halo.material.opacity = 0.35 + Math.sin(time * 3) * 0.08;
      u.tag.position.y = 1.0 + u.cargo.children.length * 0.27;
    }

    for (const ribbon of this.ribbons) ribbon.material.map.offset.x -= dt * 1.2;
    if (this.searchRibbon) this.searchRibbon.material.map.offset.x -= dt * 1.5;

    if (this.paused) return;
    this._updateCamera(dt);
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
    this.labels.render(this.scene, this.camera);
  }
}

function easeOutBack(t) {
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}

function easeInOut(t) {
  return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
}
