# Risco de deslizamento no Recife (React + Vite)

## Rodar
```bash
npm install
npm run dev      # http://localhost:5173
```

## Backend em Python
Copie `.env.example` para `.env.local` e aponte `VITE_API_URL` para o servidor.
Exemplo de API em `backend-exemplo/main.py` (FastAPI). Lembre de liberar no CORS
`http://localhost:5173` e o domínio do Vercel. Reinicie o `npm run dev` ao mudar o .env.

## Publicar no Vercel
Suba para o GitHub e importe em vercel.com/new (o Vercel detecta o Vite sozinho).
Em Settings > Environment Variables, crie `VITE_API_URL` com a URL HTTPS da API e faça um novo deploy.
