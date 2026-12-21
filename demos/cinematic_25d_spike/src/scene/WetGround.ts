import * as THREE from 'three';
import { createWetAsphaltTextures } from '../assets/ProceduralStreetTextures';
import { DynamicLight } from '../types';
import { MAX_DYNAMIC_LIGHTS } from './HeroQuad';

const WET_GROUND_VS = /* glsl */ `
  out vec2 vUv;
  out vec3 vWorldPos;

  void main() {
    vUv = uv;
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const WET_GROUND_FS = /* glsl */ `
  precision highp float;

  in vec2 vUv;
  in vec3 vWorldPos;

  uniform sampler2D uAlbedoMap;
  uniform sampler2D uNormalMap;
  uniform sampler2D uRoughnessMap;
  uniform sampler2D uReflectMap;

  uniform mat4 uReflectViewProj;
  uniform vec3 uCamPos;
  uniform float uTime;
  uniform float uWetness;
  uniform vec2 uHeroFootXZ;
  uniform float uHeroStepTime;
  uniform int uRenderPassMode; // 0=lit, 1=rawUnlit, 2=planeMask

  uniform int uLightCount;
  uniform vec4 uLightPosRad[${MAX_DYNAMIC_LIGHTS}];
  uniform vec4 uLightColInt[${MAX_DYNAMIC_LIGHTS}];
  uniform vec4 uLightDirCone[${MAX_DYNAMIC_LIGHTS}];
  uniform float uLightInnerCos[${MAX_DYNAMIC_LIGHTS}];

  out vec4 fragColor;

  vec2 hash22(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.xx + p3.yz) * p3.zy);
  }

  // Multi-layer procedural concentric raindrop ripples in world XZ space
  vec2 computeRainRipples(vec2 worldXZ, float t) {
    vec2 grad = vec2(0.0);
    for (int layer = 0; layer < 2; layer++) {
      float scale = (layer == 0) ? 1.65 : 2.85;
      float speed = (layer == 0) ? 1.55 : 2.25;
      vec2 p = worldXZ * scale + float(layer) * 17.3;
      vec2 cell = floor(p);
      vec2 f = fract(p);

      for (int oy = -1; oy <= 1; oy++) {
        for (int ox = -1; ox <= 1; ox++) {
          vec2 g = vec2(float(ox), float(oy));
          vec2 id = cell + g;
          vec2 rnd = hash22(id);
          vec2 center = g + 0.15 + 0.7 * rnd;
          vec2 diff = f - center;
          float d = length(diff);

          float life = fract(t * speed + rnd.x * 6.2831 + rnd.y * 3.17);
          float radius = life * 0.46;
          float fade = (1.0 - life) * (1.0 - life);
          float ring = sin((d - radius) * 34.0) * exp(-abs(d - radius) * 18.0) * fade;
          grad += (diff / max(d, 0.001)) * ring * 0.36;
        }
      }
    }

    // Hero footstep ripple ring on puddle
    float stepAge = uTime - uHeroStepTime;
    if (stepAge >= 0.0 && stepAge < 1.35) {
      vec2 diff = worldXZ - uHeroFootXZ;
      float d = length(diff);
      float rad = stepAge * 1.15;
      float fade = (1.0 - stepAge / 1.35);
      float ring = sin((d - rad) * 26.0) * exp(-abs(d - rad) * 9.0) * fade * fade;
      grad += (diff / max(d, 0.001)) * ring * 0.75;
    }

    return grad;
  }

  void main() {
    // Mode 3: Three-plane readability mask
    if (uRenderPassMode == 2) {
      if (vWorldPos.z > 1.8) {
        fragColor = vec4(0.85, 0.29, 0.39, 1.0); // Foreground
      } else if (vWorldPos.z < -2.0) {
        fragColor = vec4(0.12, 0.23, 0.37, 1.0); // Background
      } else {
        fragColor = vec4(0.16, 0.48, 0.46, 1.0); // Playable lane
      }
      return;
    }

    // World-space tiling so main street & deep backlit side alley share consistent 48-TPM asphalt texel density!
    vec2 tiledUv = vec2(vWorldPos.x * 0.175 + 2.0, vWorldPos.z * 0.195 + 1.5);
    vec3 albedo = texture(uAlbedoMap, tiledUv).rgb;

    // Mode 4 Left: Raw unlit pixel asphalt albedo
    if (uRenderPassMode == 1) {
      fragColor = vec4(albedo, 1.0);
      return;
    }

    vec3 roughSample = texture(uRoughnessMap, tiledUv).rgb;
    float baseRough = roughSample.r;
    float puddleMask = clamp(roughSample.g * uWetness * 1.12, 0.0, 1.0);
    // Crisp wet/dry boundary: 0.80 rough wet asphalt vs 0.05 glassy mirror puddles
    float puddleSharp = smoothstep(0.28, 0.68, puddleMask);
    float roughness = mix(baseRough, 0.05, puddleSharp);

    // Smooth oily wet asphalt normal (zero salt-and-pepper single-pixel specular speckle!)
    vec3 nTex = texture(uNormalMap, tiledUv).rgb * 2.0 - 1.0;
    vec3 asphaltN = normalize(vec3(nTex.x * 0.22, 1.0, nTex.y * 0.22));

    // Dynamic raindrop concentric ripples inside mirror puddles
    vec2 rippleGrad = computeRainRipples(vWorldPos.xz, uTime) * (0.10 + 0.90 * puddleSharp);
    vec3 waterN = normalize(vec3(rippleGrad.x * 0.24, 1.0, rippleGrad.y * 0.24));
    vec3 N = normalize(mix(asphaltN, waterN, puddleSharp));

    vec3 V = normalize(uCamPos - vWorldPos);
    float ndv = max(dot(N, V), 0.001);

    // Deep chiaroscuro petrol-obsidian ambient base (so warm/cyan/crimson pools pop dramatically!)
    vec3 diffAccum = vec3(0.022, 0.038, 0.062);
    vec3 specAccum = vec3(0.0);
    float specPow = mix(16.0, 96.0, 1.0 - roughness);

    for (int i = 0; i < ${MAX_DYNAMIC_LIGHTS}; i++) {
      if (i >= uLightCount) break;
      vec3 lPos = uLightPosRad[i].xyz;
      float lRad = max(uLightPosRad[i].w, 0.1);
      vec3 lCol = uLightColInt[i].rgb;
      float lInt = uLightColInt[i].w;

      vec3 toL = lPos - vWorldPos;
      float dist = length(toL);
      vec3 L = toL / max(dist, 1e-4);

      float dNorm = clamp(1.0 - dist / lRad, 0.0, 1.0);
      float atten = (dNorm * dNorm) / (1.0 + 0.14 * dist * dist);

      float outerCos = uLightDirCone[i].w;
      if (outerCos > -0.95) {
        vec3 sDir = normalize(uLightDirCone[i].xyz);
        float cosAng = dot(-L, sDir);
        float spot = smoothstep(outerCos, max(outerCos + 0.02, uLightInnerCos[i]), cosAng);
        atten *= spot;
      }

      float ndl = max(dot(N, L), 0.0);
      diffAccum += lCol * lInt * atten * ndl * 0.78;

      // Anisotropic-flavored wet tarmac glints + crisp puddle specular
      vec3 H = normalize(L + V);
      float spec = pow(max(dot(N, H), 0.0), specPow);
      float specStrength = mix(0.28, 1.25, puddleSharp);
      specAccum += lCol * lInt * atten * spec * specStrength;
    }

    // Exact planar mirror reflection lookup (R11: zero SSR edge cutoff!)
    vec4 reflClip = uReflectViewProj * vec4(vWorldPos, 1.0);
    vec2 reflUv = (reflClip.xy / max(reflClip.w, 0.0001)) * 0.5 + 0.5;

    // Sharp mirror reflection inside organic puddles (perturbed softly by raindrop ripples)
    vec2 puddlePerturb = waterN.xz * 0.012;
    vec2 sharpUv = clamp(reflUv + puddlePerturb, vec2(0.002), vec2(0.998));
    vec3 reflSharp = texture(uReflectMap, sharpUv).rgb;

    // Signature The Last Night VERTICAL ANISOTROPIC NEON STREAK REFLECTION on damp rough asphalt!
    // Smooth 7-tap vertical drag along screen Y creates velvety wet-road neon color smears!
    vec2 roughPerturb = vec2(asphaltN.x * 0.008, asphaltN.z * 0.024);
    vec2 baseRoughUv = clamp(reflUv + roughPerturb, vec2(0.002), vec2(0.998));
    vec3 reflStreak = vec3(0.0);
    float streakWeights[7];
    streakWeights[0] = 0.09;
    streakWeights[1] = 0.13;
    streakWeights[2] = 0.17;
    streakWeights[3] = 0.22;
    streakWeights[4] = 0.17;
    streakWeights[5] = 0.13;
    streakWeights[6] = 0.09;
    for (int k = -3; k <= 3; k++) {
      vec2 tapUv = clamp(
        baseRoughUv + vec2(0.0, float(k) * 0.0165),
        vec2(0.002),
        vec2(0.998)
      );
      reflStreak += texture(uReflectMap, tapUv).rgb * streakWeights[k + 3];
    }
    reflStreak *= 1.08;

    vec3 reflColor = mix(reflStreak, reflSharp, puddleSharp);

    // Schlick Fresnel: rough damp asphalt catches colorful vertical streaks at grazing angles,
    // while glassy organic puddles act as crisp dark-water mirrors!
    float f0 = mix(0.09, 0.28, puddleSharp);
    float fresnel = f0 + (1.0 - f0) * pow(1.0 - ndv, 2.8);
    float reflFactor = clamp(fresnel * mix(0.58, 1.28, puddleSharp) * uWetness, 0.0, 0.90);

    vec3 baseLit = albedo * diffAccum + specAccum;
    vec3 finalCol = mix(baseLit, reflColor * mix(0.86, 0.98, puddleSharp) + specAccum * 0.58, reflFactor);

    // Subtle atmospheric indigo depth falloff deep inside the backlit side-alley (z < -4.0)
    float alleyFade = smoothstep(-3.2, -13.5, vWorldPos.z);
    finalCol = mix(finalCol, vec3(0.032, 0.075, 0.115), alleyFade * 0.58);

    fragColor = vec4(finalCol, 1.0);
  }
