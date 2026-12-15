const FORMATS = {
  gif: { label: 'GIF', copy: 'Copy GIF link', note: '384 px, transparent. For chat messages and documents.' },
  mp4: { label: 'MP4', copy: 'Copy MP4 link', note: '512 px, off-white background. For slides, video and social posts.' },
  markdown: { label: 'GIF', copy: 'Copy Markdown', note: 'An image tag for GitHub issues, pull requests and READMEs.' },
};

const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const grid = document.querySelector('#stickers');
const preview = document.querySelector('#preview');
const copyButton = document.querySelector('#copy');
const download = document.querySelector('#download');
const status = document.querySelector('#status');

const vectors = {};

let selected;
let previewPlayer;
let statusTimer;

function selectedFormat() {
  return document.querySelector('[name=format]:checked').value;
}

function filePath() {
  const extension = selectedFormat() === 'mp4' ? 'mp4' : 'gif';
  return `${extension}/ferris-${selected.slug}.${extension}`;
}

function fileSize(bytes) {
  return bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB` : `${Math.round(bytes / 1e3)} KB`;
}

function announce(text) {
  status.textContent = text;
  clearTimeout(statusTimer);
  statusTimer = setTimeout(() => (status.textContent = ''), 3000);
}

function loadVector(slug) {
  vectors[slug] ??= fetch(`vector/${slug}.json`).then(response => {
    if (!response.ok) throw new Error(`Loading the ${slug} animation failed with status ${response.status}`);
    return response.json();
  });
  return vectors[slug];
}

function createPlayer(container, sticker, vector, autoplay) {
  const player = lottie.loadAnimation({
    container,
    renderer: 'svg',
    autoplay,
    // The player modifies its data, so each one needs a copy.
    animationData: structuredClone(vector),
    rendererSettings: { viewBoxSize: sticker.viewBox.join(' ') },
  });
  // Objects can jump between two frames. Interpolating would show them halfway.
  player.setSubframe(false);
  if (!autoplay) player.goToAndStop(sticker.stillFrame, true);
  return player;
}

async function showPreview(sticker) {
  const vector = await loadVector(sticker.slug);
  if (selected !== sticker) return;
  previewPlayer?.destroy();
  previewPlayer = createPlayer(preview, sticker, vector, !reducedMotion.matches);
}

async function showThumbnail(container, sticker) {
  createPlayer(container, sticker, await loadVector(sticker.slug), false);
}

function updateActions() {
  const format = selectedFormat();
  const { label, copy, note } = FORMATS[format];
  copyButton.textContent = copy;
  download.href = filePath();
  download.querySelector('span').textContent = `Download ${label}`;
  document.querySelector('#note').textContent = format === 'markdown' ? note : `${note} ${fileSize(selected.size[format])}.`;
}

function select(sticker) {
  if (sticker === selected) return;
  selected = sticker;
  document.querySelector('#name').textContent = sticker.name;
  preview.setAttribute('aria-label', `Ferris: ${sticker.name}`);
  for (const button of grid.children) {
    button.setAttribute('aria-pressed', button.dataset.slug === sticker.slug);
  }
  updateActions();
  showPreview(sticker);
}

function selectFromHash() {
  select(STICKERS.find(sticker => sticker.slug === location.hash.slice(1)) ?? STICKERS[0]);
}

function selectButton(button) {
  history.replaceState(null, '', `#${button.dataset.slug}`);
  selectFromHash();
}

grid.append(
  ...STICKERS.map(sticker => {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.slug = sticker.slug;
    const thumbnail = document.createElement('div');
    thumbnail.className = 'thumbnail';
    thumbnail.setAttribute('aria-hidden', 'true');
    button.append(thumbnail, sticker.name);
    showThumbnail(thumbnail, sticker);
    return button;
  }),
);

grid.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (button) selectButton(button);
});

grid.addEventListener('keydown', event => {
  const columns = getComputedStyle(grid).gridTemplateColumns.split(' ').length;
  const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns }[event.key];
  if (!step) return;
  event.preventDefault();
  const button = grid.children[[...grid.children].indexOf(document.activeElement) + step];
  if (button) {
    button.focus();
    selectButton(button);
  }
});

document.querySelector('.formats').addEventListener('change', updateActions);

copyButton.addEventListener('click', async () => {
  const url = new URL(filePath(), document.baseURI).href;
  const markdown = selectedFormat() === 'markdown';
  try {
    await navigator.clipboard.writeText(markdown ? `![Ferris: ${selected.name}](${url})` : url);
    announce(markdown ? 'Markdown copied' : 'Link copied');
  } catch {
    announce('Your browser blocked copying.');
  }
});

window.addEventListener('hashchange', selectFromHash);
selectFromHash();
