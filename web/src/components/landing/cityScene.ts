import * as THREE from "three";

/**
 * The 3D story of the landing page: a night city seen from above, two witness reports
 * dropping on a roundabout, fused into one confirmed emergency, then the unit's route and
 * the route to the facility. Everything is procedural (no model to download).
 *
 * `progress` (0..1) comes from the scroll and drives the story; the clock only animates
 * the pulses, and is frozen when the reader asked for reduced motion.
 */

export interface CityScene {
  setProgress(p: number): void;
  /** 0 while the section enters the screen, 1 once pinned: the camera comes down from the sky. */
  setIntro(v: number): void;
  setActive(active: boolean): void;
  dispose(): void;
}

const C = {
  bg: 0x070a09,
  building: 0x1a2622,
  buildingTop: 0x34463f,
  road: 0x0c1210,
  grid: 0x3ee0a1,
  danger: 0xff4b3e,
  confirmed: 0x3ee0a1,
  route: 0xffb648,
  white: 0xffffff,
};

const BLOCK = 6; // block size, in world units
const ROAD = 2; // road width
const CELLS = 14; // blocks per side
/** Centre of the facility's block (block centres sit at -52 + 8 i). */
const HOSPITAL = { x: 28, z: 28 };

/** Deterministic random numbers: the same city on every load. */
function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
/** Progress of a sub-range [a, b] of the overall progress, eased. */
const span = (p: number, a: number, b: number) => {
  const t = clamp01((p - a) / (b - a));
  return t * t * (3 - 2 * t);
};

/** A road-following path through block corners, as a smooth curve slightly above ground. */
function roadPath(points: [number, number][]): THREE.CatmullRomCurve3 {
  return new THREE.CatmullRomCurve3(
    points.map(([x, z]) => new THREE.Vector3(x, 0.25, z)),
    false,
    "catmullrom",
    0.05,
  );
}

function makeRing(color: number, inner: number, outer: number): THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial> {
  const m = new THREE.Mesh(
    new THREE.RingGeometry(inner, outer, 64),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending }),
  );
  m.rotation.x = -Math.PI / 2;
  return m;
}

function makeBeam(color: number): THREE.Mesh<THREE.CylinderGeometry, THREE.MeshBasicMaterial> {
  const geo = new THREE.CylinderGeometry(0.18, 0.18, 1, 12, 1, true);
  geo.translate(0, 0.5, 0); // grows upward from the ground
  return new THREE.Mesh(
    geo,
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }),
  );
}

