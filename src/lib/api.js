// Busca os setores no backend em Python.
// Defina VITE_API_URL no .env.local (veja .env.example).
export async function buscarSetores() {
  const resposta = await fetch(`${import.meta.env.VITE_API_URL}/setores`, { cache: "no-store" });
  if (!resposta.ok) throw new Error(`Erro ${resposta.status}`);
  return resposta.json();
}

export async function buscarBairros(signal) {
  const resposta = await fetch("/api/neighborhoods", { signal, cache: "no-store" });
  if (!resposta.ok) throw new Error(`Erro ${resposta.status}`);
  return resposta.json();
}
