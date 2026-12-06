export interface Anchor {
  lat: number;
  lon: number;
  alt: number;
}

export interface IMUSample {
  t: number;
  ax: number;
  ay: number;
  az: number;
  gx: number;
  gy: number;
  gz: number;
}

export interface PositionMessage {
  type: 'position';
  x: number;
  y: number;
  lat: number;
  lon: number;
  heading: number;
  steps: number;
  step_length: number;
}

export interface ErrorMessage {
  type: 'error';
  code: string;
  message: string;
}

export type ServerMessage = PositionMessage | ErrorMessage;

export type MapMode = 'gps' | 'local';

export type Phase = 'idle' | 'locating' | 'permission' | 'connecting' | 'tracking' | 'stopped' | 'error';
