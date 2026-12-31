# Environment (recorded in Stage 1 with read-only commands)

| Item | Detected value | Command |
|---|---|---|
| OS | Microsoft Windows NT 10.0.26200.0 | `[System.Environment]::OSVersion.VersionString` |
| Shell | Windows PowerShell 5.1.26100.6584 | `$PSVersionTable.PSVersion` |
| PowerShell execution policy | `Restricted` | `Get-ExecutionPolicy` |
| Python | 3.14.7 (`py` launcher also present) | `python --version` |
| pip | 26.2.1 | `python -m pip --version` |
| Node.js | v24.19.0 | `node --version` |
| npm | 11.17.0 | `npm.cmd --version` |
| Git | 2.55.0.windows.4 | `git --version` |
| pnpm / yarn | not installed | `Get-Command pnpm,yarn` |

## Notes

- The execution policy is `Restricted`, so `npm` (which resolves to `npm.ps1`) fails in PowerShell.
  Use **`npm.cmd`** instead. The execution policy was not changed.
- Backend packages are installed into a project-local virtual environment, `backend/.venv`.
  Nothing was installed globally.

## Selected dependency versions

Backend (`backend/requirements.txt`, installed and verified on Python 3.14.7):
FastAPI 0.170.8, Starlette 1.11.2, Uvicorn 0.58.0, Pydantic 2.14.4, pydantic-settings 2.16.4,
SQLAlchemy 2.1.10, pytest 9.2.0, pytest-cov 7.1.0, httpx 0.29.0.

Frontend (`frontend/package.json`, installed on Node 24.19.0 / npm 11.17.0):
React 19.3, React Router 7.18, Axios 1.23, Recharts 3.11, Vite 8.4, @vitejs/plugin-react 6.4,
Tailwind CSS 4.3 (`@tailwindcss/vite`), TypeScript 7.1, Vitest 5.1, jsdom 31.3,
@testing-library/react 16.3, @testing-library/jest-dom 8.0, @testing-library/user-event 14.6.
