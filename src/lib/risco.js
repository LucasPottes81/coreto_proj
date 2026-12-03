export const NIVEIS = ["Normal", "Atenção", "Alerta", "Crítico"];

export const CLASSE = {
  Normal: "normal",
  Atenção: "atencao",
  Alerta: "alerta",
  Crítico: "critico",
};

export const ACOES = {
  Normal: ["Manter o monitoramento de rotina"],
  Atenção: ["Vistoriar encostas e canaletas", "Revisar pontos de acúmulo de lixo"],
  Alerta: [
    "Colocar lonas protetoras nas encostas expostas",
    "Desobstruir canaletas e drenagens",
    "Deixar equipes de campo em prontidão",
  ],
  Crítico: [
    "Emitir alerta preventivo de evacuação",
    "Enviar equipes de campo antes do pico da chuva",
    "Isolar áreas com rachaduras e cortes no terreno",
  ],
};

export function nivelDe(saturacao) {
  if (saturacao >= 80) return "Crítico";
  if (saturacao >= 60) return "Alerta";
  if (saturacao >= 40) return "Atenção";
  return "Normal";
}

// Simulação: a chuva extra (mm) aumenta a saturação, mais forte onde o setor é mais vulnerável.
// No projeto real, essa conta vem do modelo de machine learning (via API).
export function calcular(setor, janela, chuvaMm) {
  const extra = (chuvaMm / 3) * setor.vulnerabilidade;
  const saturacao = Math.min(100, Math.round(setor.saturacao[janela] + extra));
  return { sat: saturacao, nivel: nivelDe(saturacao) };
}
