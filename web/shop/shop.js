// Silah shop: open in the phone's language when it is one of the seven offered,
// remember the visitor's own choice on this device, and play the pre-made
// "listen" audio (committed files; the page never calls a provider).
(function () {
  "use strict";
  var offered = ["ar", "en", "hi", "ur", "ml", "ru", "zh"];
  var params = new URLSearchParams(window.location.search);
  var shown = document.documentElement.getAttribute("lang");

  function remember(lang) {
    try {
      window.localStorage.setItem("silah_lang", lang);
    } catch (e) {
      // storage blocked: the page still works, it just forgets the choice
    }
  }

  function remembered() {
    try {
      return window.localStorage.getItem("silah_lang");
    } catch (e) {
      return null;
    }
  }

  function phoneLanguage() {
    var list =
      navigator.languages && navigator.languages.length
        ? navigator.languages
        : [navigator.language || "en"];
    for (var i = 0; i < list.length; i++) {
      var code = String(list[i]).toLowerCase().split("-")[0];
      if (offered.indexOf(code) !== -1) return code;
    }
    return "en";
  }

  function listen() {
    var button = document.querySelector("[data-test=listen-button]");
    var audio = document.querySelector("[data-test=listen-audio]");
    if (!button || !audio) return;
    button.addEventListener("click", function () {
      if (audio.paused) {
        audio.play();
      } else {
        audio.pause();
      }
    });
    audio.addEventListener("play", function () {
      button.setAttribute("aria-pressed", "true");
    });
    audio.addEventListener("pause", function () {
      button.setAttribute("aria-pressed", "false");
    });
    audio.addEventListener("ended", function () {
      button.setAttribute("aria-pressed", "false");
    });
  }

  if (params.has("lang")) {
    remember(shown);
  } else {
    var wanted = remembered();
    if (offered.indexOf(wanted) === -1) wanted = phoneLanguage();
    if (wanted !== shown) {
      params.set("lang", wanted);
      window.location.replace(
        window.location.pathname + "?" + params.toString(),
      );
      return;
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", listen);
  } else {
    listen();
  }
})();
