// DADOS FICTÍCIOS para demonstração.
// Troque por um fetch() para a API do time de dados quando ela estiver pronta.
// cx, cy, rx, ry: posição e tamanho do morro no mapa esquemático (SVG).
export const SETORES = [
  {
    id: "alto-jose-do-pinho", nome: "Alto José do Pinho",
    cx: 170, cy: 120, rx: 78, ry: 52,
    saturacao: { h24: 52, h48: 66, h72: 78 }, vulnerabilidade: 1.2,
    declividade: "Alta (acima de 30%)", solo: "Argissolo", vistorias: 14,
  },
  {
    id: "morro-da-conceicao", nome: "Morro da Conceição",
    cx: 360, cy: 90, rx: 70, ry: 46,
    saturacao: { h24: 38, h48: 47, h72: 58 }, vulnerabilidade: 0.9,
    declividade: "Média (15% a 30%)", solo: "Argissolo", vistorias: 8,
  },
  {
    id: "passarinho", nome: "Passarinho",
    cx: 520, cy: 150, rx: 66, ry: 50,
    saturacao: { h24: 30, h48: 41, h72: 49 }, vulnerabilidade: 0.8,
    declividade: "Média (15% a 30%)", solo: "Argissolo", vistorias: 6,
  },
  {
    id: "nova-descoberta", nome: "Nova Descoberta",
    cx: 130, cy: 290, rx: 72, ry: 48,
    saturacao: { h24: 58, h48: 71, h72: 83 }, vulnerabilidade: 1.3,
    declividade: "Alta (acima de 30%)", solo: "Argissolo", vistorias: 19,
  },
  {
    id: "alto-do-mandu", nome: "Alto do Mandu",
    cx: 320, cy: 300, rx: 74, ry: 50,
    saturacao: { h24: 44, h48: 55, h72: 64 }, vulnerabilidade: 1.0,
    declividade: "Alta (acima de 30%)", solo: "Argissolo", vistorias: 11,
  },
  {
    id: "linha-do-tiro", nome: "Linha do Tiro",
    cx: 510, cy: 310, rx: 68, ry: 46,
    saturacao: { h24: 24, h48: 33, h72: 39 }, vulnerabilidade: 0.6,
    declividade: "Baixa (até 15%)", solo: "Argissolo", vistorias: 4,
  },
];
