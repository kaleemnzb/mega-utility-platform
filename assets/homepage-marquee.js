/* Responsive, keyboard-accessible utility carousel. No external requests. */
(() => {
  'use strict';
  const track = document.getElementById('toolMarquee');
  const toggle = document.getElementById('marqueeToggle');
  const previous = document.getElementById('marqueePrev');
  const next = document.getElementById('marqueeNext');
  if (!track || !toggle || !previous || !next) return;
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let paused = reduceMotion.matches;
  let hovered = false, focused = false, touching = false, visible = true;
  let raf = 0, lastTime = 0, position = track.scrollLeft, direction = 1;
  let manualUntil = 0;
  const maximum = () => Math.max(0, track.scrollWidth - track.clientWidth);
  const active = () => !paused && !hovered && !focused && !touching &&
    visible && !document.hidden && maximum() > 1;
  function stop() {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    lastTime = 0;
  }
  function schedule() {
    if (!active()) return stop();
    if (!raf) raf = requestAnimationFrame(tick);
  }
  function tick(now) {
    raf = 0;
    if (!active()) return stop();
    const dt = lastTime ? Math.min(now - lastTime, 50) : 0;
    lastTime = now;
    if (now < manualUntil) {
      position = track.scrollLeft;
    } else {
      const max = maximum();
      position += dt * 0.035 * direction;
      if (position >= max) { position = max; direction = -1; }
      if (position <= 0) { position = 0; direction = 1; }
      track.scrollLeft = position;
    }
    schedule();
  }
  function refresh() {
    toggle.textContent = paused ? 'Play' : 'Pause';
    toggle.setAttribute('aria-label', paused ? 'Play automatic tool scrolling' : 'Pause automatic tool scrolling');
    const scrollable = maximum() > 1;
    toggle.hidden = previous.hidden = next.hidden = !scrollable;
    position = track.scrollLeft;
    schedule();
  }
  function step(dir) {
    manualUntil = performance.now() + 1800;
    direction = dir;
    track.scrollBy({left: dir * Math.max(160, track.clientWidth * 0.65),
      behavior: reduceMotion.matches ? 'auto' : 'smooth'});
    schedule();
  }
  toggle.addEventListener('click', () => { paused = !paused; refresh(); });
  previous.addEventListener('click', () => step(-1));
  next.addEventListener('click', () => step(1));
  track.parentElement.parentElement.addEventListener('pointerenter', e => {
    if (e.pointerType === 'mouse') { hovered = true; schedule(); }
  });
  track.parentElement.parentElement.addEventListener('pointerleave', e => {
    if (e.pointerType === 'mouse') { hovered = false; refresh(); }
  });
  const section = track.closest('.tool-marquee');
  section.addEventListener('focusin', () => { focused = true; schedule(); });
  section.addEventListener('focusout', e => {
    if (!section.contains(e.relatedTarget)) { focused = false; refresh(); }
  });
  track.addEventListener('pointerdown', () => { touching = true; schedule(); });
  const release = () => { touching = false; manualUntil = performance.now() + 1800; refresh(); };
  window.addEventListener('pointerup', () => { if (touching) release(); });
  window.addEventListener('pointercancel', () => { if (touching) release(); });
  track.addEventListener('wheel', () => { manualUntil = performance.now() + 1800; }, {passive:true});
  document.addEventListener('visibilitychange', refresh);
  reduceMotion.addEventListener('change', e => { if (e.matches) paused = true; refresh(); });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(entries => {
      visible = entries[0].isIntersecting;
      refresh();
    }, {threshold:0.05}).observe(section);
  }
  if ('ResizeObserver' in window) new ResizeObserver(refresh).observe(track);
  else window.addEventListener('resize', refresh);
  refresh();
})();
