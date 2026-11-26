"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { AnimatedGridPattern } from "@/components/ui/animated-grid-pattern";

interface NodeData {
  basePos: THREE.Vector3;
  pos: THREE.Vector3;
  phase: number;
  speed: number;
  isCube: boolean;
  isHighlighted: boolean;
  color: THREE.Color;
  neighbors: number[];
}

const NODE_PALETTE = ["#8c5832", "#c29b75", "#e6d5c3"];

interface NetworkConnection extends Navigator {
  connection?: {
    saveData?: boolean;
  };
}

function detectWebGLSupport(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl2") || canvas.getContext("webgl"))
    );
  } catch {
    return false;
  }
}

function buildGraphNodes(count: number): {
  nodes: NodeData[];
  edgeIndices: number[];
} {
  const nodes: NodeData[] = [];
  for (let i = 0; i < count; i++) {
    // Deterministic-ish organic spread across a wide 3D field
    const angle = i * 2.39996;
    const radius = 1.4 + Math.sqrt((i + 1) / count) * 5.8;
    const x = Math.cos(angle) * radius * 1.25 + (Math.sin(i * 7.1) * 0.8);
    const y = Math.sin(angle) * radius * 0.72 + (Math.cos(i * 5.3) * 0.6);
    const z = ((i % 9) - 4) * 0.75 + Math.sin(i * 3.7) * 0.5;

    const isHighlighted = i % 8 === 0;
    const tint = isHighlighted
      ? NODE_PALETTE[0]
      : NODE_PALETTE[i % NODE_PALETTE.length];

    nodes.push({
      basePos: new THREE.Vector3(x, y, z),
      pos: new THREE.Vector3(x, y, z),
      phase: i * 0.7,
      speed: 0.35 + (i % 5) * 0.08,
      isCube: i % 3 === 0,
      isHighlighted,
      color: new THREE.Color(tint),
      neighbors: [],
    });
  }

  // Connect each node to its closest 2-3 neighbors
  const edgeSet = new Set<string>();
  const edgeIndices: number[] = [];

  for (let i = 0; i < nodes.length; i++) {
    const dists: { idx: number; d: number }[] = [];
    for (let j = 0; j < nodes.length; j++) {
      if (i === j) continue;
      dists.push({
        idx: j,
        d: nodes[i].basePos.distanceToSquared(nodes[j].basePos),
      });
    }
    dists.sort((a, b) => a.d - b.d);
    const closest = dists.slice(0, 3);
    nodes[i].neighbors = closest.map((c) => c.idx);

    for (const c of closest) {
      const a = Math.min(i, c.idx);
      const b = Math.max(i, c.idx);
      const key = `${a}-${b}`;
      if (!edgeSet.has(key)) {
        edgeSet.add(key);
        edgeIndices.push(a, b);
      }
    }
  }

  return { nodes, edgeIndices };
}

interface KnowledgeGraphSceneProps {
  nodeCount: number;
  reducedMotion: boolean;
  pointerRef: React.MutableRefObject<{ x: number; y: number }>;
  scrollRef: React.MutableRefObject<number>;
}

