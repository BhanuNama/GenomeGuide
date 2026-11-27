import { useEffect, useRef } from 'react';
import * as THREE from 'three';

/**
 * DnaCanvas V2 — High-precision WebGL Double-Helix Molecular Visualization
 * Features continuous TubeGeometry backbone ribbons, split hydrogen-bonded base-pair rungs,
 * traveling mutation scan-wave pulse, subtle depth fog, and damped orbital inertia.
 */
export default function DnaCanvas({ height = 460, interactive = true, className = '' }) {
  const mountRef = useRef(null);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x090d16, 0.016);

    const width = container.clientWidth || 480;
    const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 120);
    camera.position.set(0, 0, 31);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    container.appendChild(renderer.domElement);

    const dnaGroup = new THREE.Group();
    scene.add(dnaGroup);

    // Helix geometry constants
    const numPairs = 34;
    const radius = 4.9;
    const heightStep = 0.84;
    const angleStep = 0.34;
    const yOffset = ((numPairs - 1) * heightStep) / 2;

    const strandAPoints = [];
    const strandBPoints = [];

    for (let i = 0; i < numPairs; i++) {
      const a = i * angleStep;
      const y = i * heightStep - yOffset;
      strandAPoints.push(new THREE.Vector3(Math.cos(a) * radius, y, Math.sin(a) * radius));
      strandBPoints.push(new THREE.Vector3(Math.cos(a + Math.PI) * radius, y, Math.sin(a + Math.PI) * radius));
    }

    // Continuous smooth helical backbone ribbons
    const curveA = new THREE.CatmullRomCurve3(strandAPoints);
    const curveB = new THREE.CatmullRomCurve3(strandBPoints);

    const tubeGeomA = new THREE.TubeGeometry(curveA, 160, 0.22, 12, false);
    const tubeGeomB = new THREE.TubeGeometry(curveB, 160, 0.22, 12, false);

    const matStrandA = new THREE.MeshStandardMaterial({
      color: 0x14b8a6,
      roughness: 0.22,
      metalness: 0.55,
      emissive: 0x0f766e,
      emissiveIntensity: 0.38,
    });

    const matStrandB = new THREE.MeshStandardMaterial({
      color: 0x94a3b8,
      roughness: 0.28,
      metalness: 0.65,
      emissive: 0x1e293b,
      emissiveIntensity: 0.25,
    });

    const tubeMeshA = new THREE.Mesh(tubeGeomA, matStrandA);
    const tubeMeshB = new THREE.Mesh(tubeGeomB, matStrandB);
    dnaGroup.add(tubeMeshA, tubeMeshB);

    // Nucleotide nodes + split base-pair rungs
    const nodeGeom = new THREE.SphereGeometry(0.36, 18, 18);
    const capGeom  = new THREE.SphereGeometry(0.16, 12, 12);
    const halfLen  = radius * 0.82;
    const rungGeom = new THREE.CylinderGeometry(0.085, 0.085, halfLen, 10);

    const baseRungMatA = new THREE.MeshStandardMaterial({
      color: 0x2dd4bf,
      roughness: 0.3,
      metalness: 0.4,
      emissive: 0x0d9488,
      emissiveIntensity: 0.25,
    });

    const baseRungMatB = new THREE.MeshStandardMaterial({
      color: 0x64748b,
      roughness: 0.35,
      metalness: 0.45,
      emissive: 0x0f172a,
      emissiveIntensity: 0.15,
    });

    const pulseNodeMat = new THREE.MeshStandardMaterial({
      color: 0x5eead4,
      roughness: 0.15,
      metalness: 0.2,
      emissive: 0x14b8a6,
      emissiveIntensity: 0.9,
    });

    const pairs = [];
    const upVec = new THREE.Vector3(0, 1, 0);

    for (let i = 0; i < numPairs; i++) {
      const p1 = strandAPoints[i];
      const p2 = strandBPoints[i];
      const dir = new THREE.Vector3().subVectors(p2, p1).normalize();
      const quat = new THREE.Quaternion().setFromUnitVectors(upVec, dir);

      const n1Mat = new THREE.MeshStandardMaterial({
        color: 0x2dd4bf,
        roughness: 0.2,
        metalness: 0.4,
        emissive: 0x0f766e,
        emissiveIntensity: 0.35,
      });
      const n2Mat = new THREE.MeshStandardMaterial({
        color: 0xe2e8f0,
        roughness: 0.25,
        metalness: 0.5,
        emissive: 0x334155,
        emissiveIntensity: 0.2,
      });

      const s1 = new THREE.Mesh(nodeGeom, n1Mat);
      s1.position.copy(p1);
      const s2 = new THREE.Mesh(nodeGeom, n2Mat);
      s2.position.copy(p2);

      // Left half rung + right half rung leaving clean H-bond center gap
      const mid1 = new THREE.Vector3().lerpVectors(p1, p2, 0.24);
      const mid2 = new THREE.Vector3().lerpVectors(p1, p2, 0.76);

      const r1 = new THREE.Mesh(rungGeom, baseRungMatA);
      r1.position.copy(mid1);
      r1.quaternion.copy(quat);

      const r2 = new THREE.Mesh(rungGeom, baseRungMatB);
      r2.position.copy(mid2);
      r2.quaternion.copy(quat);

      // Central H-bond marker dot
      const center = new THREE.Vector3().lerpVectors(p1, p2, 0.5);
      const bond = new THREE.Mesh(capGeom, pulseNodeMat);
      bond.position.copy(center);

      dnaGroup.add(s1, s2, r1, r2, bond);
      pairs.push({ s1, s2, n1Mat, n2Mat, bond, baseY: p1.y, idx: i });
    }

    // Precision depth field particles
    const particleCount = 110;
    const pGeom = new THREE.BufferGeometry();
    const pPos = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount * 3; i += 3) {
      pPos[i]     = (Math.random() - 0.5) * 40;
      pPos[i + 1] = (Math.random() - 0.5) * 36;
      pPos[i + 2] = (Math.random() - 0.5) * 20 - 4;
    }
    pGeom.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
    const pMat = new THREE.PointsMaterial({
      color: 0x5eead4,
      size: 0.18,
      transparent: true,
      opacity: 0.42,
    });
    const particles = new THREE.Points(pGeom, pMat);
    scene.add(particles);

    // Lighting rig
    scene.add(new THREE.AmbientLight(0xf8fafc, 0.7));
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.5);
    keyLight.position.set(14, 20, 18);
    scene.add(keyLight);

    const rimLight = new THREE.PointLight(0x14b8a6, 3.2, 48);
    rimLight.position.set(-12, 4, 14);
    scene.add(rimLight);

    const fillLight = new THREE.PointLight(0x94a3b8, 1.6, 48);
    fillLight.position.set(12, -10, -10);
    scene.add(fillLight);

    dnaGroup.rotation.z = 0.28;

    // Smooth damped orbit & hover interaction
    let isDragging = false;
    let prev = { x: 0, y: 0 };
    let vel  = { x: 0, y: 0 };
    let hover = { x: 0, y: 0 };

    const onDown = (e) => {
      if (!interactive) return;
      isDragging = true;
      prev = { x: e.clientX, y: e.clientY };
      container.style.cursor = 'grabbing';
    };

    const onMove = (e) => {
      if (!interactive) return;
      const rect = container.getBoundingClientRect();
      hover.x = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
      hover.y = -((e.clientY - rect.top) / rect.height - 0.5) * 2;
      if (isDragging) {
        vel.x = (e.clientX - prev.x) * 0.007;
        vel.y = (e.clientY - prev.y) * 0.007;
        prev = { x: e.clientX, y: e.clientY };
      }
    };

    const onUp = () => {
      isDragging = false;
      if (container) container.style.cursor = interactive ? 'grab' : 'default';
    };

    const onWheel = (e) => {
      if (!interactive) return;
      e.preventDefault();
      camera.position.z = Math.max(20, Math.min(44, camera.position.z + e.deltaY * 0.015));
    };

    if (interactive) {
      container.addEventListener('mousedown', onDown);
      window.addEventListener('mousemove', onMove);
      window.addEventListener('mouseup', onUp);
      container.addEventListener('wheel', onWheel, { passive: false });
    }

    let animId;
    const clock = new THREE.Clock();

    const animate = () => {
      animId = requestAnimationFrame(animate);
      const t = clock.getElapsedTime();

      // Continuous rotation + damped drag inertia
      dnaGroup.rotation.y += 0.0055 + vel.x;
      dnaGroup.rotation.x += vel.y;
      vel.x *= 0.93;
      vel.y *= 0.93;

      if (!isDragging) {
        const targetX = hover.y * 0.24;
        dnaGroup.rotation.x += (targetX - dnaGroup.rotation.x) * 0.045;
      }

      particles.rotation.y = t * 0.025;

      // Traveling scan-wave pulse along helix base pairs
      const scanPos = ((t * 5.5) % (numPairs + 10)) - 5;
      for (let i = 0; i < pairs.length; i++) {
        const p = pairs[i];
        const dist = Math.abs(i - scanPos);
        const pulse = Math.max(0, 1 - dist / 4.0);
        const scale = 1 + pulse * 0.42;
        p.s1.scale.setScalar(scale);
        p.s2.scale.setScalar(1 + pulse * 0.24);
        p.bond.scale.setScalar(0.85 + pulse * 0.85);
        p.n1Mat.emissiveIntensity = 0.35 + pulse * 1.15;
      }

      rimLight.position.x = Math.cos(t * 0.6) * 14;
      rimLight.position.z = Math.sin(t * 0.6) * 14;

      renderer.render(scene, camera);
    };
    animate();

    const onResize = () => {
      if (!container) return;
      const w = container.clientWidth || 480;
      camera.aspect = w / height;
      camera.updateProjectionMatrix();
      renderer.setSize(w, height);
    };
    window.addEventListener('resize', onResize);

    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener('resize', onResize);
      if (interactive) {
        container.removeEventListener('mousedown', onDown);
        window.removeEventListener('mousemove', onMove);
        window.removeEventListener('mouseup', onUp);
        container.removeEventListener('wheel', onWheel);
      }
      tubeGeomA.dispose();
      tubeGeomB.dispose();
      nodeGeom.dispose();
      capGeom.dispose();
      rungGeom.dispose();
      pGeom.dispose();
      matStrandA.dispose();
      matStrandB.dispose();
      baseRungMatA.dispose();
      baseRungMatB.dispose();
      pulseNodeMat.dispose();
      pMat.dispose();
      pairs.forEach((p) => {
        p.n1Mat.dispose();
        p.n2Mat.dispose();
      });
      renderer.dispose();
      if (container.contains(renderer.domElement)) {
        container.removeChild(renderer.domElement);
      }
    };
  }, [height, interactive]);

  return (
    <div
      ref={mountRef}
      className={className}
      style={{
        width: '100%',
        height: `${height}px`,
        position: 'relative',
        cursor: interactive ? 'grab' : 'default',
        overflow: 'hidden',
        userSelect: 'none',
      }}
    />
  );
}
