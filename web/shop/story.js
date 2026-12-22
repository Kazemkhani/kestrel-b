// Silah story (the home page and the sellers page): scroll-driven beats, arriving content, the seven-language
// shop, the stand-in voice note and the thumb's button. GSAP's ScrollTrigger (web/shop/vendor) plays the pinned
// beats from the scroll; in-view work uses the browser's own IntersectionObserver. Without GSAP, a plain scroll
// listener does the same. The art direction (the thread, the leader's words, the stamps) is in art.js.
// With reduced motion nothing moves: every beat is shown still, in order (shop.css). The page reads fully
// without this file.
(function () {
  "use strict";
  var root = document.documentElement;
  var ST = window.ScrollTrigger || null;
  var moving = root.classList.contains("motion");
  var FRAME = 1000 / 12; // the brand's rhythm: on twos, 12 frames a second

  function all(sel, scope) {
    return Array.prototype.slice.call(
      (scope || document).querySelectorAll(sel),
    );
  }

  // Call fn(true) when el comes into view and fn(false) when it leaves.
  function watch(el, fn, amount) {
    if (!el) return;
    if (!("IntersectionObserver" in window)) {
      fn(true);
      return;
    }
    new IntersectionObserver(
      function (entries) {
        entries.forEach(function (e) {
          fn(e.isIntersecting);
        });
      },
      { threshold: amount || 0.25 },
    ).observe(el);
  }

  // Progress (0 to 1) of a tall section scrolling past a pinned screen.
  function progress(section, fn) {
    if (ST) {
      ST.create({
        trigger: section,
        start: "top top",
        end: "bottom bottom",
        onUpdate: function (self) {
          fn(self.progress);
        },
      });
      fn(0);
      return;
    }
    function tick() {
      var r = section.getBoundingClientRect();
      var run = r.height - window.innerHeight;
      fn(run > 0 ? Math.min(1, Math.max(0, -r.top / run)) : 0);
    }
    window.addEventListener("scroll", tick, { passive: true });
    window.addEventListener("resize", tick);
    tick();
  }

  // Content arrives once, as it scrolls into view.
  function reveal() {
    all(".rv").forEach(function (el) {
      if (!moving) {
        el.classList.add("in");
        return;
      }
      var done = false;
      watch(el, function (seen) {
        if (seen && !done) {
          done = true;
          el.classList.add("in");
        }
      });
    });
  }

  // 0 to 700,000 in held steps, like the clay film.
  function countUp(el) {
    var target = parseInt(el.getAttribute("data-count"), 10);
    var suffix = el.textContent.replace(/[\d,]/g, "");
    var steps = 12;
    var i = 0;
    function show(n) {
      el.textContent = n.toLocaleString("en-US") + suffix;
    }
    show(0);
    var timer = setInterval(function () {
      i += 1;
      var t = i / steps;
      show(Math.round((target * (1 - Math.pow(1 - t, 3))) / 1000) * 1000);
      if (i >= steps) {
        clearInterval(timer);
        show(target);
      }
    }, FRAME);
  }

  // (b) The pain: the festival, the car leaving, the stall going quiet, played by the scroll.
  function pain() {
    var section = document.querySelector(".pain[data-pin]");
    if (!section || !moving) return;
    var panels = all(".panel", section);
    var frames = section.querySelector(".car-frames");
    var quiet = section.querySelector(".quiet");
    var count = section.querySelector("[data-count]");
    var counted = false;
    var current = -1;
    panels[0].classList.add("on");
    progress(section, function (p) {
      var beat = p < 0.34 ? 0 : p < 0.67 ? 1 : 2;
      if (beat !== current) {
        current = beat;
        panels.forEach(function (el, i) {
          el.classList.toggle("on", i === beat);
        });
      }
      if (beat === 0 && !counted && p > 0.02 && count) {
        counted = true;
        countUp(count);
      }
      if (frames) {
        var local = Math.min(1, Math.max(0, (p - 0.3) / 0.4));
        frames.style.setProperty(
          "--car",
          String(Math.min(7, Math.floor(local * 8))),
        );
      }
      if (quiet) {
        var q = Math.min(1, Math.max(0, (p - 0.67) / 0.3));
        var held = Math.floor(q * 5) / 5; // five held steps
        quiet.style.setProperty("--dim", String(1 - held * 0.55));
        quiet.style.setProperty("--sat", String(1 - held * 0.45));
      }
    });
  }

  // (c) The shop in seven languages: it changes language by itself while in view, or when tapped.
  function languages() {
    var screen = document.querySelector("[data-langs]");
    if (!screen) return;
    var shops = all(".mini-shop", screen);
    var chips = all("[data-lang-chip]");
    var i = 0;
    var timer = null;
    var tapped = false;
    function show(n) {
      i = n;
      shops.forEach(function (el, k) {
        el.classList.toggle("on", k === n);
        el.setAttribute("aria-hidden", k === n ? "false" : "true");
      });
      chips.forEach(function (el, k) {
        el.classList.toggle("on", k === n);
        el.setAttribute("aria-pressed", k === n ? "true" : "false");
      });
    }
    chips.forEach(function (el, k) {
      el.addEventListener("click", function () {
        tapped = true;
        clearInterval(timer);
        timer = null;
        show(k);
      });
    });
    show(0);
    if (!moving) return;
    watch(screen, function (seen) {
      if (seen && !tapped && !timer) {
        timer = setInterval(function () {
          show((i + 1) % shops.length);
        }, 1400);
      } else if (!seen && timer) {
        clearInterval(timer);
        timer = null;
      }
    });
  }

  // (c) The stand-in voice note: plays only when asked (nothing downloads before).
  function voice() {
    all(".play[data-audio]").forEach(function (button) {
      var audio = null;
      var wave = button.parentNode.querySelector(".wave");
      function state(on) {
        button.setAttribute("aria-pressed", on ? "true" : "false");
        if (wave) wave.classList.toggle("playing", on);
      }
      button.addEventListener("click", function () {
        if (!audio) {
          audio = new Audio(button.getAttribute("data-audio"));
          audio.addEventListener("play", function () {
            state(true);
          });
          audio.addEventListener("pause", function () {
            state(false);
          });
          audio.addEventListener("ended", function () {
            state(false);
          });
        }
        if (audio.paused) {
          audio.play();
        } else {
          audio.pause();
        }
      });
    });
  }

  // The thumb's button: shown once the hero's button has scrolled past, hidden again at the last one.
  function dock() {
    var bar = document.querySelector("[data-dock]");
    var first = document.querySelector("[data-hero-cta]");
    var last = document.querySelector("[data-end-cta]");
    if (!bar || !first || !last) return;
    var twin = document.querySelector("[data-twin]");
    var seen = { first: true, last: false, twin: false };
    var firstInView = true;
    var queued = false;
    function update() {
      // Not reached yet counts as not gone: the dock waits until the hero's button has scrolled past.
      seen.first = firstInView || first.getBoundingClientRect().top > 0;
      bar.classList.toggle("show", !seen.first && !seen.last && !seen.twin);
    }
    window.addEventListener(
      "scroll",
      function () {
        if (queued) return;
        queued = true;
        requestAnimationFrame(function () {
          queued = false;
          update();
        });
      },
      { passive: true },
    );
    watch(
      first,
      function (v) {
        firstInView = v;
        update();
      },
      0,
    );
    // The twin has its own buttons at the foot of the screen: the dock never covers them.
    if (twin)
      watch(
        twin,
        function (v) {
          seen.twin = v;
          update();
        },
        0.01,
      );
    watch(
      last,
      function (v) {
        seen.last = v;
        update();
      },
      0,
    );
  }

  // The art direction's libraries and art.js load after the page has loaded (and the browser is idle), in order,
  // so the first screen never waits for them. The page and its story work without them.
  function artLater() {
    var me = document.querySelector("script[data-art]");
    if (!me) return;
    var files = me.getAttribute("data-art").split(" ");
    function go() {
      files.forEach(function (src) {
        var s = document.createElement("script");
        s.src = src;
        s.async = false; // keep their order: GSAP, Rough Notation, then art.js
        document.head.appendChild(s);
      });
    }
    function idle() {
      if (window.requestIdleCallback) window.requestIdleCallback(go, { timeout: 1200 });
      else setTimeout(go, 200);
    }
    if (document.readyState === "complete") idle();
    else window.addEventListener("load", idle);
  }

  function start() {
    artLater();
    root.setAttribute("data-story", "ready");
    reveal();
    pain();
    languages();
    voice();
    dock();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
