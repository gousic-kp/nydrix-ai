import '@testing-library/jest-dom';

// Canvas mock for jsdom
HTMLCanvasElement.prototype.getContext = (() => ({
  clearRect: () => {},
  createRadialGradient: () => ({ addColorStop: () => {} }),
  fillRect: () => {},
  beginPath: () => {},
  moveTo: () => {},
  lineTo: () => {},
  stroke: () => {},
  arc: () => {},
  fill: () => {},
  strokeRect: () => {},
  drawImage: () => {},
})) as any;
