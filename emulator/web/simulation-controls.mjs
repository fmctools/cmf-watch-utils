export function syncSliderFill(slider) {
  const min = Number(slider.min);
  const percent = ((slider.valueAsNumber - min) * 100) / (Number(slider.max) - min) + '%';
  slider.style.setProperty('--level', percent);
  return percent;
}

export function buildCylinder(element, radius, depth, facets, ridged) {
  const width = 2 * radius * Math.tan(Math.PI / facets) + 0.35;
  for (let index = 0; index < facets; index++) {
    const side = document.createElement('div');
    const angle = (index * 360) / facets;
    const light =
      17 + 21 * Math.max(0, Math.cos(((angle - 325) * Math.PI) / 180)) + (ridged && index % 2 === 0 ? 11 : 0);
    side.className = 'cylinder-side';
    side.style.width = `${width}px`;
    side.style.height = `${depth}px`;
    side.style.background = `linear-gradient(hsl(0 0% ${light + 9}%), hsl(0 0% ${light}%) 25% 75%, hsl(0 0% ${light - 5}%))`;
    side.style.transform = `translate(-50%, -50%) rotateZ(${angle}deg) translateY(-${radius}px) rotateX(90deg)`;
    element.append(side);
  }
}
