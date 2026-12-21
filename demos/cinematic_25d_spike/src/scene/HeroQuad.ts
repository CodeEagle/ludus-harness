import * as THREE from 'three';
import { CalibLightDir, DynamicLight, HeroAnim, HeroLoadedAssets } from '../types';

export const MAX_DYNAMIC_LIGHTS = 8;

const HERO_VERTEX_SHADER = /* glsl */ `
  out vec2 vUv;
  out vec3 vWorldPos;

  void main() {
    vUv = uv;
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const HERO_FRAGMENT_SHADER = /* glsl */ `
  precision highp float;

  in vec2 vUv;
  in vec3 vWorldPos;

  uniform sampler2D uAlbedoMap;
  uniform sampler2D uNormalMap;
  uniform sampler2D uEmissionMap;

  uniform vec2 uCellScale;
  uniform vec2 uCellOffset;
  uniform float uFacing;        // +1.0 right, -1.0 left (R2)
  uniform float uNormalYDown;   // 0.0 = OpenGL, 1.0 = DirectX (R1)
  uniform float uFlash;         // 0..1 white hit/slash flash (R17)
  uniform float uHeroFillBoost; // hero minimum visibility guarantee (R4)
  uniform int uRenderPassMode;  // 0=lit, 1=rawUnlit, 2=planeMask, 3=calibration

  uniform vec3 uCamPos;
  uniform vec3 uAmbientSky;
  uniform vec3 uAmbientGround;

  uniform int uLightCount;
  uniform vec4 uLightPosRad[${MAX_DYNAMIC_LIGHTS}];     // xyz=pos, w=radius
  uniform vec4 uLightColInt[${MAX_DYNAMIC_LIGHTS}];     // rgb=color, w=intensity
  uniform vec4 uLightDirCone[${MAX_DYNAMIC_LIGHTS}];    // xyz=dir, w=outerCos
  uniform float uLightInnerCos[${MAX_DYNAMIC_LIGHTS}];

  // Isolated calibration light for Mode 2 (R1/R2 proof)
  uniform vec3 uCalibLightDir;

  out vec4 fragColor;

  void main() {
    // R2: Mirror local UV horizontally when facing left (-1)
    float localU = (uFacing < 0.0) ? (1.0 - vUv.x) : vUv.x;
    vec2 atlasUv = uCellOffset + vec2(localU, vUv.y) * uCellScale;

    vec4 albedoSample = texture(uAlbedoMap, atlasUv);

    // R6: Strict alpha cutout with depth write so DoF never blurs hero silhouette
    if (albedoSample.a < 0.5) {
      discard;
    }

    // Mode 3: Three-plane readability mask -> Hero = bright amber gold
    if (uRenderPassMode == 2) {
      fragColor = vec4(0.97, 0.79, 0.28, 1.0);
      return;
    }

    // sRGB -> linear for accurate lighting math (CanvasTexture with SRGBColorSpace decodes automatically in WebGL2 SRGB8_ALPHA8,
    // wait: in Three.js custom ShaderMaterial, texture() already decodes SRGBColorSpace textures to linear!)
    vec3 albedo = albedoSample.rgb;
    vec3 emission = texture(uEmissionMap, atlasUv).rgb;

    // Mode 4 Left: Raw unlit pixel albedo + base emission (before 3D lighting)
    if (uRenderPassMode == 1) {
      fragColor = vec4(albedo + emission * 0.75, 1.0);
      return;
    }

    // Decode multi-channel normal map
    vec3 nTex = texture(uNormalMap, atlasUv).rgb;
    // R2: When mirrored horizontally, invert normal X channel BEFORE [-1,1] decode
    if (uFacing < 0.0) {
      nTex.r = 1.0 - nTex.r;
    }
    // R1: Respect DirectX vs OpenGL normal Y convention from hero_atlas.json
    if (uNormalYDown > 0.5) {
      nTex.g = 1.0 - nTex.g;
    }
    vec3 N = normalize(nTex * 2.0 - 1.0);
    vec3 V = normalize(uCamPos - vWorldPos);

    // Mode 2: Isolated R1/R2 Lighting Calibration Chamber (pure directional Lambert, zero emission bias)
    if (uRenderPassMode == 3) {
      vec3 L = normalize(uCalibLightDir);
      float ndl = max(dot(N, L), 0.0);
      vec3 lit = albedo * (0.04 + ndl * 2.15);
      fragColor = vec4(lit, 1.0);
      return;
    }

    // Mode 1 / Mode 4 Right: Full Cinematic Multi-Light Chiaroscuro + Vivid Colored Grazing Fresnel Rim
    // Deep nocturnal petrol sky / wet-asphalt bounce ambient (preserves moody dark Noir coat!)
    float hemi = clamp(N.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 ambient = mix(uAmbientGround, uAmbientSky, hemi);

    vec3 diffuseAccum = vec3(0.0);
    vec3 rimAccum = vec3(0.0);
    float ndv = clamp(dot(N, V), 0.0, 1.0);
    // Sharp grazing Fresnel edge silhouette catch (fiery amber near bar, electric cyan near alley!)
    float fresnel = pow(1.0 - ndv, 2.05);
    float edgeMask = smoothstep(0.18, 0.88, fresnel);

    for (int i = 0; i < ${MAX_DYNAMIC_LIGHTS}; i++) {
      if (i >= uLightCount) break;
      vec3 lPos = uLightPosRad[i].xyz;
      float lRad = max(uLightPosRad[i].w, 0.1);
      vec3 lCol = uLightColInt[i].rgb;
      float lInt = uLightColInt[i].w;

      vec3 toL = lPos - vWorldPos;
      float dist = length(toL);
      vec3 L = toL / max(dist, 1e-4);

      // Smooth physically-inspired distance attenuation
      float dNorm = clamp(1.0 - dist / lRad, 0.0, 1.0);
      float atten = (dNorm * dNorm) / (1.0 + 0.16 * dist * dist);

      // Spotlight cone shaping if applicable
      float outerCos = uLightDirCone[i].w;
      if (outerCos > -0.95) {
        vec3 sDir = normalize(uLightDirCone[i].xyz);
        float cosAng = dot(-L, sDir);
        float spot = smoothstep(outerCos, max(outerCos + 0.02, uLightInnerCos[i]), cosAng);
        atten *= spot;
      }

      // Sculpted Chiaroscuro Wrapped Lambert (preserves rich dark trench coat shadows!)
      float wrap = 0.24;
      float ndl = clamp((dot(N, L) + wrap) / (1.0 + wrap), 0.0, 1.0);
      diffuseAccum += lCol * lInt * atten * ndl * 0.92;

      // Strong Grazing Rim Light catching both side & backlit cinema sources (bar window, alley cyan, headlights!)
      float sideBackCatch = clamp(dot(N.xy, normalize(L.xy + vec2(1e-4))) * 0.65 + 0.55, 0.0, 1.0);
      float backBoost = mix(1.0, 1.55, smoothstep(0.0, -0.75, L.z));
      rimAccum += lCol * lInt * atten * edgeMask * sideBackCatch * backBoost * 1.48;
    }

    // R4: Subtle directional Noir rim/key fill (never flattens dark coat into washed-out grey!)
    vec3 keyDir = normalize(vec3(0.32 * uFacing, 0.72, 0.62));
    float heroKey = clamp(dot(N, keyDir) * 0.5 + 0.5, 0.0, 1.0);
    vec3 heroFill = vec3(0.58, 0.74, 0.96) * (0.14 + 0.34 * heroKey) * uHeroFillBoost;

    vec3 litColor = albedo * (ambient + diffuseAccum + heroFill) + rimAccum * (0.68 + albedo * 0.65);

    // Self-illuminated narrow cyan optic visor, lapel pin & plasma blade (drives Anamorphic Flare & Bloom!)
    litColor += emission * 3.45;

    // R17: Independent flash uniform for slash/hit impact flash (preserves crisp sculpted form!)
    float f = clamp(uFlash, 0.0, 1.0);
    litColor = mix(litColor, litColor * 0.55 + vec3(0.95, 1.85, 2.35), f * 0.68);

    fragColor = vec4(litColor, 1.0);
  }
`;

// Directional soft contact + streetlamp-cast ground shadow shader for R5
const SHADOW_VERTEX_SHADER = /* glsl */ `
  out vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const SHADOW_FRAGMENT_SHADER = /* glsl */ `
  precision highp float;
  in vec2 vUv;
  uniform sampler2D uAlbedoMap;
  uniform vec2 uCellScale;
  uniform vec2 uCellOffset;
  uniform float uFacing;
  uniform float uOpacity;
  out vec4 fragColor;

  void main() {
    float localU = (uFacing < 0.0) ? (1.0 - vUv.x) : vUv.x;
    vec2 atlasUv = uCellOffset + vec2(localU, vUv.y) * uCellScale;
    float a = texture(uAlbedoMap, atlasUv).a;
    if (a < 0.45) discard;
    // Soft fade along length of cast shadow away from feet (vUv.y = 0 at feet, 1 at head)
    float fade = mix(1.0, 0.35, vUv.y);
    fragColor = vec4(0.03, 0.05, 0.08, uOpacity * fade);
  }
`;

export class HeroQuad {
  public readonly group: THREE.Group;
  public readonly mesh: THREE.Mesh;
  public readonly shadowMesh: THREE.Mesh;
  public readonly contactShadow: THREE.Mesh;
  public readonly material: THREE.ShaderMaterial;
  public readonly shadowMaterial: THREE.ShaderMaterial;
  public readonly assets: HeroLoadedAssets;

  public x = -1.2;
  public z = 0.0;
  public facing: 1 | -1 = 1;
  public anim: HeroAnim = 'idle';
  public animTime = 0;
  public animFrame = 0;
  public flash = 0;
  public showAlert = false;
  public alertTimer = 0;
  public quadWidth: number;
  public quadHeight: number;

  private lightPosRad: THREE.Vector4[] = [];
  private lightColInt: THREE.Vector4[] = [];
  private lightDirCone: THREE.Vector4[] = [];
  private lightInnerCos: number[] = [];

  constructor(assets: HeroLoadedAssets) {
    this.assets = assets;
    this.group = new THREE.Group();

    const aspect = assets.meta.frameWidth / assets.meta.frameHeight;
    this.quadHeight = assets.meta.worldHeightM;
    this.quadWidth = this.quadHeight * aspect;

    for (let i = 0; i < MAX_DYNAMIC_LIGHTS; i++) {
      this.lightPosRad.push(new THREE.Vector4(0, 0, 0, 1));
      this.lightColInt.push(new THREE.Vector4(0, 0, 0, 0));
      this.lightDirCone.push(new THREE.Vector4(0, -1, 0, -1));
      this.lightInnerCos.push(-1);
    }

    this.material = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: HERO_VERTEX_SHADER,
      fragmentShader: HERO_FRAGMENT_SHADER,
      side: THREE.DoubleSide,
      transparent: false,
      depthWrite: true,
      depthTest: true,
      uniforms: {
        uAlbedoMap: { value: assets.albedo },
        uNormalMap: { value: assets.normal },
        uEmissionMap: { value: assets.emission },
        uCellScale: { value: new THREE.Vector2(1 / assets.meta.cols, 1 / assets.meta.rows) },
        uCellOffset: { value: new THREE.Vector2(0, 1 - 1 / assets.meta.rows) },
        uFacing: { value: 1.0 },
        uNormalYDown: { value: assets.meta.normalConvention === 'directx' ? 1.0 : 0.0 },
        uFlash: { value: 0.0 },
        uHeroFillBoost: { value: 1.0 },
        uRenderPassMode: { value: 0 },
        uCamPos: { value: new THREE.Vector3(0, 2.2, 10.9) },
        uAmbientSky: { value: new THREE.Color('#1d3552').multiplyScalar(0.52) },
        uAmbientGround: { value: new THREE.Color('#2a201b').multiplyScalar(0.36) },
        uLightCount: { value: 0 },
        uLightPosRad: { value: this.lightPosRad },
        uLightColInt: { value: this.lightColInt },
        uLightDirCone: { value: this.lightDirCone },
        uLightInnerCos: { value: this.lightInnerCos },
        uCalibLightDir: { value: new THREE.Vector3(0, 1, 0.25).normalize() },
      },
    });

    const geo = new THREE.PlaneGeometry(this.quadWidth, this.quadHeight);
    // Plant boot soles dead-flush on y = 0 so feet kiss their mirror puddle reflections!
    geo.translate(0, this.quadHeight * 0.5 - 0.12, 0);
    this.mesh = new THREE.Mesh(geo, this.material);
    this.mesh.name = 'HeroQuad';
    this.group.add(this.mesh);

    // R5: Streetlamp-aligned shadow projection quad on wet asphalt
    this.shadowMaterial = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: SHADOW_VERTEX_SHADER,
      fragmentShader: SHADOW_FRAGMENT_SHADER,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      uniforms: {
        uAlbedoMap: { value: assets.albedo },
        uCellScale: { value: new THREE.Vector2(1 / assets.meta.cols, 1 / assets.meta.rows) },
        uCellOffset: { value: new THREE.Vector2(0, 1 - 1 / assets.meta.rows) },
        uFacing: { value: 1.0 },
        uOpacity: { value: 0.56 },
      },
    });
    const shadowGeo = new THREE.PlaneGeometry(this.quadWidth * 0.92, this.quadHeight * 0.85);
    shadowGeo.translate(0, this.quadHeight * 0.425, 0);
    this.shadowMesh = new THREE.Mesh(shadowGeo, this.shadowMaterial);
    this.shadowMesh.rotation.x = -Math.PI * 0.5;
    this.shadowMesh.position.y = 0.015;
    this.group.add(this.shadowMesh);

    // Subtle grounded contact shadow ellipse right under hero's boots
    const contactGeo = new THREE.CircleGeometry(0.46, 20);
    const contactMat = new THREE.MeshBasicMaterial({
      color: 0x05080e,
      transparent: true,
      opacity: 0.52,
      depthWrite: false,
    });
    this.contactShadow = new THREE.Mesh(contactGeo, contactMat);
    this.contactShadow.rotation.x = -Math.PI * 0.5;
    this.contactShadow.scale.set(1.15, 0.45, 1.0);
    this.contactShadow.position.y = 0.012;
    this.group.add(this.contactShadow);

    this.group.position.set(this.x, 0, this.z);
    this.updateFrameUVs();
  }

  public setAnimation(anim: HeroAnim, resetTime = false): void {
    if (this.anim !== anim || resetTime) {
      this.anim = anim;
      this.animTime = 0;
      this.animFrame = 0;
      this.updateFrameUVs();
    }
  }

  public setFrame(frameIndex: number): void {
    const clip = this.assets.meta.clips[this.anim];
    this.animFrame = ((frameIndex % clip.frameCount) + clip.frameCount) % clip.frameCount;
    this.animTime = this.animFrame / clip.fps;
    this.updateFrameUVs();
  }

  public update(simDt: number, vfxDt: number): void {
    const clip = this.assets.meta.clips[this.anim];
    if (simDt > 0) {
      this.animTime += simDt;
      const rawFrame = Math.floor(this.animTime * clip.fps);
      if (clip.loop) {
        this.animFrame = rawFrame % clip.frameCount;
      } else {
        if (rawFrame >= clip.frameCount) {
          this.anim = 'idle';
          this.animTime = 0;
          this.animFrame = 0;
        } else {
          this.animFrame = rawFrame;
        }
      }
    }

    // Flash & alert decay on vfxDt so VFX stays responsive even across hitstop
    if (this.flash > 0) {
      this.flash = Math.max(0, this.flash - vfxDt * 5.2);
    }
    if (this.alertTimer > 0) {
      this.alertTimer = Math.max(0, this.alertTimer - vfxDt);
      if (this.alertTimer === 0) {
        this.showAlert = false;
      }
    }

    this.group.position.set(this.x, 0, this.z);
    this.material.uniforms.uFacing.value = this.facing;
    this.shadowMaterial.uniforms.uFacing.value = this.facing;
    this.material.uniforms.uFlash.value = this.flash;
    this.updateFrameUVs();
  }

  private updateFrameUVs(): void {
    const clip = this.assets.meta.clips[this.anim];
    const col = clip.startCol + (this.animFrame % clip.frameCount);
    const row = clip.row;
    const cols = this.assets.meta.cols;
    const rows = this.assets.meta.rows;

    // FlipY = true in Three.js textures: row 0 is at top of image (v = 1 - 1/rows)
    const uOff = col / cols;
    const vOff = 1.0 - (row + 1) / rows;
    this.material.uniforms.uCellOffset.value.set(uOff, vOff);
    this.shadowMaterial.uniforms.uCellOffset.value.set(uOff, vOff);
  }

  public syncLighting(
    lights: DynamicLight[],
    camPos: THREE.Vector3,
    heroFillBoost: number,
    calibDir: CalibLightDir
  ): void {
    const count = Math.min(lights.length, MAX_DYNAMIC_LIGHTS);
    this.material.uniforms.uLightCount.value = count;
    this.material.uniforms.uCamPos.value.copy(camPos);
    this.material.uniforms.uHeroFillBoost.value = heroFillBoost;

    // Pick strongest nearby overhead streetlight to orient the projected ground shadow (R5)
    let bestLamp: DynamicLight | null = null;
    let bestScore = -1;

    for (let i = 0; i < count; i++) {
      const l = lights[i];
      this.lightPosRad[i].set(l.position.x, l.position.y, l.position.z, l.radius);
      this.lightColInt[i].set(l.color.r, l.color.g, l.color.b, l.intensity);
      this.lightDirCone[i].set(l.direction.x, l.direction.y, l.direction.z, l.coneCos);
      this.lightInnerCos[i] = l.innerCos;

      if (l.position.y > 2.2) {
        const dx = l.position.x - this.x;
        const dz = l.position.z - this.z;
        const score = l.intensity / (1.0 + dx * dx + dz * dz);
        if (score > bestScore) {
          bestScore = score;
          bestLamp = l;
        }
      }
    }

    if (bestLamp) {
      // Cast shadow away from dominant streetlamp onto the wet asphalt
      const dx = this.x - bestLamp.position.x;
      const dz = this.z - bestLamp.position.z;
      const angle = Math.atan2(dx, dz);
      // Plane lies flat (rotation.x = -PI/2), rotate around world Y (which is local Z after X rotation)
      this.shadowMesh.rotation.set(-Math.PI * 0.5, 0, -angle);
      const horizDist = Math.hypot(dx, dz);
      const stretch = THREE.MathUtils.clamp(0.55 + (horizDist / Math.max(2.0, bestLamp.position.y)) * 0.65, 0.55, 1.45);
      this.shadowMesh.scale.set(0.95, stretch, 1.0);
    }

    // Update calibration light vector (Mode 2)
    const cVec = this.material.uniforms.uCalibLightDir.value as THREE.Vector3;
    if (calibDir === 'top') {
      cVec.set(0.0, 0.98, 0.20).normalize();
    } else if (calibDir === 'left') {
      cVec.set(-0.98, 0.0, 0.20).normalize();
    } else {
      cVec.set(0.98, 0.0, 0.20).normalize();
    }
  }

  public setPassMode(mode: 0 | 1 | 2 | 3): void {
    this.material.uniforms.uRenderPassMode.value = mode;
    const hideShadow = mode === 2 || mode === 3;
    this.shadowMesh.visible = !hideShadow;
    this.contactShadow.visible = !hideShadow;
  }

  public getWorldCenter(): THREE.Vector3 {
    return new THREE.Vector3(this.x, this.quadHeight * 0.48, this.z);
  }

  public getAlertAnchorWorld(): THREE.Vector3 {
    return new THREE.Vector3(this.x, this.quadHeight + 0.12, this.z);
  }
}
