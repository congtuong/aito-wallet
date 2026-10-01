"use client";

import { useEffect, useRef } from "react";

export function WalletScene() {
  const hostRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    let disposed = false;
    let teardown = () => {};
    import("three").then((THREE) => {
      if (disposed) return;
      let renderer: InstanceType<typeof THREE.WebGLRenderer>;
      try {
        renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
      } catch {
        return;
      }
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.1;
      host.appendChild(renderer.domElement);
      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(37, 1, 0.1, 100);
      const group = new THREE.Group();
      const restingYaw = -0.18, restingPitch = 0.055;
      group.rotation.set(restingPitch, restingYaw, 0);
      scene.add(group);
      const shape = new THREE.Shape();
      const w = 4.6, h = 2.95, r = 0.28;
      shape.moveTo(-w / 2 + r, -h / 2);
      shape.lineTo(w / 2 - r, -h / 2);
      shape.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r);
      shape.lineTo(w / 2, h / 2 - r);
      shape.quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2);
      shape.lineTo(-w / 2 + r, h / 2);
      shape.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r);
      shape.lineTo(-w / 2, -h / 2 + r);
      shape.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2);
      const geometry = new THREE.ExtrudeGeometry(shape, { depth: 0.38, bevelEnabled: true, bevelThickness: 0.09, bevelSize: 0.09, bevelSegments: 4, steps: 1, curveSegments: 16 });
      geometry.center();
      const face = new THREE.MeshPhysicalMaterial({ color: "#ffc5a9", roughness: 0.38, metalness: 0.15, clearcoat: 0.4 });
      const edge = new THREE.MeshStandardMaterial({ color: "#b95737", roughness: 0.42, metalness: 0.3 });
      const wallet = new THREE.Mesh(geometry, [face, edge]);
      group.add(wallet);
      const claspGeometry = new THREE.BoxGeometry(0.72, 0.65, 0.15);
      const clasp = new THREE.Mesh(claspGeometry, edge);
      clasp.position.set(2.08, 0, 0.32);
      group.add(clasp);
      const buttonGeometry = new THREE.SphereGeometry(0.11, 20, 12);
      const buttonMaterial = new THREE.MeshStandardMaterial({ color: "#ffe3bc", metalness: 0.8, roughness: 0.25 });
      const button = new THREE.Mesh(buttonGeometry, buttonMaterial);
      button.scale.z = 0.35;
      button.position.set(2.07, 0, 0.43);
      group.add(button);
      const seamGeometry = new THREE.EdgesGeometry(geometry, 60);
      const seamMaterial = new THREE.LineBasicMaterial({ color: "#ffdec8", transparent: true, opacity: 0.35 });
      group.add(new THREE.LineSegments(seamGeometry, seamMaterial));
      scene.add(new THREE.HemisphereLight(0xffe9db, 0x14244e, 3));
      const key = new THREE.DirectionalLight(0xfffaf0, 5);
      key.position.set(-4, 5, 6);
      scene.add(key);
      const rim = new THREE.DirectionalLight(0x779cff, 4);
      rim.position.set(4, -2, -1);
      scene.add(rim);
      let frame = 0;
      let visible = false;
      let pointerX = 0, pointerY = 0;
      const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
      const render = () => {
        frame = 0;
        const yaw = restingYaw + (preference.matches ? 0 : pointerX * 0.065);
        const pitch = restingPitch + (preference.matches ? 0 : -pointerY * 0.045);
        group.rotation.y += (yaw - group.rotation.y) * 0.12;
        group.rotation.x += (pitch - group.rotation.x) * 0.12;
        renderer.render(scene, camera);
        if (!renderer.getContext().isContextLost()) host.dataset.ready = "true";
        if (visible && !document.hidden && (Math.abs(group.rotation.y - yaw) > 0.0001 || Math.abs(group.rotation.x - pitch) > 0.0001) && !preference.matches) frame = requestAnimationFrame(render);
      };
      const invalidate = () => { if (!frame && visible && !document.hidden) frame = requestAnimationFrame(render); };
      const resize = () => {
        const { width, height } = host.getBoundingClientRect();
        if (!width || !height) return;
        renderer.setSize(width, height);
        camera.aspect = width / height;
        camera.position.z = Math.max(9, 8.1 / camera.aspect);
        camera.updateProjectionMatrix();
        invalidate();
      };
      const move = (event: PointerEvent) => {
        const bounds = host.getBoundingClientRect();
        pointerX = (event.clientX - bounds.left) / bounds.width - 0.5;
        pointerY = (event.clientY - bounds.top) / bounds.height - 0.5;
        invalidate();
      };
      const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) invalidate(); else { cancelAnimationFrame(frame); frame = 0; } });
      observer.observe(host);
      const sizeObserver = new ResizeObserver(resize);
      sizeObserver.observe(host);
      host.parentElement?.addEventListener("pointermove", move);
      document.addEventListener("visibilitychange", invalidate);
      preference.addEventListener("change", invalidate);
      const lost = () => { delete host.dataset.ready; };
      renderer.domElement.addEventListener("webglcontextlost", lost);
      resize();
      teardown = () => {
        observer.disconnect(); sizeObserver.disconnect(); cancelAnimationFrame(frame);
        host.parentElement?.removeEventListener("pointermove", move);
        document.removeEventListener("visibilitychange", invalidate);
        preference.removeEventListener("change", invalidate);
        geometry.dispose(); seamGeometry.dispose(); claspGeometry.dispose(); buttonGeometry.dispose(); buttonMaterial.dispose(); face.dispose(); edge.dispose(); seamMaterial.dispose();
        renderer.domElement.removeEventListener("webglcontextlost", lost);
        renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove(); delete host.dataset.ready;
      };
    });
    return () => { disposed = true; teardown(); };
  }, []);

  return <div className="exhibit-canvas" ref={hostRef} aria-hidden="true" />;
}