`;

export class WetGround {
  public readonly mesh: THREE.Mesh;
  public readonly material: THREE.ShaderMaterial;

  private lightPosRad: THREE.Vector4[] = [];
  private lightColInt: THREE.Vector4[] = [];
  private lightDirCone: THREE.Vector4[] = [];
  private lightInnerCos: number[] = [];

  constructor(reflectTexture: THREE.Texture) {
    const tex = createWetAsphaltTextures();

    for (let i = 0; i < MAX_DYNAMIC_LIGHTS; i++) {
      this.lightPosRad.push(new THREE.Vector4(0, 0, 0, 1));
      this.lightColInt.push(new THREE.Vector4(0, 0, 0, 0));
      this.lightDirCone.push(new THREE.Vector4(0, -1, 0, -1));
      this.lightInnerCos.push(-1);
    }

    this.material = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: WET_GROUND_VS,
      fragmentShader: WET_GROUND_FS,
      uniforms: {
        uAlbedoMap: { value: tex.albedo },
        uNormalMap: { value: tex.normal },
        uRoughnessMap: { value: tex.roughness },
        uReflectMap: { value: reflectTexture },
        uReflectViewProj: { value: new THREE.Matrix4() },
        uCamPos: { value: new THREE.Vector3(0, 2.2, 10.9) },
        uTime: { value: 0 },
        uWetness: { value: 1.0 },
        uHeroFootXZ: { value: new THREE.Vector2(0, 0) },
        uHeroStepTime: { value: -10.0 },
        uRenderPassMode: { value: 0 },
        uLightCount: { value: 0 },
        uLightPosRad: { value: this.lightPosRad },
        uLightColInt: { value: this.lightColInt },
        uLightDirCone: { value: this.lightDirCone },
        uLightInnerCos: { value: this.lightInnerCos },
      },
    });

    // 36m wide x 17.5m deep street + deep side-alley wet floor (z = -12.5 .. +5.0)
    const geo = new THREE.PlaneGeometry(36, 17.5, 1, 1);
    geo.rotateX(-Math.PI * 0.5);
    this.mesh = new THREE.Mesh(geo, this.material);
    this.mesh.position.set(0, 0, -3.75);
    this.mesh.name = 'WetAsphaltGround';
  }

  public triggerHeroStep(x: number, z: number, vfxTime: number): void {
    (this.material.uniforms.uHeroFootXZ.value as THREE.Vector2).set(x, z);
    this.material.uniforms.uHeroStepTime.value = vfxTime;
  }

  public sync(
    vfxTime: number,
    wetness: number,
    camPos: THREE.Vector3,
    reflectViewProj: THREE.Matrix4,
    lights: DynamicLight[]
  ): void {
    this.material.uniforms.uTime.value = vfxTime;
    this.material.uniforms.uWetness.value = wetness;
    this.material.uniforms.uCamPos.value.copy(camPos);
    (this.material.uniforms.uReflectViewProj.value as THREE.Matrix4).copy(reflectViewProj);

    const count = Math.min(lights.length, MAX_DYNAMIC_LIGHTS);
    this.material.uniforms.uLightCount.value = count;
    for (let i = 0; i < count; i++) {
      const l = lights[i];
      this.lightPosRad[i].set(l.position.x, l.position.y, l.position.z, l.radius);
      this.lightColInt[i].set(l.color.r, l.color.g, l.color.b, l.intensity);
      this.lightDirCone[i].set(l.direction.x, l.direction.y, l.direction.z, l.coneCos);
      this.lightInnerCos[i] = l.innerCos;
    }
  }

  public setPassMode(mode: 0 | 1 | 2): void {
    this.material.uniforms.uRenderPassMode.value = mode;
  }
}
