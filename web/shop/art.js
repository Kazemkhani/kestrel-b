// Silah art direction (the home page): the thread that ties one chapter to the next, the leader's words arriving
// in rhythm with the key phrase marked by hand, the chapter titles and step numbers falling into place on twos,
// and the AI's check circled by hand. GSAP with ScrollTrigger, SplitText and DrawSVG, and Rough Notation
// (web/shop/vendor). With reduced motion nothing moves: the hand-drawn marks are simply there. Without the
// libraries the page reads fully, every word in place.
(function () {
  "use strict";
  var root = document.documentElement;
  var moving = root.classList.contains("motion");
  var gsap = window.gsap;
  var RN = window.RoughNotation;
  var SAND_LIGHT = "#E2AD7C";

  function all(sel, scope) {
    return Array.prototype.slice.call(
      (scope || document).querySelectorAll(sel),
    );
  }

  // A hand-drawn mark. Static (already drawn) with reduced motion.
  function mark(el, options, later) {
    if (!RN || !el) return null;
    var opts = Object.assign(
      { color: SAND_LIGHT, strokeWidth: 3, padding: 4, animate: moving },
      options,
    );
    var a = RN.annotate(el, opts);
    if (!later) a.show();
    return a;
  }

  // Run fn once, when el first comes well into view.
  function once(el, fn, threshold) {
    if (!el) return;
    if (!("IntersectionObserver" in window)) {
      fn();
      return;
    }
    var io = new IntersectionObserver(
      function (entries) {
        if (entries[0].isIntersecting) {
          io.disconnect();
          fn();
        }
      },
      { threshold: threshold || 0.5 },
    );
    io.observe(el);
  }

  function still() {
    // Reduced motion, or no GSAP: the marks drawn, everything in place.
    all("[data-mark]").forEach(function (el) {
      mark(
        el,
        el.closest(".leader-q")
          ? { type: "underline", strokeWidth: 4, multiline: true, padding: 2 }
          : { type: "circle", padding: 6 },
      );
    });
  }

  function ties() {
    all(".tie").forEach(function (svg) {
      var line = svg.querySelector(".tie-line");
      var knot = svg.querySelector(".tie-knot");
      var tl = gsap.timeline({
        scrollTrigger: {
          trigger: svg.parentElement,
          start: "top 92%",
          end: "top 35%",
          scrub: 0.6,
        },
      });
      tl.fromTo(
        line,
        { drawSVG: "50% 50%" },
        { drawSVG: "0% 100%", ease: "steps(12)", duration: 1 },
      );
      if (knot) {
        tl.fromTo(
          knot,
          { scale: 0, transformOrigin: "50% 50%" },
          { scale: 1, ease: "steps(3)", duration: 0.25 },
          0.1,
        );
      }
    });
  }

  // The leader's words: one word after another as you scroll, then the key phrase underlined by hand.
  function leaderWords() {
    var q = document.querySelector(".leader-q[data-split] p");
    if (!q || !window.SplitText) return;
    var split = window.SplitText.create(q, {
      type: "words",
      wordsClass: "w",
      tag: "span",
      aria: "none",
    });
    var phrase = q.querySelector("[data-mark]");
    var underline = mark(
      phrase,
      {
        type: "underline",
        strokeWidth: 4,
        multiline: true,
        padding: 2,
        animationDuration: 900,
        iterations: 2,
      },
      true,
    );
    var shown = false;
    gsap.from(split.words, {
      opacity: 0,
      y: 12,
      ease: "steps(3)",
      stagger: 0.08,
      scrollTrigger: {
        trigger: q,
        start: "top 82%",
        end: "bottom 62%",
        scrub: 0.5,
        // The key phrase is marked once its words have all arrived, and the mark goes if you scroll back.
        onUpdate: function (self) {
          if (!underline) return;
          if (self.progress > 0.94 && !shown) {
            shown = true;
            setTimeout(function () {
              if (shown) underline.show();
            }, 450);
          } else if (self.progress < 0.7 && shown) {
            shown = false;
            underline.hide();
          }
        },
      },
    });
  }

  // Chapter titles and step numbers fall into place in held steps, like the dates in the mark.
  function falls() {
    all(".how-title, .goals-h, .chapter-title").forEach(function (h) {
      if (!window.SplitText) return;
      var split = window.SplitText.create(h, { type: "words", tag: "span",
      aria: "none" });
      gsap.from(split.words, {
        yPercent: -60,
        opacity: 0,
        ease: "steps(4)",
        duration: 0.5,
        stagger: 0.12,
        scrollTrigger: { trigger: h, start: "top 85%", once: true },
      });
    });
    all(".step-n").forEach(function (n) {
      gsap.from(n, {
        y: -40,
        opacity: 0,
        ease: "steps(4)",
        duration: 0.42,
        scrollTrigger: { trigger: n, start: "top 88%", once: true },
      });
    });
  }

  // Where the AI is: her words circled, then the price the shop shows underlined, once in view.
  function aiCheck() {
    var check = document.querySelector("[data-test='ai-check']");
    if (!check) return;
    var said = check.querySelector("[data-mark]");
    var price = check.querySelector(".read-price bdi");
    var circle = mark(
      said,
      { type: "circle", padding: 4, animationDuration: 1000 },
      true,
    );
    var under = mark(
      price,
      { type: "underline", strokeWidth: 3, padding: 2, animationDuration: 500 },
      true,
    );
    once(
      check,
      function () {
        if (circle) circle.show();
        setTimeout(function () {
          if (under) under.show();
        }, 1100);
      },
      0.6,
    );
  }

  function start() {
    if (!moving || !gsap || !window.ScrollTrigger) {
      still();
      return;
    }
    gsap.registerPlugin(
      window.ScrollTrigger,
      window.SplitText,
      window.DrawSVGPlugin,
    );
    root.setAttribute("data-art", "ready");
    ties();
    falls();
    leaderWords();
    aiCheck();
    // Fonts change the size of words: measure again once they are in.
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () {
        window.ScrollTrigger.refresh();
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
