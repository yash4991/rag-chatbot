# Atlas web

Angular 20 chat UI for the Atlas API (standalone components, signals, zoneless).

```powershell
npm install
```

```powershell
npm start
```

Opens on http://localhost:4200 and calls the API at `http://127.0.0.1:8000` (see `src/app/api-url.ts`).

| File | What it does |
| --- | --- |
| `src/app/chat.service.ts` | `POST /chat` with `fetch` and reads the Server-Sent Events stream |
| `src/app/markdown.ts` | Renders answers as Markdown, sanitizes them, turns `[S1]` into citation chips |
| `src/app/app.ts` / `app.html` | Chat thread, model picker, source panel |
