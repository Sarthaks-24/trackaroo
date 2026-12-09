# Gaadi Desk web

Landing page at `/` and the service advisor cockpit at `/app`. React 19, Vite, TypeScript, Tailwind v4. The agent serves the built files, so routing uses `base: "/"` and the host must return `index.html` for both paths.

## Run it

```
cd web
npm install
npm run dev        # http://localhost:5173, /api is proxied to http://localhost:8000
npm run build      # type check plus production build into web/dist
```

Node 22 is pinned in `.nvmrc`. No environment variables are needed.

## Data

The cockpit calls `GET /api/tickets`, `GET /api/tickets/{id}`, `POST /api/tickets/{id}/handover`, `GET /api/samples` and `POST /api/run-sample/{id}`. If `/api/tickets` is unreachable or empty, it shows the bundled example tickets in `src/fixtures/traces.json` instead and says "Showing example tickets". The fixtures are built from real dev threads (text exactly as written) and their labels. Their model calls, token counts and timings are made up for the demo and are marked as not measured in the Behind the scenes drawer.

The advisor actions "Mark as done", "Mark as confirmed", "Pass to sales" and "Call customer" are kept in the browser only, because the agent has no endpoint for them. "Hand to manager" calls the handover endpoint.

The product name lives in one constant, `src/brand.ts`.

## Visual direction

Taxi-sign black and marigold yellow: a working-vehicle palette that suits a car dealership in an Indian city, and it is neither cream and terracotta nor slate and neon. Archivo (condensed, heavy) gives headings the weight of a painted sign, and Hind carries the body text because it covers Latin and Devanagari in one family, so Hindi messages render in the same voice as English ones.

## Keyboard

J and K move between tickets, M does the main step, S opens the sample list, B opens Behind the scenes. Everything is also reachable with Tab.

## Layout checks

1366x768 is the main laptop size. The cockpit shows three columns from 1280 px, two columns from 1024 px, and one screen at a time on phones.
