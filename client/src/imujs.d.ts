declare module 'imujs' {
  export default class IMU {
    constructor();
    init(): Promise<string>;
    listen(callback: (data: unknown) => void): void;
    removeListeners(): void;
  }
}
