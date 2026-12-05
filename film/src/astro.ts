// Solar position, low-precision algorithm after Meeus, Astronomical Algorithms (2nd ed.), ch. 22 & 25.
// Accuracy ~0.01° in longitude, ample for lighting a film. Dates are in the Julian calendar.

const rad = Math.PI / 180;

/** Julian Day for a Julian-calendar date at 0h UT (Meeus ch. 7, B = 0). */
export function julianDayJulianCalendar(year: number, month: number, day: number): number {
  let y = year, m = month;
  if (m <= 2) { y -= 1; m += 12; }
  return Math.floor(365.25 * (y + 4716)) + Math.floor(30.6001 * (m + 1)) + day - 1524.5;
}

export type SunPos = { altitude: number; azimuth: number }; // degrees; azimuth from north, clockwise

export function sunPosition(jd: number, latDeg: number, lonDeg: number): SunPos {
  const T = (jd - 2451545.0) / 36525;
  const L0 = (280.46646 + 36000.76983 * T + 0.0003032 * T * T) % 360;
  const M = 357.52911 + 35999.05029 * T - 0.0001537 * T * T;
  const C = (1.914602 - 0.004817 * T - 0.000014 * T * T) * Math.sin(M * rad)
    + (0.019993 - 0.000101 * T) * Math.sin(2 * M * rad) + 0.000289 * Math.sin(3 * M * rad);
  const trueLong = L0 + C;
  const omega = 125.04 - 1934.136 * T;
  const lambda = trueLong - 0.00569 - 0.00478 * Math.sin(omega * rad);
  const eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60;
  const eps = eps0 + 0.00256 * Math.cos(omega * rad);
  const ra = Math.atan2(Math.cos(eps * rad) * Math.sin(lambda * rad), Math.cos(lambda * rad));
  const dec = Math.asin(Math.sin(eps * rad) * Math.sin(lambda * rad));
  // Greenwich mean sidereal time (Meeus 12.4), degrees.
  const D = jd - 2451545.0;
  const gmst = (280.46061837 + 360.98564736629 * D + 0.000387933 * T * T - (T * T * T) / 38710000) % 360;
  const H = (gmst + lonDeg) * rad - ra;
  const lat = latDeg * rad;
  const alt = Math.asin(Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(H));
  const az = Math.atan2(-Math.sin(H), Math.tan(dec) * Math.cos(lat) - Math.sin(lat) * Math.cos(H));
  return { altitude: alt / rad, azimuth: ((az / rad) + 360) % 360 };
}

/** UT (hours) of sunrise (upper limb, refraction: altitude -0.833°) on the given day, found by bisection. */
export function sunriseUT(jd0: number, latDeg: number, lonDeg: number): number {
  const f = (h: number) => sunPosition(jd0 + h / 24, latDeg, lonDeg).altitude + 0.833;
  // Local solar noon is near 12 - lon/15 UT; sunrise lies in the six to eight hours before it.
  let a = 12 - lonDeg / 15 - 9, b = 12 - lonDeg / 15;
  for (let i = 0; i < 60; i++) {
    const m = (a + b) / 2;
    if (f(m) > 0) b = m; else a = m;
  }
  return (a + b) / 2;
}
