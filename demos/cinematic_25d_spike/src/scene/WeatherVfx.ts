import * as THREE from 'three';

interface Spark {
  active: boolean;
  pos: THREE.Vector3;
  vel: THREE.Vector3;
  life: number;
  maxLife: number;
  warm: boolean;
}

interface SplashRing {
  x: number;
  z: number;
  age: number;
  maxAge: number;
  maxRadius: number;
}

interface SteamPuff {
  origin: THREE.Vector3;
  pos: THREE.Vector3;
  velY: number;
  age: number;
  maxAge: number;
  seed: number;
}

/**
 * 3D Slanted Rain Streaks + Wet Puddle Splash Rings + Rising Steam + Directional Slash Sparks.
 * Driven exclusively by `vfxDt` so rain, steam, and sparks continue flowing vividly during hitstop!
 */
export class WeatherVfx {
  public readonly group = new THREE.Group();

  // Rain streaks (line segments)
  private readonly rainCount = 420;
  private readonly rainPositions: Float32Array;
  private readonly rainSeeds: Float32Array;
  private readonly rainGeo: THREE.BufferGeometry;
  private readonly rainLines: THREE.LineSegments;
  private readonly rainMat: THREE.LineBasicMaterial;

  // Ground splash rings
  private readonly splashRings: SplashRing[] = [];
  private readonly splashMeshes: THREE.Mesh[] = [];

  // Steam puffs
  private readonly steamPuffs: SteamPuff[] = [];
  private readonly steamMeshes: THREE.Mesh[] = [];

  // Directional electric baton slash sparks (streaks)
  private readonly maxSparks = 72;
  private readonly sparks: Spark[] = [];
  private readonly sparkPositions: Float32Array;
  private readonly sparkColors: Float32Array;
  private readonly sparkGeo: THREE.BufferGeometry;
  private readonly sparkLines: THREE.LineSegments;

