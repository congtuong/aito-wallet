/**
 * High-Performance Celebratory Canvas Confetti Engine for CourtPay Landing
 *
 * Features:
 * - 3 distinct burst origins (Center radial blast + Left & Right upward arc cannons)
 * - 4 celebratory particle shapes:
 *   1. 3D Tumbling Paper Ribbons (with 3D wobble flipping)
 *   2. Glistening 4-Point Stars (Sparkles)
 *   3. Metallic Coins (spinning '₫' discs)
 *   4. Mini Stylized Shuttlecocks (CourtPay badminton signature)
 * - Vibrant palette matching the ui-color-palette design tokens
 * - Runs smoothly at 60 FPS via requestAnimationFrame, auto-stops when particles leave screen
 */

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  w: number;
  h: number;
  color: string;
  shape: "ribbon" | "star" | "coin" | "shuttle";
  rotation: number;
  vRot: number;
  wobble: number;
  vWobble: number;
  drag: number;
  gravity: number;
  opacity: number;
  decay: number;
}

const PALETTE = [
  "#FFDE59", // Lemon Gold
  "#10B981", // Emerald Mint
  "#38BDF8", // Sky Cyan
  "#A855F7", // Royal Lavender
  "#FB923C", // Warm Tangerine
  "#FFFFFF", // Pure White Sparkle
  "#F43F5E", // Rose Red accent
  "#E2E8F0", // Silver White
];

export interface ConfettiCannonController {
  fire: (originX?: number, originY?: number) => void;
  clear: () => void;
  resize: () => void;
  destroy: () => void;
}

