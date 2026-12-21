import * as THREE from 'three';
import { CalibLightDir, ViewMode } from '../types';

/**
 * Native-resolution 2D <canvas> overlay (R13):
 * Completely immune to 3D DoF, volumetric fog, and low-res 360p pixelation.
 * Renders world-projected overhead parry/threat warning `!`, clean frameless diegetic accents,
 * and diagnostic view labels for Modes 2, 3, and 4.
 */
export class HudOverlay {
  private readonly canvas: HTMLCanvasElement;
  private readonly ctx: CanvasRenderingContext2D;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d')!;
  }

  public resize(width: number, height: number, dpr: number): void {
    this.canvas.width = Math.max(1, Math.round(width * dpr));
    this.canvas.height = Math.max(1, Math.round(height * dpr));
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  public render(opts: {
    width: number;
    height: number;
    mode: ViewMode;
    calibLight: CalibLightDir;
    heroFacing: 1 | -1;
    showAlert: boolean;
    alertWorldPos: THREE.Vector3;
    camera: THREE.PerspectiveCamera;
    vfxTime: number;
    assetSource: string;
  }): void {
    const { ctx } = this;
    const { width, height, mode, calibLight, heroFacing, showAlert, alertWorldPos, camera, vfxTime } = opts;

    ctx.clearRect(0, 0, width, height);

    // 1. World-projected crisp overhead `!` parry / combat warning callout (R13: razor-sharp 2D vector)
    if (showAlert && (mode === 1 || mode === 4)) {
      const projected = alertWorldPos.clone().project(camera);
      if (projected.z < 1.0) {
        const sx = (projected.x * 0.5 + 0.5) * width;
        const sy = (-projected.y * 0.5 + 0.5) * height - Math.sin(vfxTime * 18) * 3;

        const pulse = 1.0 + Math.sin(vfxTime * 22) * 0.08;
        ctx.save();
        ctx.translate(sx, sy);
        ctx.scale(pulse, pulse);

        // Diamond warning silhouette (no ugly black CSS box — clean diegetic amber/crimson glow)
        ctx.shadowColor = 'rgba(255, 168, 54, 0.85)';
        ctx.shadowBlur = 12;
        ctx.beginPath();
        ctx.moveTo(0, -18);
        ctx.lineTo(15, 0);
        ctx.lineTo(0, 18);
        ctx.lineTo(-15, 0);
        ctx.closePath();
        ctx.fillStyle = 'rgba(24, 16, 14, 0.82)';
        ctx.fill();
        ctx.lineWidth = 2.2;
        ctx.strokeStyle = '#ffae3c';
        ctx.stroke();

        // Crisp `!` exclamation bar + dot
        ctx.shadowBlur = 0;
        ctx.fillStyle = '#fff5d6';
        ctx.fillRect(-2, -10, 4, 12);
        ctx.fillRect(-2, 5, 4, 4);
        ctx.restore();
      }
    }

    // 2. Mode 1: Ultra-minimal frameless diegetic telemetry cleanly nested inside top 5.5% cinema letterbox bar
    if (mode === 1) {
      const barH = Math.round(height * 0.055);
      const textY = Math.max(15, Math.round(barH * 0.48));
      ctx.save();
      ctx.font = '600 10px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.letterSpacing = '1.8px';
      ctx.fillStyle = 'rgba(198, 224, 240, 0.78)';
      ctx.fillText('SECTOR 09 // RAIN', 22, textY);

      // 4 minimal glowing cyan baton-charge pips aligned beside title inside letterbox
      const pipBaseX = 166;
      for (let i = 0; i < 4; i++) {
        ctx.fillStyle = i < 3 ? '#3cf0ec' : 'rgba(60, 240, 236, 0.28)';
        ctx.fillRect(pipBaseX + i * 14, textY - 7, 10, 3);
      }

      // Subtle right-aligned filmic aspect telemetry
      ctx.fillStyle = 'rgba(148, 178, 198, 0.45)';
      const rightLabel = 'ANAMORPHIC 2.35:1 // 48 TPM';
      const rw = ctx.measureText(rightLabel).width;
      ctx.fillText(rightLabel, width - rw - 22, textY);
      ctx.restore();
    }

    // 3. Mode 2: R1/R2 Lighting Calibration Chamber telemetry badge
    if (mode === 2) {
      ctx.save();
      ctx.font = '600 13px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.fillStyle = '#e4f4ff';
      const facingStr = heroFacing > 0 ? 'RIGHT (+1)' : 'LEFT (-1)';
      ctx.fillText(
        `MODE 2 // R1/R2 LIGHTING CALIBRATION   |   LIGHT: ${calibLight.toUpperCase()}   |   FACING: ${facingStr}`,
        22,
        30
      );
      ctx.font = '500 11px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.fillStyle = 'rgba(154, 206, 230, 0.78)';
      ctx.fillText(`ASSET: ${opts.assetSource.toUpperCase()}  |  OPENGL NORMAL + HORIZONTAL MIRROR N.R FLIP`, 22, 48);
      ctx.restore();
    }

    // 4. Mode 3: Three-Plane Readability Mask Legend
    if (mode === 3) {
      ctx.save();
      ctx.font = '600 12px ui-monospace, SFMono-Regular, Menlo, monospace';
      const items = [
        { label: 'FOREGROUND (z > +1.8)', col: '#d94a64' },
        { label: 'HERO QUAD (z = 0)', col: '#f7c948' },
        { label: 'PLAYABLE STREET (-2..+1.8)', col: '#2a7b76' },
        { label: 'BACKGROUND (z < -2)', col: '#1e3a5f' },
      ];
      let x = 22;
      for (const it of items) {
        ctx.fillStyle = it.col;
        ctx.fillRect(x, 18, 12, 12);
        ctx.fillStyle = '#eaf4ff';
        ctx.fillText(it.label, x + 18, 28);
        x += ctx.measureText(it.label).width + 38;
      }
      ctx.restore();
    }

    // 5. Mode 4: Split-Screen Comparison Divider & Labels (nested cleanly in top letterbox bar)
    if (mode === 4) {
      const midX = Math.round(width * 0.5);
      const barH = Math.round(height * 0.055);
      const labelY = Math.max(16, Math.round(barH * 0.62));
      ctx.save();
      ctx.strokeStyle = 'rgba(244, 162, 54, 0.92)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(midX, 0);
      ctx.lineTo(midX, height);
      ctx.stroke();

      ctx.font = '700 11px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.fillStyle = '#dce8f5';
      ctx.fillText('RAW UNLIT PIXEL ALBEDO', 22, labelY);

      const rightText = '3D PBR + VOLUMETRIC + ANAMORPHIC + WET + DoF + AgX';
      const rw = ctx.measureText(rightText).width;
      ctx.fillStyle = '#ffbe5c';
      ctx.fillText(rightText, width - rw - 22, labelY);
      ctx.restore();
    }
  }
}