function KnowledgeGraphScene({
  nodeCount,
  reducedMotion,
  pointerRef,
  scrollRef,
}: KnowledgeGraphSceneProps) {
  const { camera } = useThree();
  const groupRef = useRef<THREE.Group>(null);
  const sphereMeshRef = useRef<THREE.InstancedMesh>(null);
  const cubeMeshRef = useRef<THREE.InstancedMesh>(null);
  const baseLinesRef = useRef<THREE.LineSegments>(null);
  const activeLinesRef = useRef<THREE.LineSegments>(null);

  const { nodes, edgeIndices } = useMemo(
    () => buildGraphNodes(nodeCount),
    [nodeCount]
  );

  const sphereIndices = useMemo(
    () => nodes.map((n, i) => (!n.isCube ? i : -1)).filter((i) => i !== -1),
    [nodes]
  );
  const cubeIndices = useMemo(
    () => nodes.map((n, i) => (n.isCube ? i : -1)).filter((i) => i !== -1),
    [nodes]
  );

  const sphereGeo = useMemo(() => new THREE.SphereGeometry(0.11, 16, 16), []);
  const cubeGeo = useMemo(
    () => new RoundedBoxGeometry(0.19, 0.19, 0.19, 3, 0.04),
    []
  );
  const nodeMat = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        roughness: 0.35,
        metalness: 0.05,
      }),
    []
  );

  const baseLineGeo = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const positions = new Float32Array(edgeIndices.length * 3);
    for (let i = 0; i < edgeIndices.length; i++) {
      const p = nodes[edgeIndices[i]].basePos;
      positions[i * 3] = p.x;
      positions[i * 3 + 1] = p.y;
      positions[i * 3 + 2] = p.z;
    }
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    return geo;
  }, [edgeIndices, nodes]);

  const baseLineMat = useMemo(
    () =>
      new THREE.LineBasicMaterial({
        color: "#e5e5e5",
        transparent: true,
        opacity: 0.55,
      }),
    []
  );

  // Up to 3 highlighted neighbor edges from the cursor-proximal node
  const activeLineGeo = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute(
      "position",
      new THREE.BufferAttribute(new Float32Array(6 * 3), 3)
    );
    return geo;
  }, []);

  const activeLineMat = useMemo(
    () =>
      new THREE.LineBasicMaterial({
        color: "#8c5832",
        transparent: true,
        opacity: 0.55,
      }),
    []
  );

  const dummy = useMemo(() => new THREE.Object3D(), []);
  const cursorWorld = useMemo(() => new THREE.Vector3(), []);
  const highlightColor = useMemo(() => new THREE.Color("#6f4222"), []);
  const tempColor = useMemo(() => new THREE.Color(), []);

  // Dispose geometries and materials on unmount
  useEffect(() => {
    return () => {
      sphereGeo.dispose();
      cubeGeo.dispose();
      nodeMat.dispose();
      baseLineGeo.dispose();
      baseLineMat.dispose();
      activeLineGeo.dispose();
      activeLineMat.dispose();
    };
  }, [
    sphereGeo,
    cubeGeo,
    nodeMat,
    baseLineGeo,
    baseLineMat,
    activeLineGeo,
    activeLineMat,
  ]);

  // Populate initial static transforms & colors (also used when reducedMotion is true)
  useEffect(() => {
    if (sphereMeshRef.current) {
      sphereIndices.forEach((nodeIdx, instIdx) => {
        const n = nodes[nodeIdx];
        dummy.position.copy(n.basePos);
        dummy.scale.setScalar(n.isHighlighted ? 1.35 : 1);
        dummy.rotation.set(0, 0, 0);
        dummy.updateMatrix();
        sphereMeshRef.current!.setMatrixAt(instIdx, dummy.matrix);
        sphereMeshRef.current!.setColorAt(instIdx, n.color);
      });
      sphereMeshRef.current.instanceMatrix.needsUpdate = true;
      if (sphereMeshRef.current.instanceColor) {
        sphereMeshRef.current.instanceColor.needsUpdate = true;
      }
    }

    if (cubeMeshRef.current) {
      cubeIndices.forEach((nodeIdx, instIdx) => {
        const n = nodes[nodeIdx];
        dummy.position.copy(n.basePos);
        dummy.scale.setScalar(n.isHighlighted ? 1.3 : 1);
        dummy.rotation.set(n.phase, n.phase * 0.5, 0);
        dummy.updateMatrix();
        cubeMeshRef.current!.setMatrixAt(instIdx, dummy.matrix);
        cubeMeshRef.current!.setColorAt(instIdx, n.color);
      });
      cubeMeshRef.current.instanceMatrix.needsUpdate = true;
      if (cubeMeshRef.current.instanceColor) {
        cubeMeshRef.current.instanceColor.needsUpdate = true;
      }
    }
  }, [nodes, sphereIndices, cubeIndices, dummy]);

  useFrame((state) => {
    if (reducedMotion) return;

    const t = state.clock.getElapsedTime();
    const px = pointerRef.current.x;
    const py = pointerRef.current.y;
    const scroll = scrollRef.current;

    // Gentle camera parallax + scroll depth
    camera.position.x = THREE.MathUtils.lerp(camera.position.x, px * 0.65, 0.05);
    camera.position.y = THREE.MathUtils.lerp(camera.position.y, py * 0.45, 0.05);
    camera.position.z = THREE.MathUtils.lerp(
      camera.position.z,
      9.2 - scroll * 3.0,
      0.06
    );
    camera.lookAt(0, 0, 0);

    if (groupRef.current) {
      groupRef.current.rotation.y = THREE.MathUtils.lerp(
        groupRef.current.rotation.y,
        t * 0.03 + px * 0.08,
        0.04
      );
      groupRef.current.rotation.x = THREE.MathUtils.lerp(
        groupRef.current.rotation.x,
        -py * 0.05,
        0.04
      );
    }

    // Approximate cursor position in graph plane
    cursorWorld.set(px * 5.2, py * 3.2, 0.5);

    let closestNodeIdx = -1;
    let closestDistSq = Infinity;

    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i];
      const driftX = Math.sin(t * n.speed + n.phase) * 0.14;
      const driftY = Math.cos(t * n.speed * 0.8 + n.phase) * 0.14;

      n.pos.set(n.basePos.x + driftX, n.basePos.y + driftY, n.basePos.z);

      const distSq = n.pos.distanceToSquared(cursorWorld);
      if (distSq < closestDistSq) {
        closestDistSq = distSq;
        closestNodeIdx = i;
      }
      // Subtle attraction toward cursor for nearby nodes
      if (distSq < 6.0) {
        const pull = (1 - distSq / 6.0) * 0.25;
        n.pos.lerp(cursorWorld, pull * 0.25);
      }
    }

    // Update instanced spheres
    if (sphereMeshRef.current) {
      sphereIndices.forEach((nodeIdx, instIdx) => {
        const n = nodes[nodeIdx];
        const nearCursor = n.pos.distanceToSquared(cursorWorld) < 3.6;
        const pulse = n.isHighlighted
          ? 1.25 + Math.sin(t * 2.1 + n.phase) * 0.2
          : 1.0;
        const scale = nearCursor ? Math.max(pulse, 1.38) : pulse;

        dummy.position.copy(n.pos);
        dummy.scale.setScalar(scale);
        dummy.rotation.set(0, 0, 0);
        dummy.updateMatrix();
        sphereMeshRef.current!.setMatrixAt(instIdx, dummy.matrix);

        tempColor.copy(nearCursor ? highlightColor : n.color);
        sphereMeshRef.current!.setColorAt(instIdx, tempColor);
      });
      sphereMeshRef.current.instanceMatrix.needsUpdate = true;
      if (sphereMeshRef.current.instanceColor) {
        sphereMeshRef.current.instanceColor.needsUpdate = true;
      }
    }

    // Update instanced rounded cubes
    if (cubeMeshRef.current) {
      cubeIndices.forEach((nodeIdx, instIdx) => {
        const n = nodes[nodeIdx];
        const nearCursor = n.pos.distanceToSquared(cursorWorld) < 3.6;
        const pulse = n.isHighlighted
          ? 1.2 + Math.sin(t * 2.1 + n.phase) * 0.18
          : 1.0;
        const scale = nearCursor ? Math.max(pulse, 1.32) : pulse;

        dummy.position.copy(n.pos);
        dummy.scale.setScalar(scale);
        dummy.rotation.set(t * 0.2 + n.phase, t * 0.15 + n.phase, 0);
        dummy.updateMatrix();
        cubeMeshRef.current!.setMatrixAt(instIdx, dummy.matrix);

        tempColor.copy(nearCursor ? highlightColor : n.color);
        cubeMeshRef.current!.setColorAt(instIdx, tempColor);
      });
      cubeMeshRef.current.instanceMatrix.needsUpdate = true;
      if (cubeMeshRef.current.instanceColor) {
        cubeMeshRef.current.instanceColor.needsUpdate = true;
      }
    }

    // Update static edge positions so lines follow gentle drift
    if (baseLinesRef.current) {
      const attr = baseLinesRef.current.geometry.getAttribute(
        "position"
      ) as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      for (let i = 0; i < edgeIndices.length; i++) {
        const p = nodes[edgeIndices[i]].pos;
        arr[i * 3] = p.x;
        arr[i * 3 + 1] = p.y;
        arr[i * 3 + 2] = p.z;
      }
      attr.needsUpdate = true;
    }

    // Highlight connections to closest 3 neighbors near cursor
    if (activeLinesRef.current && closestNodeIdx !== -1) {
      const attr = activeLinesRef.current.geometry.getAttribute(
        "position"
      ) as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const origin = nodes[closestNodeIdx];
      const neighbors = origin.neighbors.slice(0, 3);
      for (let i = 0; i < 3; i++) {
        const target = nodes[neighbors[i] ?? closestNodeIdx];
        const base = i * 6;
        arr[base] = origin.pos.x;
        arr[base + 1] = origin.pos.y;
        arr[base + 2] = origin.pos.z;
        arr[base + 3] = target.pos.x;
        arr[base + 4] = target.pos.y;
        arr[base + 5] = target.pos.z;
      }
      attr.needsUpdate = true;
    }
  });

  return (
    <>
      <fog attach="fog" args={["#ffffff", 8, 19]} />
      <ambientLight intensity={0.95} />
      <directionalLight position={[5, 8, 6]} intensity={0.85} color="#faf6f2" />

      <group ref={groupRef}>
        <lineSegments
          ref={baseLinesRef}
          geometry={baseLineGeo}
          material={baseLineMat}
        />
        <lineSegments
          ref={activeLinesRef}
          geometry={activeLineGeo}
          material={activeLineMat}
        />
        <instancedMesh
          ref={sphereMeshRef}
          args={[sphereGeo, nodeMat, sphereIndices.length]}
        />
        <instancedMesh
          ref={cubeMeshRef}
          args={[cubeGeo, nodeMat, cubeIndices.length]}
        />
      </group>
    </>
  );
}

