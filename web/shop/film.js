/* The film at the top of the home page (server/film.py writes it, web/shop/film.css draws it).
   The poster shows first and is the page's largest picture. Once the page has loaded and the frame is in view,
   the film plays muted and looping; "Play with sound" restarts it from the start with sound and the browser's
   own controls. With reduced motion or Save-Data it never plays by itself: the poster and the button stay.
   The video carries preload="none" in the page, so not one byte of it travels before it is wanted. */
(function () {
  var frame = document.querySelector("[data-film]");
  if (!frame) return;
  var video = frame.querySelector("video");
  var play = frame.querySelector("[data-film-play]");
  var bar = frame.querySelector("[data-film-progress]");
  if (!video || !play) return;

  var still =
    window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var saveData = navigator.connection && navigator.connection.saveData;
  var tall =
    window.matchMedia &&
    matchMedia(
      frame.getAttribute("data-tall-when") ||
        "(max-width: 699px) and (orientation: portrait)",
    );
  var withSound = false;
  var inView = false;
  var loaded = document.readyState === "complete";

  // A phone held upright gets the portrait cut of the film; everything else the landscape cut.
  function pickSource() {
    var want =
      tall && tall.matches && frame.getAttribute("data-tall")
        ? frame.getAttribute("data-tall")
        : frame.getAttribute("data-wide");
    if (want && video.getAttribute("src") !== want) {
      var t = video.currentTime || 0;
      var wasPlaying = !video.paused;
      video.setAttribute("src", want);
      frame.classList.toggle(
        "is-tall",
        want === frame.getAttribute("data-tall"),
      );
      if (t) video.currentTime = t;
      if (wasPlaying) video.play().catch(function () {});
    }
  }
  pickSource();
  if (tall && tall.addEventListener)
    tall.addEventListener("change", pickSource);

  function quietPlay() {
    if (withSound || still || saveData || !inView || !loaded) return;
    video.muted = true;
    video.loop = true;
    video.preload = "auto";
    var p = video.play();
    if (p && p.catch) p.catch(function () {});
  }

  video.addEventListener("playing", function () {
    frame.classList.add("is-playing");
  });
  video.addEventListener("timeupdate", function () {
    if (bar && video.duration)
      bar.style.transform =
        "scaleX(" + (video.currentTime / video.duration).toFixed(4) + ")";
  });
  video.addEventListener("ended", function () {
    // After the film with sound, it goes back to its quiet loop and the button asks for sound again.
    withSound = false;
    video.controls = false;
    frame.classList.remove("has-sound");
    video.currentTime = 0;
    quietPlay();
  });

  // With sound already on, the same button starts the film again from the beginning.
  play.addEventListener("click", function () {
    withSound = true;
    video.preload = "auto";
    video.loop = false;
    video.muted = false;
    video.controls = true;
    try {
      video.currentTime = 0;
    } catch (e) {}
    frame.classList.add("has-sound", "is-playing");
    var p = video.play();
    if (p && p.catch)
      p.catch(function () {
        // A browser that still refuses: show its controls, the visitor can press play there.
        frame.classList.remove("is-playing");
      });
    video.focus({ preventScroll: true });
  });

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(
      function (entries) {
        inView = entries[0].isIntersecting;
        if (inView) {
          // Only a film that may start by itself reads its first bytes early; a still page waits for the tap.
          if (video.preload === "none" && !still && !saveData) video.preload = "metadata";
          quietPlay();
        } else if (!withSound && !video.paused) {
          video.pause();
        }
      },
      { threshold: 0.35 },
    ).observe(frame);
  } else {
    inView = true;
  }

  if (!loaded)
    window.addEventListener("load", function () {
      // Let the first screen settle (fonts, the poster) before the film starts to travel.
      setTimeout(function () {
        loaded = true;
        quietPlay();
      }, 400);
    });
  else quietPlay();
})();
