# musidex-web

Web frontend for Musidex, built with [Vite](https://vite.dev) + React + TypeScript.
Requires Node.js `^20.19.0 || >=22.12.0`.

## Scripts

- `npm start`: dev server on [http://localhost:3000](http://localhost:3000). `/api`, `/storage` and the
  `/api/metadata/ws` websocket are proxied to the daemon on `localhost:3200` (see `vite.config.mts`).
- `npm run typecheck`: `tsc --noEmit`.
- `npm run build`: typecheck, then production build into `build/` (copied into the daemon's `web/` folder by the Dockerfile).
- `npm run preview`: serve the production build locally.

`src/common/` is shared with `musidex-rn/common` and must be kept identical.
