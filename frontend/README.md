# AP Decision Workbench

React + Vite frontend written in JavaScript/JSX using Tailwind CSS v4 through `@tailwindcss/vite`. The UI connects to the FastAPI backend and provides seeded scenario runs, PDF upload, decision/rule inspection, and a procurement ledger view.

## Requirements

- Node.js 20.19+ or 22.12+
- The backend running at `http://127.0.0.1:8000`

## Run on Windows PowerShell

```powershell
cd frontend
npm install
npm run dev
```

## Run in Git Bash, macOS, or Linux

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Start the backend separately using the steps in `../backend/README.md`.

To point the app to another API address, copy `.env.example` to `.env.local`, set `VITE_API_URL`, then restart Vite:

```dotenv
VITE_API_URL=http://127.0.0.1:8000
```

Create a production build with `npm run build`.
