import { useCallback, useEffect, useRef, useState, type ReactElement } from 'react';

import { getStartPosition } from './geolocation';
import { TrackMap } from './map';
import { SensorStream } from './sensors';
import type { Anchor, MapMode, Phase, PositionMessage } from './types';
import { PDRSocket } from './websocket';

interface Hud {
  x: number;
  y: number;
  steps: number;
  headingDeg: number;
  stepLength: number;
}

function headingDegrees(heading: number): number {
  const deg = (heading * 180) / Math.PI;
  return ((deg % 360) + 360) % 360;
}

function trackingStatus(mode: MapMode): string {
  return mode === 'local' ? 'Рисование траектории (без GPS)' : 'Запись траектории';
}

function idleStatus(mode: MapMode): string {
  return mode === 'local' ? 'Без GPS: можно рисовать траекторию' : 'Готов к старту';
}

export function App(): ReactElement {
  const [phase, setPhase] = useState<Phase>('idle');
  const [status, setStatus] = useState('Готов к старту');
  const [error, setError] = useState<string | null>(null);
  const [hud, setHud] = useState<Hud | null>(null);
  const [needsPermission, setNeedsPermission] = useState(false);
  const [mode, setMode] = useState<MapMode>('gps');

  const mapRef = useRef<TrackMap | null>(null);
  const socketRef = useRef<PDRSocket | null>(null);
  const sensorsRef = useRef<SensorStream | null>(null);
  const anchorRef = useRef<Anchor | null>(null);
  const pendingAnchor = useRef<Anchor | null>(null);
  const pendingMode = useRef<MapMode>('gps');

  const sensors = (): SensorStream => {
    if (!sensorsRef.current) sensorsRef.current = new SensorStream();
    return sensorsRef.current;
  };

  const onPosition = useCallback((position: PositionMessage) => {
    mapRef.current?.addPosition(position);
    setHud({
      x: position.x,
      y: position.y,
      steps: position.steps,
      headingDeg: headingDegrees(position.heading),
      stepLength: position.step_length,
    });
  }, []);

  useEffect(() => {
    return () => {
      sensorsRef.current?.stop();
      socketRef.current?.close();
    };
  }, []);

  const fail = (message: unknown): void => {
    const text = message instanceof Error ? message.message : String(message);
    setError(text);
    setStatus('Ошибка');
    setPhase('error');
  };

  const run = async (anchor: Anchor, selectedMode: MapMode): Promise<void> => {
    setPhase('connecting');
    setStatus('Подключаемся к серверу…');
    socketRef.current?.close();
    socketRef.current = null;
    mapRef.current?.destroy();
    mapRef.current = new TrackMap('map', selectedMode);
    mapRef.current.init(anchor);

    const socket = new PDRSocket({
      onPosition,
      onError: (message) => setError(`${message.code}: ${message.message}`),
      onStatus: (text) => setStatus(text),
    });
    socketRef.current = socket;
    const sessionId = crypto.randomUUID();
    try {
      await socket.connect(sessionId, anchor);
    } catch (cause) {
      fail(cause);
      return;
    }

    sensors().start((batch) => socket.sendBatch(batch));
    setPhase('tracking');
    setStatus(trackingStatus(selectedMode));
  };

  const begin = async (anchor: Anchor, selectedMode: MapMode): Promise<void> => {
    pendingMode.current = selectedMode;
    setPhase('permission');
    setStatus('Запрашиваем доступ к датчикам движения…');
    try {
      await sensors().requestPermission();
    } catch (cause) {
      pendingAnchor.current = anchor;
      setNeedsPermission(true);
      setError(cause instanceof Error ? cause.message : String(cause));
      setStatus('Требуется разрешение на датчики');
      return;
    }
    setNeedsPermission(false);
    await run(anchor, selectedMode);
  };

  const handleStart = async (): Promise<void> => {
    setError(null);
    if (phase === 'stopped' && anchorRef.current && socketRef.current) {
      socketRef.current.sendControl('start');
      sensors().start((batch) => socketRef.current?.sendBatch(batch));
      setPhase('tracking');
      setStatus(trackingStatus(mode));
      return;
    }

    if (mode === 'local') {
      // No GPS at all: use a virtual origin. The map renders X/Y in metres.
      const anchor: Anchor = { lat: 0, lon: 0, alt: 0 };
      anchorRef.current = anchor;
      await begin(anchor, 'local');
      return;
    }

    setPhase('locating');
    setStatus('Определяем GPS-старт…');
    let anchor: Anchor;
    try {
      anchor = await getStartPosition();
    } catch (cause) {
      fail(cause);
      return;
    }
    anchorRef.current = anchor;
    await begin(anchor, 'gps');
  };

  const handlePermission = async (): Promise<void> => {
    const anchor = pendingAnchor.current;
    if (!anchor) return;
    setError(null);
    try {
      await sensors().requestPermission();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
      return;
    }
    setNeedsPermission(false);
    anchorRef.current = anchor;
    await run(anchor, pendingMode.current);
  };

  const handleStop = (): void => {
    sensors().stop();
    socketRef.current?.sendControl('stop');
    setPhase('stopped');
    setStatus('Остановлено');
  };

  const handleReset = (): void => {
    sensors().stop();
    socketRef.current?.close(true);
    socketRef.current = null;
    mapRef.current?.reset();
    anchorRef.current = null;
    pendingAnchor.current = null;
    setHud(null);
    setError(null);
    setNeedsPermission(false);
    setPhase('idle');
    setStatus(idleStatus(mode));
  };

  const handleModeChange = (next: MapMode): void => {
    if (next === mode) return;
    setMode(next);
    mapRef.current?.destroy();
    mapRef.current = null;
    setHud(null);
    setError(null);
    if (phase === 'idle' || phase === 'error') {
      setPhase('idle');
      setStatus(idleStatus(next));
    }
  };

  const busy = phase === 'locating' || phase === 'permission' || phase === 'connecting';
  const isTracking = phase === 'tracking';
  const canStart = !busy && !isTracking;
  const canSwitchMode = !busy && !isTracking && phase !== 'stopped';
  const startLabel = phase === 'stopped' ? 'Продолжить' : 'Старт';

  return (
    <div className="app">
      <div id="map" className="map" />

      <div className="hud">
        <div className="hud-row">
          <span className="hud-label">X (восток)</span>
          <span className="hud-value">{hud ? `${hud.x.toFixed(1)} м` : '—'}</span>
        </div>
        <div className="hud-row">
          <span className="hud-label">Y (север)</span>
          <span className="hud-value">{hud ? `${hud.y.toFixed(1)} м` : '—'}</span>
        </div>
        <div className="hud-row">
          <span className="hud-label">Шаги</span>
          <span className="hud-value">{hud ? hud.steps : '—'}</span>
        </div>
        <div className="hud-row">
          <span className="hud-label">Курс</span>
          <span className="hud-value">{hud ? `${hud.headingDeg.toFixed(0)}°` : '—'}</span>
        </div>
        <div className="hud-row">
          <span className="hud-label">Длина шага</span>
          <span className="hud-value">{hud ? `${hud.stepLength.toFixed(2)} м` : '—'}</span>
        </div>
      </div>

      <div className="mode-switch" role="group" aria-label="Режим старта">
        <button
          type="button"
          className={`mode-btn ${mode === 'gps' ? 'active' : ''}`}
          onClick={() => handleModeChange('gps')}
          disabled={!canSwitchMode}
        >
          GPS
        </button>
        <button
          type="button"
          className={`mode-btn ${mode === 'local' ? 'active' : ''}`}
          onClick={() => handleModeChange('local')}
          disabled={!canSwitchMode}
        >
          Без GPS
        </button>
      </div>

      <div className="status-panel">
        <div className="status-line">{status}</div>
        {error && <div className="status-error">{error}</div>}
        {needsPermission && (
          <button className="btn btn-permission" onClick={handlePermission}>
            Разрешить датчики
          </button>
        )}
      </div>

      <div className="controls">
        <button className="btn btn-primary" onClick={handleStart} disabled={!canStart}>
          {startLabel}
        </button>
        <button className="btn" onClick={handleStop} disabled={!isTracking}>
          Стоп
        </button>
        <button className="btn" onClick={handleReset} disabled={phase === 'idle'}>
          Сброс
        </button>
        <button className="btn" onClick={() => mapRef.current?.center()} disabled={phase === 'idle'}>
          Центр
        </button>
      </div>
    </div>
  );
}
