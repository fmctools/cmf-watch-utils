export function setupFrame({allowBuiltIn = true, baseURL = import.meta.url} = {}) {
  const frameColor = document.getElementById('frame-color');
  const frameCase = document.getElementById('case');
  const frameFile = document.getElementById('frame-file');
  const frameOverrides = new Map();
  let frameUrl;
  let frameImage;
  function loadFrame() {
    const color = frameColor.value;
    frameCase.dataset.color = color;
    if (frameUrl) URL.revokeObjectURL(frameUrl);
    frameImage = undefined;
    const file = frameOverrides.get(color);
    const label = frameFile.parentElement.querySelector('.file-name');
    label.textContent = file?.name || 'Select file';
    label.title = file?.name || '';
    frameFile.closest('.file-row').querySelector('.clear-file').hidden = !file;
    frameUrl = file ? URL.createObjectURL(file) : undefined;
    if (!allowBuiltIn && !frameUrl) {
      delete frameCase.dataset.frame;
      return;
    }
    const source = frameUrl;
    const image = new Image();
    image.onload = () => {
      if (frameColor.value !== color || frameUrl !== source) return;
      frameImage = image;
      frameCase.dataset.frame = color;
      frameCase.style.setProperty('--frame-image', `url("${image.src}")`);
    };
    image.onerror = () => {
      if (frameColor.value === color && frameUrl === source) delete frameCase.dataset.frame;
    };
    const format = frameColor.selectedOptions[0].dataset.format || 'png';
    image.src = source || new URL(`./frames/${color}.${format}`, baseURL).href;
  }
  frameColor.addEventListener('change', () => {
    frameFile.value = '';
    loadFrame();
  });
  return {
    load: loadFrame,
    get image() { return frameImage; },
    setFile(file) {
      if (file) frameOverrides.set(frameColor.value, file);
      else frameOverrides.delete(frameColor.value);
      loadFrame();
    },
  };
}