export function createCityScene(canvas: HTMLCanvasElement, opts: { reducedMotion: boolean }): CityScene | null {
  let renderer: THREE.WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  } catch {
    return null; // no WebGL: the page keeps its text, the canvas stays hidden
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
  renderer.setClearColor(C.bg, 1);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(C.bg, 0.011);

  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 400);

  scene.add(new THREE.HemisphereLight(0xbfeedd, 0x050807, 1.4));
  const sun = new THREE.DirectionalLight(0xffffff, 0.9);
  sun.position.set(-30, 60, 20);
  scene.add(sun);

  const half = (CELLS * (BLOCK + ROAD)) / 2;

  // Ground and faint street grid.
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(half * 4, half * 4), new THREE.MeshLambertMaterial({ color: C.road }));
  ground.rotation.x = -Math.PI / 2;
  scene.add(ground);
  const grid = new THREE.GridHelper(CELLS * (BLOCK + ROAD), CELLS, C.grid, C.grid);
  (grid.material as THREE.Material).transparent = true;
  (grid.material as THREE.Material).opacity = 0.1;
  grid.position.y = 0.02;
  scene.add(grid);

  // Avenues: glowing street lines, brighter on the two main axes through the roundabout.
  const streetMat = (o: number) =>
    new THREE.MeshBasicMaterial({ color: C.grid, transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false });
  for (let i = -CELLS / 2; i <= CELLS / 2; i += 2) {
    const main = i === 0;
    const at = i * (BLOCK + ROAD);
    const len = CELLS * (BLOCK + ROAD);
    const w = main ? 0.22 : 0.08;
    const mat = streetMat(main ? 0.45 : 0.12);
    const a = new THREE.Mesh(new THREE.PlaneGeometry(w, len), mat);
    a.rotation.x = -Math.PI / 2;
    a.position.set(at, 0.03, 0);
    const b = new THREE.Mesh(new THREE.PlaneGeometry(len, w), mat);
    b.rotation.x = -Math.PI / 2;
    b.position.set(0, 0.03, at);
    scene.add(a, b);
  }

  // Buildings: a few low boxes per block, taller toward the centre, none on the roundabout.
  const rand = rng(229);
  const boxes: { x: number; z: number; w: number; d: number; h: number }[] = [];
  for (let i = 0; i < CELLS; i++) {
    for (let j = 0; j < CELLS; j++) {
      const cx = -half + ROAD / 2 + i * (BLOCK + ROAD) + BLOCK / 2;
      const cz = -half + ROAD / 2 + j * (BLOCK + ROAD) + BLOCK / 2;
      if (Math.abs(cx) < BLOCK && Math.abs(cz) < BLOCK) continue; // the roundabout square
      if (Math.abs(cx - HOSPITAL.x) < 1 && Math.abs(cz - HOSPITAL.z) < 1) continue; // the facility's block
      const centre = 1 - Math.min(1, Math.hypot(cx, cz) / half);
      const parts = 2 + Math.floor(rand() * 3);
      for (let k = 0; k < parts; k++) {
        const w = 1.2 + rand() * 2.2;
        const d = 1.2 + rand() * 2.2;
        boxes.push({
          x: cx + (rand() - 0.5) * (BLOCK - w),
          z: cz + (rand() - 0.5) * (BLOCK - d),
          w,
          d,
          h: 0.6 + rand() * 2.2 + centre * centre * rand() * 9,
        });
      }
    }
  }
  const boxGeo = new THREE.BoxGeometry(1, 1, 1);
  boxGeo.translate(0, 0.5, 0);
  // Roofs a little lighter than walls: cheap depth without textures.
  const colors: number[] = [];
  const pos = boxGeo.getAttribute("position");
  const wall = new THREE.Color(C.building);
  const roof = new THREE.Color(C.buildingTop);
  for (let v = 0; v < pos.count; v++) {
    const c = pos.getY(v) > 0.99 ? roof : wall;
    colors.push(c.r, c.g, c.b);
  }
  boxGeo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  const city = new THREE.InstancedMesh(boxGeo, new THREE.MeshLambertMaterial({ vertexColors: true }), boxes.length);
  const m4 = new THREE.Matrix4();
  boxes.forEach((b, i) => {
    m4.compose(new THREE.Vector3(b.x, 0, b.z), new THREE.Quaternion(), new THREE.Vector3(b.w, b.h, b.d));
    city.setMatrixAt(i, m4);
  });
  scene.add(city);

  // Lit windows: tiny warm points scattered on facades, additive.
  const winGeo = new THREE.BufferGeometry();
  const wins: number[] = [];
  boxes.forEach((b) => {
    if (b.h < 1.4) return;
    const n = Math.floor(b.h * 1.5);
    for (let k = 0; k < n; k++) {
      if (rand() > 0.7) continue;
      const side = Math.floor(rand() * 4);
      const y = 0.6 + rand() * (b.h - 0.8);
      const t = rand() - 0.5;
      const x = side < 2 ? b.x + t * b.w : b.x + (side === 2 ? -0.51 : 0.51) * b.w;
      const z = side < 2 ? b.z + (side === 0 ? -0.51 : 0.51) * b.d : b.z + t * b.d;
      wins.push(x, y, z);
    }
  });
  winGeo.setAttribute("position", new THREE.Float32BufferAttribute(wins, 3));
  scene.add(
    new THREE.Points(
      winGeo,
      new THREE.PointsMaterial({ color: 0xffd9a0, size: 0.22, transparent: true, opacity: 0.9, depthWrite: false, blending: THREE.AdditiveBlending }),
    ),
  );

  // The roundabout where the emergency happens.
  const roundabout = new THREE.Mesh(new THREE.CircleGeometry(2.2, 48), new THREE.MeshLambertMaterial({ color: 0x1f3a2c }));
  roundabout.rotation.x = -Math.PI / 2;
  roundabout.position.y = 0.05;
  scene.add(roundabout);
  const roundaboutEdge = makeRing(C.white, 2.2, 2.35);
  roundaboutEdge.position.y = 0.06;
  roundaboutEdge.material.opacity = 0.25;
  scene.add(roundaboutEdge);

  // Witness reports: two red beams with pulses, a few metres apart.
  const witnesses = [new THREE.Vector3(-3.4, 0, 1.6), new THREE.Vector3(2.6, 0, -2.8)];
  const beams = witnesses.map((w) => {
    const beam = makeBeam(C.danger);
    beam.position.copy(w);
    scene.add(beam);
    const ring = makeRing(C.danger, 0.5, 0.62);
    ring.position.set(w.x, 0.08, w.z);
    scene.add(ring);
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.28, 16, 12), new THREE.MeshBasicMaterial({ color: C.danger, transparent: true, opacity: 0 }));
    dot.position.set(w.x, 0.3, w.z);
    scene.add(dot);
    return { beam, ring, dot, home: w.clone() };
  });

  // The confirmed emergency: a green beacon and a wide ring on the roundabout.
  const beacon = makeBeam(C.confirmed);
  beacon.scale.set(2.2, 0, 2.2);
  scene.add(beacon);
  const confirmRings = [0, 1, 2].map(() => {
    const r = makeRing(C.confirmed, 0.9, 1.05);
    r.position.y = 0.09;
    scene.add(r);
    return r;
  });

  // Routes along the streets: the unit coming in, then the way to the facility.
  const S = BLOCK + ROAD;
  const unitPath = roadPath([
    [-4 * S, -3 * S],
    [-4 * S, -1 * S],
    [-2 * S, -1 * S],
    [-2 * S, 0],
    [-2.3, 0],
  ]);
  const hospitalAt = new THREE.Vector3(HOSPITAL.x, 0, HOSPITAL.z);
  const facilityPath = roadPath([
    [2.3, 0],
    [S, 0],
    [S, 2 * S],
    [3 * S, 2 * S],
    [3 * S, 3 * S],
    [HOSPITAL.x, 3 * S],
  ]);
  const makeRoute = (curve: THREE.CatmullRomCurve3, color: number) => {
    const geo = new THREE.TubeGeometry(curve, 240, 0.16, 8, false);
    const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending, depthWrite: false }));
    geo.setDrawRange(0, 0);
    scene.add(mesh);
    return { geo, total: geo.index ? geo.index.count : geo.getAttribute("position").count };
  };
  const unitRoute = makeRoute(unitPath, C.confirmed);
  const facilityRoute = makeRoute(facilityPath, C.route);

  // The unit (ambulance): a small glowing box with a beacon light.
  const unit = new THREE.Group();
  unit.add(new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.6, 0.6), new THREE.MeshLambertMaterial({ color: 0xf2f5f3, emissive: 0x222222 })));
  const unitLight = new THREE.Mesh(new THREE.SphereGeometry(0.14, 10, 8), new THREE.MeshBasicMaterial({ color: C.danger }));
  unitLight.position.y = 0.42;
  unit.add(unitLight);
  unit.visible = false;
  scene.add(unit);

  // The facility: a white pad with a red cross, and its own pulse once warned.
  const hospital = new THREE.Group();
  const pad = new THREE.Mesh(new THREE.BoxGeometry(4, 1.6, 4), new THREE.MeshLambertMaterial({ color: 0xdfe7e3, emissive: 0x111111 }));
  pad.position.y = 0.8;
  hospital.add(pad);
  const crossMat = new THREE.MeshBasicMaterial({ color: C.danger });
  const crossA = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.05, 0.6), crossMat);
  const crossB = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.05, 2.2), crossMat);
  crossA.position.y = crossB.position.y = 1.63;
  hospital.add(crossA, crossB);
  hospital.position.copy(hospitalAt);
  scene.add(hospital);
  const hospitalRing = makeRing(C.route, 2.8, 3);
  hospitalRing.position.set(hospitalAt.x, 0.1, hospitalAt.z);
  scene.add(hospitalRing);

  // Camera keyframes per stage: [position, look-at].
  const shots: [THREE.Vector3, THREE.Vector3][] = [
    [new THREE.Vector3(-38, 42, 48), new THREE.Vector3(0, 0, 0)],
    [new THREE.Vector3(-14, 18, 20), new THREE.Vector3(0, 1, 0)],
    [new THREE.Vector3(-30, 34, 18), new THREE.Vector3(-8, 0, -4)],
    [new THREE.Vector3(2, 50, 62), new THREE.Vector3(21, 0, 20)],
  ];
  const shot = (n: number) => shots[Math.min(shots.length - 1, Math.max(0, n))] ?? shots[0]!;
  const camPos = shot(0)[0].clone();
  const camLook = shot(0)[1].clone();
  const wantPos = new THREE.Vector3();
  const wantLook = new THREE.Vector3();

  let progress = 0;
  let intro = 1;
  let active = true;
  let raf = 0;
  const clock = new THREE.Clock();

  const resize = () => {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // Portrait screens: widen the view so the whole story stays in frame.
    camera.fov = w / h < 0.8 ? 58 : 38;
    // The text sits on the left (wide screens) or at the bottom (phones): move the
    // optical centre away from it so the story stays visible.
    if (w / h >= 1) camera.setViewOffset(w, h, -w * 0.17, 0, w, h);
    else camera.setViewOffset(w, h, 0, h * 0.16, w, h);
    camera.updateProjectionMatrix();
  };
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  resize();

  const pulse = (ring: THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial>, t: number, strength: number, maxScale: number) => {
    const k = opts.reducedMotion ? 0.5 : t % 1;
    ring.scale.setScalar(1 + k * maxScale);
    ring.material.opacity = strength * (1 - k);
  };

  const frame = () => {
    raf = requestAnimationFrame(frame);
    if (!active) return;
    const t = opts.reducedMotion ? 0 : clock.getElapsedTime();
    const p = progress;

    // Stage weights (the report stage is per witness, below): confirm, dispatch, warn.
    const sConfirm = span(p, 0.3, 0.48);
    const sDispatch = span(p, 0.55, 0.72);
    const sWarn = span(p, 0.78, 0.96);

    // 1. Witness beams drop in, one after the other; 2. they slide to the centre and fade.
    beams.forEach((b, i) => {
      const appear = span(p, 0.02 + i * 0.08, 0.14 + i * 0.08);
      const merge = sConfirm;
      const x = THREE.MathUtils.lerp(b.home.x, 0, merge);
      const z = THREE.MathUtils.lerp(b.home.z, 0, merge);
      b.beam.position.set(x, 0, z);
      b.beam.scale.set(1, appear * 14 * (1 - merge * 0.7), 1);
      b.beam.material.opacity = 0.55 * appear * (1 - merge);
      b.dot.position.set(x, 0.3, z);
      b.dot.material.opacity = appear * (1 - merge);
      b.ring.position.set(x, 0.08, z);
      pulse(b.ring, t * 0.8 + i * 0.4, 0.9 * appear * (1 - merge), 2.4);
    });

    // The confirmed beacon rises as the reports merge, and keeps pulsing.
    beacon.scale.set(2.2, sConfirm * 22, 2.2);
    beacon.material.opacity = 0.35 * sConfirm;
    confirmRings.forEach((r, i) => pulse(r, t * 0.5 + i / 3, 0.8 * sConfirm, 3.5));

    // 3. The unit's route draws in, the unit drives it.
    unitRoute.geo.setDrawRange(0, Math.floor(unitRoute.total * sDispatch));
    unit.visible = sDispatch > 0.01;
    if (unit.visible) {
      // The unit leads the route, then rides the facility route during stage 4.
      const onFacility = sWarn > 0;
      const curve = onFacility ? facilityPath : unitPath;
      const u = onFacility ? sWarn : sDispatch;
      const at = curve.getPointAt(Math.min(0.999, u));
      const ahead = curve.getPointAt(Math.min(1, u + 0.01));
      unit.position.set(at.x, 0.35, at.z);
      unit.lookAt(ahead.x, 0.35, ahead.z);
      unit.rotateY(Math.PI / 2);
      unitLight.visible = opts.reducedMotion || Math.floor(t * 4) % 2 === 0;
    }

    // 4. The route to the facility, and the facility's pulse: it was warned.
    facilityRoute.geo.setDrawRange(0, Math.floor(facilityRoute.total * sWarn));
    pulse(hospitalRing, t * 0.6, 0.9 * span(p, 0.7, 0.8), 2);

    // Camera: blend between the shots of the current and next stage.
    const f = clamp01(p) * (shots.length - 1);
    const i = Math.min(shots.length - 2, Math.floor(f));
    const k = span(f - i, 0, 1);
    wantPos.lerpVectors(shot(i)[0], shot(i + 1)[0], k);
    wantLook.lerpVectors(shot(i)[1], shot(i + 1)[1], k);
    if (!opts.reducedMotion) {
      // A slow drift keeps the city alive between scroll moves.
      wantPos.x += Math.sin(t * 0.15) * 1.5;
      wantPos.z += Math.cos(t * 0.12) * 1.5;
    }
    // Coming in: higher and further back, then down onto the first shot.
    const away = 1 - span(intro, 0, 1);
    wantPos.y += away * 55;
    wantPos.z += away * 25;
    const ease = opts.reducedMotion ? 1 : 0.06;
    camPos.lerp(wantPos, ease);
    camLook.lerp(wantLook, ease);
    camera.position.copy(camPos);
    camera.lookAt(camLook);

    renderer.render(scene, camera);
  };
  frame();

  return {
    setProgress(p: number) {
      progress = clamp01(p);
    },
    setIntro(v: number) {
      intro = clamp01(v);
    },
    setActive(a: boolean) {
      active = a;
    },
    dispose() {
      cancelAnimationFrame(raf);
      ro.disconnect();
      scene.traverse((o) => {
        const mesh = o as THREE.Mesh;
        mesh.geometry?.dispose();
        const mat = mesh.material as THREE.Material | THREE.Material[] | undefined;
        if (Array.isArray(mat)) mat.forEach((m) => m.dispose());
        else mat?.dispose();
      });
      renderer.dispose();
    },
  };
}
