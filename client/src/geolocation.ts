import type { Anchor } from './types';

/**
 * One-shot high-accuracy GPS read. Called only from the "Start" click,
 * before any sensor permission request.
 */
export function getStartPosition(): Promise<Anchor> {
  return new Promise((resolve, reject) => {
    if (!('geolocation' in navigator)) {
      reject(new Error('Геолокация не поддерживается этим браузером.'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const { latitude, longitude, altitude } = position.coords;
        resolve({
          lat: latitude,
          lon: longitude,
          // Some devices/browsers never report altitude.
          alt: altitude ?? 0,
        });
      },
      (error) => {
        const messages: Record<number, string> = {
          1: 'Доступ к геолокации запрещён. Разрешите его в настройках браузера для этого сайта.',
          2: 'GPS-сигнал недоступен. Выйдите на открытое место и попробуйте снова.',
          3: 'Истекло время ожидания GPS (15 с). Попробуйте ещё раз.',
        };
        reject(new Error(messages[error.code] ?? `Ошибка геолокации: ${error.message}`));
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    );
  });
}
