import Monitor from "./components/Monitor.jsx";

export default function App() {
  return (
    <main className="pagina">
      <header className="topo">
        <h1>Risco de deslizamento nos morros do Recife</h1>
        <p>
          O painel cruza a chuva prevista, o tipo de solo, a declividade e as vistorias da Defesa
          Civil para mostrar quais morros pedem ação antes do pico da chuva.
        </p>
      </header>
      <Monitor />
      <footer className="rodape">
        Dados de demonstração. Os níveis mudam conforme a janela de tempo e a chuva simulada.
      </footer>
    </main>
  );
}
