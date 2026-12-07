import * as THREE from "three";

/** The stained glass shared by the landmarks and the lake town: an original pattern and its material. */

/** Stained glass: a radiating eight-point star in teal, gold and rose behind dark lead lines. */
export const stainedGlass = (() => {
  let tex: THREE.CanvasTexture | null = null;
  return () => {
    if (tex) return tex;
    const S = 256;
    const c = document.createElement("canvas");
    c.width = c.height = S;
    const x = c.getContext("2d")!;
    const colors = ["#2f9c94", "#e8b64a", "#6aa3e0", "#d86a74", "#8fd0b8", "#f2d27a", "#4b6fbf", "#c78ad8"];
    // wedges radiating from the centre
    for (let i = 0; i < 16; i++) {
      x.fillStyle = colors[i % colors.length];
      x.beginPath();
      x.moveTo(S / 2, S / 2);
      x.arc(S / 2, S / 2, S, (i / 16) * Math.PI * 2, ((i + 1) / 16) * Math.PI * 2);
      x.closePath();
      x.fill();
    }
    // concentric rings of lighter glass
    for (const [r, a] of [
      [S * 0.42, 0.18],
      [S * 0.26, 0.28],
    ] as const) {
      x.fillStyle = `rgba(255,250,235,${a})`;
      x.beginPath();
      x.arc(S / 2, S / 2, r, 0, Math.PI * 2);
      x.fill();
    }
    // the eight-point star in gold
    x.fillStyle = "#f6d070";
    x.beginPath();
    for (let i = 0; i < 16; i++) {
      const a = (i / 16) * Math.PI * 2 - Math.PI / 2;
      const r = i % 2 === 0 ? (i % 4 === 0 ? S * 0.3 : S * 0.2) : S * 0.08;
      const px = S / 2 + Math.cos(a) * r;
      const py = S / 2 + Math.sin(a) * r;
      if (i === 0) x.moveTo(px, py);
      else x.lineTo(px, py);
    }
    x.closePath();
    x.fill();
    // lead lines
    x.strokeStyle = "#2a2433";
    x.lineWidth = 4;
    for (let i = 0; i < 16; i++) {
      const a = (i / 16) * Math.PI * 2;
      x.beginPath();
      x.moveTo(S / 2, S / 2);
      x.lineTo(S / 2 + Math.cos(a) * S, S / 2 + Math.sin(a) * S);
      x.stroke();
    }
    for (const r of [S * 0.42, S * 0.26, S * 0.08]) {
      x.beginPath();
      x.arc(S / 2, S / 2, r, 0, Math.PI * 2);
      x.stroke();
    }
    tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  };
})();

/**
 * Glass that glows softly, like light coming through it. Pulled toward the camera in
 * the depth test so it never flickers against the wall it is set into.
 */
export const glassMaterial = (() => {
  let m: THREE.MeshBasicMaterial | null = null;
  return () =>
    (m ??= new THREE.MeshBasicMaterial({
      map: stainedGlass(),
      toneMapped: false,
      color: "#e8e8e8",
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
    }));
})();