export default function Hero3DBackground() {
  const containerRef = useRef<HTMLDivElement>(null);
  const pointerRef = useRef({ x: 0, y: 0 });
  const scrollRef = useRef(0);

  const [canRender3D, setCanRender3D] = useState<boolean | null>(null);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [nodeCount, setNodeCount] = useState(70);
  const [isVisible, setIsVisible] = useState(true);
  const [isTabVisible, setIsTabVisible] = useState(true);
  const [scrollOpacity, setScrollOpacity] = useState(1);

  useEffect(() => {
    const conn = (navigator as NetworkConnection).connection;
    const saveData = Boolean(conn?.saveData);
    const lowPower =
      typeof navigator.hardwareConcurrency === "number" &&
      navigator.hardwareConcurrency <= 2;
    const hasWebGL = detectWebGLSupport();

    setCanRender3D(hasWebGL && !saveData && !lowPower);
    setNodeCount(window.innerWidth < 768 ? 25 : 70);

    const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(motionQuery.matches);
    const onMotionChange = (e: MediaQueryListEvent) =>
      setReducedMotion(e.matches);
    motionQuery.addEventListener("change", onMotionChange);

    const onPointerMove = (e: PointerEvent) => {
      pointerRef.current.x = (e.clientX / window.innerWidth) * 2 - 1;
      pointerRef.current.y = -((e.clientY / window.innerHeight) * 2 - 1);
    };

    const onScroll = () => {
      const progress = Math.min(
        1,
        window.scrollY / Math.max(420, window.innerHeight * 0.85)
      );
      scrollRef.current = progress;
      setScrollOpacity(Math.max(0, 1 - progress * 1.15));
    };

    const onVisibilityChange = () => {
      setIsTabVisible(document.visibilityState === "visible");
    };

    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", onVisibilityChange);

    const observer = new IntersectionObserver(
      ([entry]) => {
        setIsVisible(entry.isIntersecting);
      },
      { threshold: 0.01 }
    );
    if (containerRef.current) {
      observer.observe(containerRef.current);
    }

    return () => {
      motionQuery.removeEventListener("change", onMotionChange);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      observer.disconnect();
    };
  }, []);

  if (canRender3D === false) {
    return (
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 -z-10"
        style={{ opacity: scrollOpacity }}
      >
        <AnimatedGridPattern numSquares={24} maxOpacity={0.14} />
      </div>
    );
  }

  if (canRender3D === null) {
    return null;
  }

  const frameloop =
    !isVisible || !isTabVisible
      ? "never"
      : reducedMotion
      ? "demand"
      : "always";

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-10 transition-opacity duration-300"
      style={{ opacity: scrollOpacity }}
    >
      <Canvas
        dpr={[1, 1.5]}
        frameloop={frameloop}
        camera={{ position: [0, 0, 9.2], fov: 48 }}
        gl={{ alpha: true, antialias: true, powerPreference: "low-power" }}
      >
        <KnowledgeGraphScene
          nodeCount={nodeCount}
          reducedMotion={reducedMotion}
          pointerRef={pointerRef}
          scrollRef={scrollRef}
        />
      </Canvas>
    </div>
  );
}