  constructor(steamVents: THREE.Vector3[]) {
    // 1. 3D Slanted Rain Streaks spanning foreground, midground & near-background
    this.rainPositions = new Float32Array(this.rainCount * 2 * 3);
    this.rainSeeds = new Float32Array(this.rainCount * 4); // x, y, z, speed
    for (let i = 0; i < this.rainCount; i++) {
      this.rainSeeds[i * 4 + 0] = (Math.random() - 0.5) * 24.0;
      this.rainSeeds[i * 4 + 1] = Math.random() * 8.5;
      // Spread across foreground (+3.2) to background (-5.0)
      this.rainSeeds[i * 4 + 2] = -4.8 + Math.random() * 8.2;
      this.rainSeeds[i * 4 + 3] = 11.5 + Math.random() * 5.5;
    }

    this.rainGeo = new THREE.BufferGeometry();
    this.rainGeo.setAttribute('position', new THREE.BufferAttribute(this.rainPositions, 3));
    this.rainMat = new THREE.LineBasicMaterial({
      color: 0x9ec6de,
      transparent: true,
      opacity: 0.28,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.rainLines = new THREE.LineSegments(this.rainGeo, this.rainMat);
    this.group.add(this.rainLines);

    // 2. Ground Splash Rings on wet asphalt
    const ringGeo = new THREE.RingGeometry(0.65, 1.0, 12);
    ringGeo.rotateX(-Math.PI * 0.5);
    for (let i = 0; i < 28; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: 0xaad8ec,
        transparent: true,
        opacity: 0.35,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      });
      const m = new THREE.Mesh(ringGeo, mat);
      m.position.y = 0.022;
      this.group.add(m);
      this.splashMeshes.push(m);
      this.splashRings.push({
        x: (Math.random() - 0.5) * 16,
        z: -1.1 + Math.random() * 3.2,
        age: Math.random() * 0.65,
        maxAge: 0.45 + Math.random() * 0.3,
        maxRadius: 0.14 + Math.random() * 0.14,
      });
    }

    // 3. Rising soft radial pixel-dithered steam puffs from industrial vents (zero hard quad edges!)
    const steamCan = document.createElement('canvas');
    steamCan.width = 24;
    steamCan.height = 24;
    const sCtx = steamCan.getContext('2d')!;
    const sImg = sCtx.createImageData(24, 24);
    for (let y = 0; y < 24; y++) {
      for (let x = 0; x < 24; x++) {
        const dx = (x - 11.5) / 11.5;
        const dy = (y - 11.5) / 11.5;
        const r = Math.hypot(dx, dy);
        const falloff = Math.max(0, 1 - r);
        const a = Math.round(falloff * falloff * 255);
        const o = (y * 24 + x) * 4;
        sImg.data[o + 0] = 175;
        sImg.data[o + 1] = 205;
        sImg.data[o + 2] = 225;
        sImg.data[o + 3] = a;
      }
    }
    sCtx.putImageData(sImg, 0, 0);
    const steamTex = new THREE.CanvasTexture(steamCan);
    steamTex.minFilter = THREE.NearestFilter;
    steamTex.magFilter = THREE.NearestFilter;
    steamTex.generateMipmaps = false;

    const steamGeo = new THREE.PlaneGeometry(0.65, 0.65);
    for (const vent of steamVents) {
      for (let j = 0; j < 5; j++) {
        const mat = new THREE.MeshBasicMaterial({
          map: steamTex,
          transparent: true,
          opacity: 0.16,
          depthWrite: false,
        });
        const m = new THREE.Mesh(steamGeo, mat);
        this.group.add(m);
        this.steamMeshes.push(m);
        const maxAge = 2.0 + Math.random() * 1.4;
        this.steamPuffs.push({
          origin: vent.clone(),
          pos: vent.clone(),
          velY: 0.65 + Math.random() * 0.35,
          age: Math.random() * maxAge,
          maxAge,
          seed: Math.random() * 10,
        });
      }
    }

    // 4. Directional Electric Baton Slash Sparks (HDR additive lines picked up by selective bloom!)
    this.sparkPositions = new Float32Array(this.maxSparks * 2 * 3);
    this.sparkColors = new Float32Array(this.maxSparks * 2 * 3);
    for (let i = 0; i < this.maxSparks; i++) {
      this.sparks.push({
        active: false,
        pos: new THREE.Vector3(),
        vel: new THREE.Vector3(),
        life: 0,
        maxLife: 0.4,
        warm: i % 3 === 0,
      });
    }
    this.sparkGeo = new THREE.BufferGeometry();
    this.sparkGeo.setAttribute('position', new THREE.BufferAttribute(this.sparkPositions, 3));
    this.sparkGeo.setAttribute('color', new THREE.BufferAttribute(this.sparkColors, 3));
    const sparkMat = new THREE.LineBasicMaterial({
      vertexColors: true,
      transparent: true,
      opacity: 1.0,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.sparkLines = new THREE.LineSegments(this.sparkGeo, sparkMat);
    this.sparkLines.frustumCulled = false;
    this.group.add(this.sparkLines);
  }

  public clearSparks(): void {
    for (let i = 0; i < this.maxSparks; i++) {
      this.sparks[i].active = false;
      const idx = i * 6;
      this.sparkPositions[idx] = this.sparkPositions[idx + 3] = 0;
      this.sparkPositions[idx + 1] = this.sparkPositions[idx + 4] = -50;
      this.sparkPositions[idx + 2] = this.sparkPositions[idx + 5] = 0;
    }
    this.sparkGeo.attributes.position.needsUpdate = true;
  }

  public emitSlashSparks(originX: number, originY: number, originZ: number, facing: 1 | -1): void {
    let spawned = 0;
    for (let i = 0; i < this.maxSparks && spawned < 44; i++) {
      const s = this.sparks[i];
      if (!s.active || spawned < 24) {
        s.active = true;
        s.pos.set(
          originX + facing * (0.45 + Math.random() * 0.45),
          originY + (Math.random() - 0.35) * 0.7,
          originZ + (Math.random() - 0.5) * 0.25
        );
        const ang = (Math.random() - 0.42) * 1.45;
        const speed = 3.2 + Math.random() * 6.4;
        s.vel.set(
          facing * Math.cos(ang) * speed,
          Math.sin(ang) * speed + 1.8,
          (Math.random() - 0.5) * 2.2
        );
        s.life = 0;
        s.maxLife = 0.28 + Math.random() * 0.38;
        s.warm = spawned % 3 === 0;
        spawned++;
      }
    }
  }

  public update(vfxDt: number, camX: number, rainDensity: number): void {
    const dt = Math.min(vfxDt, 0.05);
    const activeRain = Math.floor(this.rainCount * THREE.MathUtils.clamp(rainDensity, 0, 1));
    const windX = -1.85;

    // 1. Update rain streaks
    for (let i = 0; i < this.rainCount; i++) {
      const idx = i * 6;
      if (i >= activeRain) {
        this.rainPositions[idx] = this.rainPositions[idx + 3] = 0;
        this.rainPositions[idx + 1] = this.rainPositions[idx + 4] = -50;
        this.rainPositions[idx + 2] = this.rainPositions[idx + 5] = 0;
        continue;
      }

      let x = this.rainSeeds[i * 4 + 0];
      let y = this.rainSeeds[i * 4 + 1];
      const z = this.rainSeeds[i * 4 + 2];
      const spd = this.rainSeeds[i * 4 + 3];

      y -= spd * dt;
      x += windX * dt;

      if (y < 0.0) {
        y += 8.5;
        x = camX + (Math.random() - 0.5) * 22.0;
      }
      if (x < camX - 12.0) x += 24.0;
      if (x > camX + 12.0) x -= 24.0;

      this.rainSeeds[i * 4 + 0] = x;
      this.rainSeeds[i * 4 + 1] = y;

      // Foreground streaks are longer/bolder for parallax readability
      const streakLen = z > 1.5 ? 0.42 : 0.28;
      this.rainPositions[idx + 0] = x;
      this.rainPositions[idx + 1] = y;
      this.rainPositions[idx + 2] = z;
      this.rainPositions[idx + 3] = x - windX * 0.025;
      this.rainPositions[idx + 4] = y + streakLen;
      this.rainPositions[idx + 5] = z;
    }
    this.rainGeo.attributes.position.needsUpdate = true;

    // 2. Update ground splash rings
    for (let i = 0; i < this.splashRings.length; i++) {
      const sr = this.splashRings[i];
      sr.age += dt;
      if (sr.age >= sr.maxAge) {
        sr.age = 0;
        sr.x = camX + (Math.random() - 0.5) * 14.0;
        sr.z = -1.1 + Math.random() * 3.1;
      }
      const t = sr.age / sr.maxAge;
      const mesh = this.splashMeshes[i];
      mesh.visible = rainDensity > 0.05;
      const rad = 0.02 + sr.maxRadius * t;
      mesh.position.set(sr.x, 0.022, sr.z);
      mesh.scale.set(rad, 1, rad);
      (mesh.material as THREE.MeshBasicMaterial).opacity = (1.0 - t) * 0.42 * rainDensity;
    }

    // 3. Update steam puffs
    for (let i = 0; i < this.steamPuffs.length; i++) {
      const p = this.steamPuffs[i];
      p.age += dt;
      if (p.age >= p.maxAge) {
        p.age = 0;
        p.pos.copy(p.origin);
      }
      const t = p.age / p.maxAge;
      p.pos.y = p.origin.y + p.velY * p.age;
      p.pos.x = p.origin.x + Math.sin(p.age * 1.8 + p.seed) * 0.24 - t * 0.35;
      const m = this.steamMeshes[i];
      m.position.copy(p.pos);
      const s = 0.45 + t * 1.45;
      m.scale.set(s, s, 1);
      (m.material as THREE.MeshBasicMaterial).opacity = Math.sin(t * Math.PI) * 0.14;
    }

    // 4. Update directional slash sparks (gravity + wet ground bounce!)
    for (let i = 0; i < this.maxSparks; i++) {
      const s = this.sparks[i];
      const idx = i * 6;
      if (!s.active) {
        this.sparkPositions[idx] = this.sparkPositions[idx + 3] = 0;
        this.sparkPositions[idx + 1] = this.sparkPositions[idx + 4] = -50;
        this.sparkPositions[idx + 2] = this.sparkPositions[idx + 5] = 0;
        continue;
      }

      s.life += dt;
      if (s.life >= s.maxLife) {
        s.active = false;
        continue;
      }

      s.vel.y -= 13.5 * dt;
      s.pos.addScaledVector(s.vel, dt);
      if (s.pos.y < 0.03) {
        s.pos.y = 0.03;
        s.vel.y = Math.abs(s.vel.y) * 0.42;
        s.vel.x *= 0.72;
      }

      const fade = 1.0 - s.life / s.maxLife;
      const tailScale = 0.035;
      this.sparkPositions[idx + 0] = s.pos.x;
      this.sparkPositions[idx + 1] = s.pos.y;
      this.sparkPositions[idx + 2] = s.pos.z;
      this.sparkPositions[idx + 3] = s.pos.x - s.vel.x * tailScale;
      this.sparkPositions[idx + 4] = s.pos.y - s.vel.y * tailScale;
      this.sparkPositions[idx + 5] = s.pos.z - s.vel.z * tailScale;

      // High-intensity HDR spark colors (electric cyan-white + hot amber sparks)
      const r = s.warm ? 2.6 * fade : 1.1 * fade;
      const g = s.warm ? 1.85 * fade : 2.7 * fade;
      const b = s.warm ? 0.55 * fade : 3.0 * fade;
      this.sparkColors[idx + 0] = r;
      this.sparkColors[idx + 1] = g;
      this.sparkColors[idx + 2] = b;
      this.sparkColors[idx + 3] = r * 0.25;
      this.sparkColors[idx + 4] = g * 0.25;
      this.sparkColors[idx + 5] = b * 0.25;
    }
    this.sparkGeo.attributes.position.needsUpdate = true;
    this.sparkGeo.attributes.color.needsUpdate = true;
  }
}
