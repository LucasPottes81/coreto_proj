import { useState } from "react";
import Bairros from "./components/Bairros.jsx";
import Monitor from "./components/Monitor.jsx";

export default function App() {
  const [demo, setDemo] = useState(true);

  return (
    <main className="pagina">
      <header className="topo">
        <h1>PreviMorro Recife</h1>
        <p>Explore os setores com os scores históricos do modelo e simule cenários de chuva.</p>
      </header>
      <nav className="segmentado modos" aria-label="Visões do painel">
        <button type="button" aria-pressed={!demo} onClick={() => setDemo(false)}>Modelo por bairro</button>
        <button type="button" aria-pressed={demo} onClick={() => setDemo(true)}>Simulador de setores</button>
      </nav>
      {demo ? <Monitor /> : <Bairros />}
    </main>
  );
}
