import { useEffect, useState } from "react";
import { CLASSE, calcular } from "../lib/risco.js";
import { buscarBairros } from "../lib/api.js";

const chave = (nome) => nome.normalize("NFC").trim().toLocaleLowerCase("pt-BR");

// Parâmetros de simulação gerados para qualquer bairro a partir do score histórico (0 a 1).
// Score maior => solo de partida mais saturado e mais sensível à chuva adicional.
function cenarioDoBairro({ score }) {
  const s = Math.min(1, Math.max(0, Number(score) || 0));
  const base = 20 + 50 * s;
  return {
    vulnerabilidade: 0.5 + s,
    saturacao: {
      h24: Math.round(base),
      h48: Math.min(100, Math.round(base + 10)),
      h72: Math.min(100, Math.round(base + 18)),
    },
  };
}
const formato = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 3 });
const janelas = [24, 48, 72];

function MapaBairros({ bairros, selecionado, selecionar }) {
  const longitudes = bairros.map(({ longitude }) => longitude);
  const latitudes = bairros.map(({ latitude }) => latitude);
  const oeste = Math.min(...longitudes);
  const norte = Math.max(...latitudes);
  const largura = (Math.max(...longitudes) - oeste) || 1;
  const altura = (norte - Math.min(...latitudes)) || 1;
  const escala = Math.min(580 / largura, 340 / altura);
  const xInicial = (640 - largura * escala) / 2;
  const yInicial = (400 - altura * escala) / 2;

  return (
    <svg viewBox="0 0 640 400" className="mapa mapa-bairros" aria-label="Mapa esquemático dos centroides dos bairros">
      {bairros.map(({ name, latitude, longitude }) => {
        const ativo = selecionado?.name === name;
        return (
          <circle
            key={name}
            cx={xInicial + (longitude - oeste) * escala}
            cy={yInicial + (norte - latitude) * escala}
            r={ativo ? 9 : 6}
            className={ativo ? "bairro-ponto ativo" : "bairro-ponto"}
            role="button"
            tabIndex={0}
            aria-label={name}
            aria-pressed={ativo}
            onClick={() => selecionar(name)}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                selecionar(name);
              }
            }}
          >
            <title>{name}</title>
          </circle>
        );
      })}
    </svg>
  );
}

export default function Monitor() {
  const [resultado, setResultado] = useState(null);
  const [nome, setNome] = useState("");
  const [busca, setBusca] = useState("");
  const [janela, setJanela] = useState(24);
  const [chuva, setChuva] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    buscarBairros(controller.signal)
      .then(setResultado)
      .catch(() => {
        if (!controller.signal.aborted) setResultado({ status: "error" });
      });
    return () => controller.abort();
  }, []);

  if (!resultado) return <p role="status">Carregando bairros da API…</p>;
  if (resultado.status !== "available") {
    return <p role="status">Não foi possível carregar os bairros e os scores do modelo.</p>;
  }

  const bairros = resultado.neighborhoods;
  const visiveis = bairros.filter((bairro) => chave(bairro.name).includes(chave(busca)));
  const selecionado = visiveis.find((bairro) => bairro.name === nome) ?? visiveis[0];
  const simulado = selecionado && calcular(cenarioDoBairro(selecionado), `h${janela}`, chuva);

  return (
    <>
      <label className="busca-bairro">
        Buscar bairro
        <input type="search" value={busca} onChange={(event) => setBusca(event.target.value)} />
      </label>
      <p role="status">{visiveis.length} de {bairros.length} bairros no simulador</p>
      {selecionado && (
        <>
          <div className="grade">
            <section className="mapa-caixa" aria-label="Mapa dos bairros">
              <MapaBairros bairros={bairros} selecionado={selecionado} selecionar={(bairro) => {
                setBusca("");
                setNome(bairro);
              }} />
              <p className="rotulo">Pontos posicionados pelos centroides do CSV.</p>
            </section>
            <aside className="detalhe" aria-live="polite">
              <h2>{selecionado.name}</h2>
              <section className="score-setor" aria-label="Score histórico do modelo">
                <h3>Score histórico do bairro</h3>
                <p><strong>{formato.format(selecionado.score)}</strong> na escala de 0 a 1</p>
                <p className="rotulo">Presença de registro na base agregada.</p>
              </section>
              {simulado ? (
                <>
                  <h3>Cenário simulado</h3>
                  <div className="segmentado" role="group" aria-label="Janela de simulação">
                    {janelas.map((horas) => (
                      <button key={horas} type="button" aria-pressed={janela === horas} onClick={() => setJanela(horas)}>
                        {horas} h
                      </button>
                    ))}
                  </div>
                  <label className="busca-bairro">
                    Chuva adicional simulada {chuva} mm
                    <input type="range" min="0" max="150" step="5" value={chuva}
                      onChange={(event) => setChuva(Number(event.target.value))} />
                  </label>
                  <p>Saturação simulada de {simulado.sat}%</p>
                  <span className={`selo nivel-${CLASSE[simulado.nivel]}`}>{simulado.nivel}</span>
                </>
              ) : <p>Este bairro ainda não tem parâmetros para simular chuva.</p>}
            </aside>
          </div>
          <section aria-label="Lista de bairros do simulador">
            <h2 className="titulo-lista">Bairros por score histórico</h2>
            <ul className="lista">
              {visiveis.map((bairro) => (
                <li key={bairro.name}>
                  <button type="button" className="item item-bairro" aria-pressed={bairro.name === selecionado.name}
                    onClick={() => setNome(bairro.name)}>
                    <span className="item-nome">{bairro.name}</span>
                    <span>Score {formato.format(bairro.score)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </>
  );
}
