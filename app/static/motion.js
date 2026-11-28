const motion = (() => {
  const preference = matchMedia("(prefers-reduced-motion: reduce)");
  const easing = "cubic-bezier(0.22, 1, 0.36, 1)";
  const closing = new WeakSet();
  const swaps = new WeakMap();
  let workspaceTransition;
  let themeTransition;
  const pendingCrossfades = [];

  function play(element, frames, duration, delay = 0) {
    if (preference.matches || !element.animate) return null;
    return element.animate(frames, {duration, delay, easing, fill: "backwards"});
  }

  function close(dialog) {
    if (!dialog.open || closing.has(dialog)) return Promise.resolve();
    const animation = play(dialog, [
      {opacity: 1, transform: "none"},
      {opacity: 0, transform: dialog.classList.contains("drawer") ? "translateX(40px)" : "translateY(12px) scale(.98)"},
    ], 380);
    if (!animation) {
      dialog.close();
      return Promise.resolve();
    }
    closing.add(dialog);
    dialog.dataset.closing = "";
    return animation.finished.catch(() => {}).then(() => {
      dialog.close();
      delete dialog.dataset.closing;
      closing.delete(dialog);
    });
  }

  for (const dialog of document.querySelectorAll("dialog")) {
    dialog.addEventListener("cancel", event => {
      if (event.defaultPrevented || dialog.querySelector("[data-close]:disabled")) return;
      event.preventDefault();
      close(dialog);
    });
  }

  async function swap(element, update, duration = 420, offset = 12) {
    const previous = swaps.get(element);
    previous?.cancel();
    const exit = play(element, [
      {opacity: 1, transform: "none"},
      {opacity: .45, transform: `translateY(${-offset / 3}px)`},
    ], 95);
    if (!exit) {
      update();
      return;
    }
    swaps.set(element, exit);
    await exit.finished.catch(() => {});
    if (swaps.get(element) !== exit) return;
    update();
    const enter = play(element, [
      {opacity: .45, transform: `translateY(${offset}px)`},
      {opacity: 1, transform: "none"},
    ], duration - 95);
    if (enter) swaps.set(element, enter);
    else swaps.delete(element);
  }

  function workspace(element, update) {
    if (preference.matches || !document.startViewTransition || document.visibilityState === "hidden") {
      return swap(element, update, 560);
    }
    themeTransition?.skipTransition();
    delete document.documentElement.dataset.themeTransition;
    workspaceTransition?.skipTransition();
    const root = document.documentElement;
    root.dataset.workspaceTransition = "";
    const transition = document.startViewTransition(() => {
      if (workspaceTransition === transition) update();
    });
    workspaceTransition = transition;
    transition.ready.catch(() => {});
    transition.finished.catch(() => {}).finally(() => {
      if (workspaceTransition !== transition) return;
      delete root.dataset.workspaceTransition;
      workspaceTransition = undefined;
    });
  }

  function crossfade(update) {
    pendingCrossfades.push(update);
    const applyPending = () => {
      for (const callback of pendingCrossfades.splice(0)) callback();
    };
    if (preference.matches || document.visibilityState === "hidden") {
      applyPending();
      return;
    }
    if (!document.startViewTransition) return swap(document.body, applyPending, 380, 0);
    workspaceTransition?.skipTransition();
    themeTransition?.skipTransition();
    const root = document.documentElement;
    delete root.dataset.workspaceTransition;
    root.dataset.themeTransition = "";
    const transition = document.startViewTransition(() => {
      if (themeTransition === transition) applyPending();
    });
    themeTransition = transition;
    transition.ready.catch(() => {});
    transition.finished.catch(() => {}).finally(() => {
      if (themeTransition !== transition) return;
      delete root.dataset.themeTransition;
      themeTransition = undefined;
    });
  }

  function indicator(container, selector, axis, {fixedCorners = false} = {}) {
    const marker = document.createElement("span");
    marker.className = "motion-indicator";
    marker.setAttribute("aria-hidden", "true");
    container.prepend(marker);
    container.dataset.motionIndicator = axis;
    let active;
    let positioned = false;

    function position() {
      if (!active) return;
      const horizontal = axis !== "y";
      const start = horizontal ? active.offsetLeft : active.offsetTop;
      const size = horizontal ? active.offsetWidth : active.offsetHeight;
      if (!size) return;
      if (fixedCorners) {
        const width = active.offsetWidth + "px";
        const height = active.offsetHeight + "px";
        if (marker.style.width !== width) marker.style.width = width;
        if (marker.style.height !== height) marker.style.height = height;
      }
      const transform = fixedCorners
        ? `translate(${active.offsetLeft}px, ${active.offsetTop}px)`
        : axis === "filter"
        ? `translate(${start}px, ${active.offsetTop + active.offsetHeight - 2}px) scaleX(${size / 100})`
        : horizontal ? `translateX(${start}px) scaleX(${size / 100})`
        : `translateY(${start}px) scaleY(${size / 40})`;
      if (marker.style.transform !== transform) marker.style.transform = transform;
      if (!positioned) {
        positioned = true;
        requestAnimationFrame(() => {marker.dataset.ready = "";});
      }
    }

    const items = container.querySelectorAll(selector);
    if ("ResizeObserver" in window) {
      const observer = new ResizeObserver(position);
      observer.observe(container);
      items.forEach(item => observer.observe(item));
    }
    return item => {active = item; position();};
  }

  const seen = new WeakSet();
  const delays = new WeakMap();
  let observer;
  function reveal(elements) {
    if (preference.matches || !("IntersectionObserver" in window)) return;
    observer ??= new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        observer.unobserve(entry.target);
        seen.add(entry.target);
        play(entry.target, [
          {opacity: .55, transform: "translateY(14px)"},
          {opacity: 1, transform: "none"},
        ], 440, delays.get(entry.target));
      }
    }, {threshold: .12});
    Array.from(elements).forEach((item, index) => {
      if (seen.has(item)) return;
      delays.set(item, Math.min(index, 3) * 65);
      observer.observe(item);
    });
  }

  return {close, swap, workspace, crossfade, indicator, reveal};
})();