export function createConfettiCannon(canvas: HTMLCanvasElement): ConfettiCannonController {
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    return { fire: () => {}, clear: () => {}, resize: () => {}, destroy: () => {} };
  }

  let particles: Particle[] = [];
  let animId: number | null = null;
  let width = 0;
  let height = 0;
  let dpr = 1;
  let lastTime = 0;

  function syncSize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = canvas.clientWidth || window.innerWidth;
    height = canvas.clientHeight || window.innerHeight;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx?.scale(dpr, dpr);
  }

  syncSize();

  function spawnBurst(originX: number, originY: number, count = 50, arcType: "radial" | "left" | "right" = "radial") {
    for (let i = 0; i < count; i++) {
      let angle: number;
      let speed: number;

      if (arcType === "left") {
        // Shoots from lower left towards top-right
        angle = -Math.PI * 0.35 + (Math.random() - 0.5) * 0.55;
        speed = 14 + Math.random() * 16;
      } else if (arcType === "right") {
        // Shoots from lower right towards top-left
        angle = -Math.PI * 0.65 + (Math.random() - 0.5) * 0.55;
        speed = 14 + Math.random() * 16;
      } else {
        // Radial 360 burst with upward bias
        angle = Math.random() * Math.PI * 2;
        speed = 8 + Math.random() * 18;
      }

      const shapePick = Math.random();
      const shape: Particle["shape"] =
        shapePick < 0.55 ? "ribbon" : shapePick < 0.75 ? "star" : shapePick < 0.9 ? "coin" : "shuttle";

      particles.push({
        x: originX,
        y: originY,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - (arcType === "radial" ? 3 : 6),
        w: shape === "ribbon" ? 10 + Math.random() * 6 : shape === "shuttle" ? 14 : 9,
        h: shape === "ribbon" ? 6 + Math.random() * 4 : shape === "shuttle" ? 16 : 9,
        color: PALETTE[Math.floor(Math.random() * PALETTE.length)],
        shape,
        rotation: Math.random() * Math.PI * 2,
        vRot: (Math.random() - 0.5) * 0.25,
        wobble: Math.random() * Math.PI * 2,
        vWobble: 0.08 + Math.random() * 0.12,
        drag: 0.94 + Math.random() * 0.03,
        gravity: 0.38 + Math.random() * 0.2,
        opacity: 1,
        decay: 0.005 + Math.random() * 0.008,
      });
    }
  }

  function drawStar(c: CanvasRenderingContext2D, size: number) {
    c.beginPath();
    for (let j = 0; j < 4; j++) {
      const a = (j * Math.PI) / 2;
      const x1 = Math.cos(a) * size;
      const y1 = Math.sin(a) * size;
      const x2 = Math.cos(a + Math.PI / 4) * (size * 0.35);
      const y2 = Math.sin(a + Math.PI / 4) * (size * 0.35);
      if (j === 0) c.moveTo(x1, y1);
      else c.lineTo(x1, y1);
      c.lineTo(x2, y2);
    }
    c.closePath();
    c.fill();
  }

  function drawShuttle(c: CanvasRenderingContext2D, w: number, h: number) {
    // Feather cone (white/light)
    c.fillStyle = "#FFFFFF";
    c.beginPath();
    c.moveTo(0, -h * 0.5);
    c.lineTo(-w * 0.45, h * 0.25);
    c.lineTo(w * 0.45, h * 0.25);
    c.closePath();
    c.fill();
    // Red band
    c.fillStyle = "#E11D48";
    c.fillRect(-w * 0.3, h * 0.25, w * 0.6, h * 0.15);
    // Cork dome (gold/warm)
    c.fillStyle = "#FFDE59";
    c.beginPath();
    c.arc(0, h * 0.45, w * 0.25, 0, Math.PI);
    c.fill();
  }

  function render(time: number) {
    if (!ctx) return;
    const step = lastTime ? Math.min((time - lastTime) / (1000 / 60), 3) : 1;
    lastTime = time;

    ctx.clearRect(0, 0, width, height);

    for (let i = particles.length - 1; i >= 0; i--) {
      const p = particles[i];

      // Physics integration
      const drag = Math.pow(p.drag, step);
      p.vx *= drag;
      p.vy = p.vy * drag + p.gravity * step;
      p.x += p.vx * step;
      p.y += p.vy * step;
      p.rotation += p.vRot * step;
      p.wobble += p.vWobble * step;
      p.opacity -= p.decay * step;

      // Kill dead or out of bounds particles
      if (p.opacity <= 0 || p.y > height + 80) {
        particles.splice(i, 1);
        continue;
      }

      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rotation);
      ctx.scale(Math.cos(p.wobble), 1);
      ctx.globalAlpha = Math.max(0, p.opacity);
      ctx.fillStyle = p.color;

      if (p.shape === "ribbon") {
        ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
      } else if (p.shape === "star") {
        drawStar(ctx, p.w * 0.7);
      } else if (p.shape === "coin") {
        ctx.beginPath();
        ctx.arc(0, 0, p.w * 0.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "rgba(0,0,0,0.18)";
        ctx.lineWidth = 1;
        ctx.stroke();
      } else if (p.shape === "shuttle") {
        drawShuttle(ctx, p.w, p.h);
      }

      ctx.restore();
    }

    if (particles.length > 0) {
      animId = requestAnimationFrame(render);
    } else {
      animId = null;
      ctx.clearRect(0, 0, width, height);
    }
  }

  function fire(targetX?: number, targetY?: number) {
    clear();
    syncSize();

    // Default origin: around the phone card (center right on desktop, center bottom on mobile)
    const cx = targetX ?? (width > 1023 ? width * 0.73 : width * 0.5);
    const cy = targetY ?? (width > 1023 ? height * 0.54 : height * 0.65);

    // 1. Center radial burst
    spawnBurst(cx, cy, 60, "radial");

    // 2. Left upward cannon (shooting from bottom-left of card up towards right)
    const spread = Math.min(140, width * 0.25);
    spawnBurst(cx - spread, cy + 120, 45, "left");

    // 3. Right upward cannon (shooting from bottom-right of card up towards left)
    spawnBurst(cx + spread, cy + 120, 45, "right");

    if (!animId) {
      animId = requestAnimationFrame(render);
    }
  }

  function clear() {
    if (animId) {
      cancelAnimationFrame(animId);
      animId = null;
    }
    particles = [];
    lastTime = 0;
    if (ctx) {
      ctx.clearRect(0, 0, width, height);
    }
  }

  return {
    fire,
    clear,
    resize: syncSize,
    destroy: clear,
  };
}
