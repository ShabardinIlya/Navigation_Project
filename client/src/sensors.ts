/**
 * Sensor access.
 *
 * `imujs` is used for iOS permission negotiation (DeviceMotionEvent.requestPermission).
 * Its 1.0.0 normalisation layer converts values to strings and wraps the gyro
 * `alpha` channel into 0..360 degrees, which destroys the sign of the yaw rate
 * and makes it unusable for PDR. We therefore subscribe to the raw
 * `devicemotion` event ourselves and normalise explicitly.
 *
 * Final convention sent to the server (body frame):
 *   X = device X (screen right),      m/s^2
 *   Y = device Y (top of the phone),  m/s^2
 *   Z = device Z (out of the screen), m/s^2
 *   gx, gy, gz = rotation rate about those axes, rad/s
 * At rest the phone lies flat with the screen up, so Z is "up", Y is the
 * initial facing direction (treated as north, X = east). The server derives
 * the gravity direction, so other phone positions are tolerated, but yaw is
 * relative: there is no magnetometer on iOS Safari.
 */

import IMU from 'imujs';
import type { IMUSample } from './types';

const DEG_TO_RAD = Math.PI / 180;
const MAX_RATE_HZ = 100;
const BATCH_INTERVAL_MS = 100;

type SampleCallback = (samples: IMUSample[]) => void;

export class SensorStream {
  private imu = new IMU();
  private permissionGranted = false;
  private samples: IMUSample[] = [];
  private timer: number | null = null;
  private lastSampleAt = 0;
  private handler: ((event: DeviceMotionEvent) => void) | null = null;

  /** Must be called from a user gesture (iOS requirement). */
  async requestPermission(): Promise<void> {
    if (this.permissionGranted) return;
    try {
      await this.imu.init();
      this.permissionGranted = true;
    } catch (error) {
      const message = typeof error === 'string' ? error : (error as Error)?.message;
      throw new Error(message || 'Не удалось получить доступ к датчикам движения.');
    }
  }

  start(onBatch: SampleCallback): void {
    if (!this.permissionGranted) {
      throw new Error('Сначала нужно разрешение на датчики движения.');
    }
    this.stop();

    this.handler = (event: DeviceMotionEvent) => {
      const now = Date.now();
      // Hard 100 Hz ceiling: ignore anything faster.
      if (now - this.lastSampleAt < 1000 / MAX_RATE_HZ) return;

      const accel = event.accelerationIncludingGravity;
      const rotation = event.rotationRate;
      if (!accel) return;

      this.lastSampleAt = now;
      this.samples.push({
        t: now,
        ax: accel.x ?? 0,
        ay: accel.y ?? 0,
        az: accel.z ?? 0,
        // DeviceMotion rotationRate is in deg/s. alpha = Z, beta = X, gamma = Y.
        gx: (rotation?.beta ?? 0) * DEG_TO_RAD,
        gy: (rotation?.gamma ?? 0) * DEG_TO_RAD,
        gz: (rotation?.alpha ?? 0) * DEG_TO_RAD,
      });
    };

    window.addEventListener('devicemotion', this.handler);
    this.timer = window.setInterval(() => {
      if (this.samples.length === 0) return;
      const batch = this.samples;
      this.samples = [];
      onBatch(batch);
    }, BATCH_INTERVAL_MS);
  }

  stop(): void {
    if (this.handler) {
      window.removeEventListener('devicemotion', this.handler);
      this.handler = null;
    }
    if (this.timer !== null) {
      window.clearInterval(this.timer);
      this.timer = null;
    }
    this.samples = [];
    this.lastSampleAt = 0;
  }
}
