/* The digital twin (server/twin.py): one order, seen from both phones, step by step.
   It plays by itself once it is in view (never with reduced motion); any tap on the controls takes over.
   Without this script the first step shows and every step's words are in the step list. */
(function () {
  "use strict";
  var STEPS = 8;
  var SELLER_ACTS = [1, 2, 3, 7]; // the steps where her phone acts; at the others, his does
  var HOLD = 4600; // ms a step stays before the next, while playing
  var LANG_EVERY = 1500; // ms between the customer's languages on the shop step, while playing
  var still =
    window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  function setup(root) {
    var step = 1;
    var playing = false;
    var timer = null;
    var langTimer = null;
    var clock = null;
    var started = false;
    var playBtn = root.querySelector("[data-play]");
    var playText = playBtn && playBtn.querySelector("span");
    var stepBtns = root.querySelectorAll("[data-go]");
    var bar = root.querySelector(".tw-progress i");
    var chips = root.querySelectorAll("[data-blang-chip]");
    var screen = root.querySelector(".sp-screen");
    var timerEl = root.querySelector("[data-timer]");

    function lang(code) {
      if (screen) screen.setAttribute("data-blang", code);
      for (var i = 0; i < chips.length; i++) {
        var on = chips[i].getAttribute("data-blang-chip") === code;
        chips[i].classList.toggle("on", on);
        chips[i].setAttribute("aria-pressed", on ? "true" : "false");
      }
    }
    function cycleLangs() {
      clearInterval(langTimer);
      if (!playing || step !== 5 || !chips.length) return;
      var i = 0;
      langTimer = setInterval(function () {
        i = (i + 1) % chips.length;
        lang(chips[i].getAttribute("data-blang-chip"));
      }, LANG_EVERY);
    }
    function callClock() {
      clearInterval(clock);
      if (!timerEl || (step !== 2 && step !== 3)) return;
      var s = step === 2 ? 3 : 21;
      var show = function () {
        timerEl.textContent = "00:" + (s < 10 ? "0" : "") + s;
      };
      show();
      if (still) return;
      clock = setInterval(function () {
        s = Math.min(59, s + 1);
        show();
      }, 1000);
    }
    function go(n) {
      step = ((n - 1 + STEPS) % STEPS) + 1;
      root.setAttribute("data-step", String(step));
      root.setAttribute("data-acting", SELLER_ACTS.indexOf(step) >= 0 ? "seller" : "buyer");
      for (var i = 0; i < stepBtns.length; i++) {
        stepBtns[i].setAttribute(
          "aria-current",
          i + 1 === step ? "step" : "false",
        );
      }
      if (bar) bar.style.transform = "scaleX(" + step / STEPS + ")";
      if (step === 5 && chips.length)
        lang(chips[0].getAttribute("data-blang-chip"));
      cycleLangs();
      callClock();
    }
    function setPlaying(on) {
      playing = on;
      clearTimeout(timer);
      if (playBtn) {
        playBtn.setAttribute("aria-pressed", on ? "true" : "false");
        if (playText)
          playText.textContent = playBtn.getAttribute(
            on ? "data-pause-label" : "data-play-label",
          );
      }
      root.classList.toggle("playing", on);
      if (on) tick();
      cycleLangs();
    }
    function tick() {
      clearTimeout(timer);
      timer = setTimeout(
        function () {
          if (!playing) return;
          go(step + 1);
          tick();
        },
        step === STEPS ? HOLD + 1800 : HOLD,
      );
    }
    function take(fn) {
      return function (e) {
        e.preventDefault();
        setPlaying(false);
        fn(e);
      };
    }

    for (var i = 0; i < stepBtns.length; i++) {
      stepBtns[i].addEventListener(
        "click",
        take(function (e) {
          go(parseInt(e.currentTarget.getAttribute("data-go"), 10));
        }),
      );
    }
    var prev = root.querySelector("[data-prev]");
    var next = root.querySelector("[data-next]");
    if (prev)
      prev.addEventListener(
        "click",
        take(function () {
          go(step - 1);
        }),
      );
    if (next)
      next.addEventListener(
        "click",
        take(function () {
          go(step + 1);
        }),
      );
    if (playBtn)
      playBtn.addEventListener("click", function () {
        started = true;
        if (!playing && step === STEPS) go(1);
        setPlaying(!playing);
      });
    for (var c = 0; c < chips.length; c++) {
      chips[c].addEventListener("click", function (e) {
        setPlaying(false);
        lang(e.currentTarget.getAttribute("data-blang-chip"));
      });
    }
    root.addEventListener("keydown", function (e) {
      if (e.target.closest && e.target.closest("input, textarea")) return;
      var rtl = root.getAttribute("dir") === "rtl";
      if (e.key === "ArrowRight") {
        setPlaying(false);
        go(step + (rtl ? -1 : 1));
      }
      if (e.key === "ArrowLeft") {
        setPlaying(false);
        go(step + (rtl ? 1 : -1));
      }
    });

    root.classList.add("live");
    go(location.hash === "#call" ? 7 : 1); // from an order: straight to the call about it
    if (chips.length) lang(chips[0].getAttribute("data-blang-chip"));

    // Play by itself the first time it is well in view; pause while it is out of view.
    if (!still && "IntersectionObserver" in window) {
      new IntersectionObserver(
        function (entries) {
          var seen = entries[0].isIntersecting;
          if (seen && !started) {
            started = true;
            setPlaying(true);
          } else if (!seen && playing) {
            setPlaying(false);
            started = false;
          }
        },
        { threshold: 0.35 },
      ).observe(root.querySelector(".twin-stage") || root);
    }
    // The controls follow the screen's bottom edge only once the twin's title has scrolled up past the middle.
    var head = root.querySelector(".twin-head") || root;
    var stick = function () {
      root.classList.toggle("stick", head.getBoundingClientRect().bottom < window.innerHeight * 0.5);
    };
    window.addEventListener("scroll", stick, { passive: true });
    stick();
    // While the twin is on screen, the page's own bottom button steps aside for the twin's controls.
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        document.body.classList.toggle("twin-in-view", entries[0].isIntersecting);
      }).observe(root);
    }
  }

  function boot() {
    var roots = document.querySelectorAll("[data-twin]");
    for (var i = 0; i < roots.length; i++) setup(roots[i]);
  }
  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
