// Silah shop: open in the phone's language when it is Arabic, and remember the
// visitor's own choice on this device. Unit 2 adds hi, ur, ml and tl.
(function () {
  "use strict";
  var offered = ["en", "ar"];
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

  if (params.has("lang")) {
    remember(shown);
    return;
  }
  var wanted = remembered();
  if (offered.indexOf(wanted) === -1) {
    var phone = (navigator.language || "en").toLowerCase();
    wanted = phone.indexOf("ar") === 0 ? "ar" : "en";
  }
  if (wanted !== shown) {
    params.set("lang", wanted);
    window.location.replace(window.location.pathname + "?" + params.toString());
  }
})();
