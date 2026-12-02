// A cava spectrum along the bottom of the page. Real levels come from the local
// cava bridge (brave/cava-bridge.py); without it the bars idle on a synthetic wave.
export function mountCava(canvas) {
  const context = canvas.getContext('2d');
  if (!context) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const bars = Array.from({length: 160}, (_, i) => ({ level: 0, peak: 0, seed: i * 1.7 }));
  let width = 1, height = 1, time = 0, previous = 0, last = 0, frame = 0, accent, foreground;

  let live = null, liveAt = 0, source = null;
  function listen() {
    try {
      source = new EventSource('http://127.0.0.1:47831/');
      source.onmessage = event => {
        live = event.data.split(';').map(value => Math.min(1, Math.max(0, Number(value) / 1000 || 0)));
        liveAt = performance.now();
      };
    } catch { source = null; }
  }
  listen();

  function colors() {
    const style = getComputedStyle(document.documentElement);
    accent = style.getPropertyValue('--accent').trim();
    foreground = style.getPropertyValue('--fg').trim();
  }
  colors();
  document.addEventListener('voluta-palette-change', colors);

  function resize() {
    width = canvas.clientWidth || 400;
    height = canvas.clientHeight || 260;
    const scale = Math.min(devicePixelRatio || 1, 1.5);
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    context.setTransform(scale, 0, 0, scale, 0, 0);
  }
  resize();
  new ResizeObserver(resize).observe(canvas);

  function tick(now) {
    frame = 0;
    if (document.hidden || reduced.matches) return;
    frame = requestAnimationFrame(tick);
    if (now - last < 1000 / 30) return;
    const delta = previous ? Math.min((now - previous) / 1000, .06) : 0;
    previous = last = now;
    time += delta;
    const count = Math.max(24, Math.min(bars.length, Math.floor(width / 16)));
    const slot = width / count, gap = Math.max(3, slot * .25), zone = height - 4;
    const pulse = .55 + .45 * Math.sin(time * 1.6) * Math.sin(time * .37);
    const gradient = context.createLinearGradient(0, height, 0, 0);
    gradient.addColorStop(0, accent);
    gradient.addColorStop(1, foreground);
    context.clearRect(0, 0, width, height);
    const fresh = live && now - liveAt < 1500;
    for (let i = 0; i < count; i++) {
      const bar = bars[i], t = i / count;
      const wave = Math.sin(time * 3.1 + bar.seed) * Math.sin(time * 1.3 + i * .35) * .5 + .5;
      const sample = fresh ? live[Math.min(live.length - 1, Math.floor(t * live.length))] : 0;
      const target = fresh ? Math.max(.02, Math.min(1, Math.pow(sample, .6) * 1.1)) : Math.max(.02, .02 * wave);
      bar.level += (target - bar.level) * (target > bar.level ? .35 : .12);
      bar.peak = Math.max(bar.peak - .012, bar.level);
      const h = bar.level * zone, x = i * slot + gap / 2, w = slot - gap;
      context.globalAlpha = .55;
      context.fillStyle = gradient;
      context.fillRect(x, height - h, w, h);
      context.globalAlpha = .9;
      context.fillStyle = foreground;
      context.fillRect(x, height - bar.peak * zone - 3, w, 1.5);
    }
    context.globalAlpha = 1;
  }
  function update() {
    cancelAnimationFrame(frame);
    frame = previous = last = 0;
    if (reduced.matches) context.clearRect(0, 0, width, height);
    else if (!document.hidden) frame = requestAnimationFrame(tick);
  }
  reduced.addEventListener('change', update);
  document.addEventListener('visibilitychange', update);
  update();
}
