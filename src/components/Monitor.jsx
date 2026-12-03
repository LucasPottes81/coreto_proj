import { useEffect, useMemo, useState } from "react";
import { SETORES } from "../data/setores.js";
import { ACOES, CLASSE, NIVEIS, calcular } from "../lib/risco.js";
import { buscarSetores } from "../lib/api.js";

// Posição de cada morro no mapa esquemático (o backend não precisa saber disso).
const POSICOES = Object.fromEntries(
  SETORES.map(({ id, cx, cy, rx, ry }) => [id, { cx, cy, rx, ry }])
);

const JANELAS = [
  { id: "h24", rotulo: "24 horas" },
  { id: "h48", rotulo: "48 horas" },
  { id: "h72", rotulo: "72 horas" },
];

export default function Monitor() {
  const [janela, setJanela] = useState("h24");
  const [chuva, setChuva] = useState(0);
  const [filtro, setFiltro] = useState("Todos");
  const [selecionadoId, setSelecionadoId] = useState(SETORES[0].id);

  const [setores, setSetores] = useState(SETORES);
  const [fonte, setFonte] = useState("demo"); // demo | carregando | api | erro

  useEffect(() => {
    if (!import.meta.env.VITE_API_URL) return;
    setFonte("carregando");
    buscarSetores()
      .then((lista) => {
        setSetores(lista.map((s) => ({ ...s, ...POSICOES[s.id] })));
        setSelecionadoId(lista[0]?.id);
        setFonte("api");
      })
      .catch(() => setFonte("erro"));
  }, []);

  const dados = useMemo(
    () => setores.map((s) => ({ ...s, ...calcular(s, janela, chuva) })),
    [setores, janela, chuva]
  );

  const contagem = useMemo(() => {
    const c = { Normal: 0, Atenção: 0, Alerta: 0, Crítico: 0 };
    dados.forEach((d) => (c[d.nivel] += 1));
    return c;
  }, [dados]);

  const visiveis = dados
    .filter((d) => filtro === "Todos" || d.nivel === filtro)
    .sort((a, b) => b.sat - a.sat);

  const selecionado = dados.find((d) => d.id === selecionadoId) ?? dados[0];

  return (
    <>
      <p className={`fonte fonte-${fonte}`} role="status">
        {fonte === "demo" && "Mostrando dados de demonstração."}
        {fonte === "carregando" && "Carregando dados do servidor..."}
        {fonte === "api" && "Dados recebidos do servidor."}
        {fonte === "erro" && "Não foi possível acessar o servidor. Mostrando dados de demonstração."}
      </p>

      <section className="controles" aria-label="Controles do painel">
        <div className="grupo">
          <span className="rotulo" id="lbl-janela">Janela de saturação</span>
          <div className="segmentado" role="group" aria-labelledby="lbl-janela">
            {JANELAS.map((j) => (
              <button
                key={j.id}
                type="button"
                aria-pressed={janela === j.id}
                onClick={() => setJanela(j.id)}
              >
                {j.rotulo}
              </button>
            ))}
          </div>
        </div>

        <div className="grupo grupo-chuva">
          <label className="rotulo" htmlFor="chuva">
            Simular chuva adicional: <strong>{chuva} mm</strong>
          </label>
          <input
            id="chuva"
            type="range"
            min="0"
            max="150"
            step="5"
            value={chuva}
            onChange={(e) => setChuva(Number(e.target.value))}
          />
        </div>

        <div className="grupo">
          <span className="rotulo" id="lbl-filtro">Mostrar</span>
          <div className="segmentado" role="group" aria-labelledby="lbl-filtro">
            {["Todos", ...NIVEIS].map((n) => (
              <button key={n} type="button" aria-pressed={filtro === n} onClick={() => setFiltro(n)}>
                {n}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="resumo" aria-label="Resumo por nível">
        {NIVEIS.map((n) => (
          <div key={n} className={`resumo-item nivel-${CLASSE[n]}`}>
            <span className="resumo-num">{contagem[n]}</span>
            <span>{n}</span>
          </div>
        ))}
      </section>

      <div className="grade">
        <section className="mapa-caixa" aria-label="Mapa esquemático dos morros">
          <svg viewBox="0 0 640 400" className="mapa" role="img" aria-label="Mapa esquemático com os morros coloridos por nível de risco">
            <path
              d="M0 215 C120 190 190 235 300 205 C410 175 500 225 640 195"
              className="rio"
            />
            <text x="470" y="238" className="rio-nome">Rio Capibaribe</text>

            {dados.filter((d) => d.cx !== undefined).map((d) => {
              const fora = filtro !== "Todos" && d.nivel !== filtro;
              const ativo = d.id === selecionado.id;
              return (
                <g
                  key={d.id}
                  className={`morro nivel-${CLASSE[d.nivel]}${ativo ? " ativo" : ""}${fora ? " fora" : ""}`}
                  role="button"
                  tabIndex={0}
                  aria-pressed={ativo}
                  aria-label={`${d.nome}: nível ${d.nivel}, saturação ${d.sat}%`}
                  onClick={() => setSelecionadoId(d.id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setSelecionadoId(d.id);
                    }
                  }}
                >
                  {d.nivel === "Crítico" && (
                    <ellipse cx={d.cx} cy={d.cy} rx={d.rx + 10} ry={d.ry + 10} className="pulso" />
                  )}
                  <ellipse cx={d.cx} cy={d.cy} rx={d.rx} ry={d.ry} className="anel a1" />
                  <ellipse cx={d.cx} cy={d.cy} rx={d.rx * 0.7} ry={d.ry * 0.7} className="anel a2" />
                  <ellipse cx={d.cx} cy={d.cy} rx={d.rx * 0.4} ry={d.ry * 0.4} className="anel a3" />
                  <text x={d.cx} y={d.cy + 6} className="mapa-sat">{d.sat}%</text>
                  <text x={d.cx} y={d.cy + d.ry + 18} className="mapa-nome">{d.nome}</text>
                </g>
              );
            })}
          </svg>
        </section>

        <aside className="detalhe" aria-live="polite">
          <div className="detalhe-topo">
            <h2>{selecionado.nome}</h2>
            <span className={`selo nivel-${CLASSE[selecionado.nivel]}`}>{selecionado.nivel}</span>
          </div>

          <div className="barra" role="img" aria-label={`Saturação do solo: ${selecionado.sat}%`}>
            <div className={`barra-preench nivel-${CLASSE[selecionado.nivel]}`} style={{ width: `${selecionado.sat}%` }} />
          </div>
          <p className="barra-txt">
            Solo {selecionado.sat}% saturado na janela de {JANELAS.find((j) => j.id === janela).rotulo}
          </p>

          <dl className="fatos">
            <div><dt>Solo</dt><dd>{selecionado.solo}</dd></div>
            <div><dt>Declividade</dt><dd>{selecionado.declividade}</dd></div>
            <div><dt>Vistorias da Defesa Civil</dt><dd>{selecionado.vistorias} registradas</dd></div>
          </dl>

          <h3>O que fazer agora</h3>
          <ul className="acoes">
            {ACOES[selecionado.nivel].map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </aside>
      </div>

      <section aria-label="Lista de setores">
        <h2 className="titulo-lista">Setores, do mais ao menos saturado</h2>
        {visiveis.length === 0 ? (
          <p className="vazio">Nenhum setor nesse nível agora. Escolha outro filtro ou aumente a chuva simulada.</p>
        ) : (
          <ul className="lista">
            {visiveis.map((d) => (
              <li key={d.id}>
                <button
                  type="button"
                  className={`item${d.id === selecionado.id ? " ativo" : ""}`}
                  onClick={() => setSelecionadoId(d.id)}
                >
                  <span className="item-nome">{d.nome}</span>
                  <span className="item-barra">
                    <span className={`item-preench nivel-${CLASSE[d.nivel]}`} style={{ width: `${d.sat}%` }} />
                  </span>
                  <span className="item-sat">{d.sat}%</span>
                  <span className={`selo nivel-${CLASSE[d.nivel]}`}>{d.nivel}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
