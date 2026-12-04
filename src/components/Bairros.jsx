import { useEffect, useState } from "react";
import { buscarBairros } from "../lib/api.js";

const formatarScore = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 3 });

export default function Bairros() {
  const [resultado, setResultado] = useState(null);
  const [busca, setBusca] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    buscarBairros(controller.signal)
      .then(setResultado)
      .catch(() => {
        if (!controller.signal.aborted) setResultado({ status: "error" });
      });
    return () => controller.abort();
  }, []);

  const filtro = busca.trim().toLocaleLowerCase("pt-BR");
  const bairros = resultado?.neighborhoods?.filter(
    ({ name }) => name.toLocaleLowerCase("pt-BR").includes(filtro)
  ) ?? [];

  return (
    <section className="bairros" aria-labelledby="bairros-titulo">
      <h2 id="bairros-titulo">Scores experimentais por bairro</h2>
      <p>O score de 0 a 1 estima a presença de registro na base agregada. A análise é histórica e não emite alertas.</p>
      {!resultado && <p role="status">Carregando scores…</p>}
      {resultado?.status === "error" && <p role="alert">Não foi possível acessar a API do PreviMorro.</p>}
      {resultado?.status === "unavailable" && <p role="status">O CSV ou o modelo por bairro está indisponível no servidor.</p>}
      {resultado?.status === "snapshot_mismatch" && <p role="status">O CSV não corresponde à versão usada no treinamento.</p>}
      {resultado?.status === "available" && (
        <>
          <label className="busca-bairro">
            Buscar bairro
            <input type="search" value={busca} onChange={(event) => setBusca(event.target.value)} />
          </label>
          <p role="status">{bairros.length} de {resultado.neighborhoods.length} bairros</p>
          <table className="tabela-bairros">
            <thead><tr><th scope="col">Bairro</th><th scope="col">Score</th></tr></thead>
            <tbody>
              {bairros.map(({ name, score }) => (
                <tr key={name}><th scope="row">{name}</th><td>{formatarScore.format(score)}</td></tr>
              ))}
            </tbody>
          </table>
          <p className="rotulo">Modelo {resultado.version}</p>
        </>
      )}
    </section>
  );
}
