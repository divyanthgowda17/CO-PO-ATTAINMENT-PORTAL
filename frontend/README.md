# Frontend — React + Vite + TypeScript

```bash
npm ci
npm run dev        # http://localhost:5173 (proxies /api to http://localhost:8000)
npm test           # Vitest + React Testing Library
npm run typecheck
npm run build      # production bundle in dist/
```

Structure: `src/api` (axios client, types), `src/auth` (session context and route guard),
`src/components` (UI kit, data table, import wizard, sheet preview, charts),
`src/pages` (dashboard, courses, offering workspace tabs, admin pages), `src/test`.

Route guards are for navigation only; every permission is enforced by the API.
