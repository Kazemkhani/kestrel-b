# web/shop/vendor: third-party code served to the browser

| File | What | Licence |
| --- | --- | --- |
| `motion-14.14.0.js` | [Motion](https://motion.dev) 14.14.0 (npm `motion`, published 13 Nov 2026), its own unmodified code, bundled to the three functions the home page uses: `animate`, `scroll` and `inView` | MIT, `LICENSE-motion.md` |

How `motion-14.14.0.js` was made (10 Dec 2026), so anyone can rebuild it byte for byte:

```
npm i motion@14.14.0 esbuild@0.25.0
printf 'export { animate, scroll, inView } from "motion";\n' > entry.js
npx esbuild entry.js --bundle --minify --format=iife --global-name=Motion --target=es2019 --outfile=motion-14.14.0.js
```

83 KB as a file, about 30 KB gzipped on the wire. It exposes `window.Motion`. Only `web/shop/story.js` uses it, and every page works without it.
