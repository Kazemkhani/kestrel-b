# web/shop/vendor: third-party code served to the browser

Self-hosted: nothing loads from a CDN at runtime. Each file is the library's own unmodified, minified code.

| File | What | Licence | Size (file / gzipped) |
| --- | --- | --- | --- |
| `gsap-3.15.1.js` | [GSAP](https://gsap.com) 3.15.1 (npm `gsap`, published 4 Nov 2026): the core, then ScrollTrigger, SplitText and DrawSVGPlugin, each `dist/*.min.js` file joined end to end with its own header kept | GreenSock standard "no charge" licence, `LICENSE-gsap.md` | 130 KB / 50 KB |
| `rough-notation-0.5.1.js` | [Rough Notation](https://roughnotation.com) 0.5.1 (npm `rough-notation`), `lib/rough-notation.iife.js` | MIT, `LICENSE-rough-notation.md` | 11 KB / 4 KB |

How they were made (10 Dec 2026), so anyone can rebuild them byte for byte:

```
npm pack gsap@3.15.1 rough-notation@0.5.1
tar xzf gsap-3.15.1.tgz && tar xzf rough-notation-0.5.1.tgz -C rn
d=package/dist
(cat $d/gsap.min.js; echo; cat $d/ScrollTrigger.min.js; echo; cat $d/SplitText.min.js; echo; cat $d/DrawSVGPlugin.min.js; echo) > gsap-3.15.1.js
cp rn/package/lib/rough-notation.iife.js rough-notation-0.5.1.js
```

SHA-256 of the parts: gsap.min.js `3d1bea37...`, ScrollTrigger.min.js `b5bb3606...`, SplitText.min.js `7b299a6b...`,
DrawSVGPlugin.min.js `e950c5fb...`, rough-notation-0.5.1.js `f90aa009...`.

They expose `window.gsap`, `window.ScrollTrigger`, `window.SplitText`, `window.DrawSVGPlugin` and `window.RoughNotation`.
Only `web/shop/story.js` (scroll beats, arriving content) and `web/shop/art.js` (the art direction: the thread that
ties the chapters, the leader's words, the stamps, the hand-drawn marks) use them, and every page reads fully without
them. Motion 14.14.0, used before, was removed on 10 Dec 2026 so the pages carry one animation library, not two.
