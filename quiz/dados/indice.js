// Módulos e quizzes do site. Este arquivo é a "vitrine": o site monta a página inicial a partir dele.
//
// Módulo novo: acrescente um item em QUIZ_MODULOS.
// Aula nova: crie dados/aula-NN.js (ou mNN-aula-NN.js) e acrescente uma linha em QUIZ_INDICE com
//   id       → o mesmo id usado em window.QUIZ["..."] no arquivo da aula (e no link ?aula=ID)
//   modulo   → id do módulo em QUIZ_MODULOS
//   aula     → número da aula dentro do módulo
//   arquivo  → nome do arquivo em dados/
//   titulo   → "Aula N · Nome da aula"
//   perguntas→ quantidade de perguntas
// Aula ainda não publicada: use em_breve: true e NÃO coloque o arquivo (o card aparece trancado).
window.QUIZ_MODULOS = [
  {
    id: "01",
    titulo: "Analytics Engineering com Databricks",
    resumo: "Do pedido vago do negócio a uma tabela com regra escrita, testes que provam a regra e acesso controlado de verdade.",
    quando: "Novembro/2026",
    certificacao: "Data Analyst Associate",
    url: "https://github.com/Jennifer-Maia/trilha-databricks-aulas/tree/main/modulo-01-analytics-engineering",
  },
  {
    id: "02",
    titulo: "Por que minha tabela ficou lenta e cara?",
    resumo: "Por dentro da tabela Delta: medir a lentidão, arrumar com números, saber quanto custa e descobrir quando quebrou.",
    quando: "Dezembro/2026",
    certificacao: "Data Engineer Associate",
    url: "https://github.com/Jennifer-Maia/trilha-databricks-aulas/tree/main/modulo-02-delta-performance-custo",
  },
];

window.QUIZ_INDICE = [
  { id: "01", modulo: "01", aula: 1, arquivo: "aula-01.js", titulo: "Aula 1 · O pedido virou regra", perguntas: 10 },
  { id: "02", modulo: "01", aula: 2, arquivo: "aula-02.js", titulo: "Aula 2 · Ingerindo uma API de verdade", perguntas: 10 },
  { id: "03", modulo: "01", aula: 3, arquivo: "aula-03.js", titulo: "Aula 3 · Transformação com regra rastreável", perguntas: 15 },
  { id: "04", modulo: "01", aula: 4, arquivo: "aula-04.js", titulo: "Aula 4 · Testes que provam a regra", perguntas: 16 },
  { id: "05", modulo: "01", aula: 5, arquivo: "aula-05.js", titulo: "Aula 5 · Governança que protege de verdade", perguntas: 13 },
  { id: "06", modulo: "01", aula: 6, arquivo: "aula-06.js", titulo: "Aula 6 · Validar o consumo e publicar", perguntas: 10 },
  { id: "m2-01", modulo: "02", aula: 1, arquivo: "m02-aula-01.js", titulo: "Aula 1 · Por dentro da tabela", perguntas: 10 },
  { id: "m2-02", modulo: "02", aula: 2, arquivo: "m02-aula-02.js", titulo: "Aula 2 · Arrumar e medir", perguntas: 10 },
  { id: "m2-03", modulo: "02", aula: 3, arquivo: "m02-aula-03.js", titulo: "Aula 3 · Quanto custa e quando quebra", perguntas: 12 },
  { id: "m2-04", modulo: "02", aula: 4, arquivo: "m02-aula-04.js", titulo: "Aula 4 · Um pipeline de respeito", perguntas: 13 },
];
