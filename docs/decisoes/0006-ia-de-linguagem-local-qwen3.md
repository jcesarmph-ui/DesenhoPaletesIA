# ADR 0006 — IA de linguagem local: Ollama com o modelo qwen3:4b

- **Situação:** aceita
- **Data:** 2026-12-04

## Contexto

A conversa com a IA (Etapa 6) precisa entender frases do dia a dia ("está reforçado demais",
"coloca outra encostada") e transformá-las em ajustes da proposta ou numa regra para o manual.
Tudo de graça e no próprio computador (ADR 0001). O computador de uso é um notebook comum, sem
placa de vídeo dedicada (processador de 2 núcleos, 16 GB de memória).

## Decisão

- **Ollama** roda o modelo no computador; o programa fala com ele pelo endereço local, só com
  a biblioteca padrão do Python (nenhuma dependência nova).
- A IA responde num **formulário fixo** (JSON Schema): resposta, madeiras, reforço, juntas e
  regra (ou nada). O programa confere tudo e corta números fora da faixa.
- **Modelo qwen3:4b**, escolhido num teste com 8 frases do dia a dia, escritas diferentes dos
  exemplos das instruções (`servicos/comparar_ia.py`):

  | Modelo | Acertos | Tempo por resposta |
  |---|---|---|
  | gemma3:4b | 6 de 8 | ~34 s |
  | **qwen3:4b** (sem "pensar alto") | **8 de 8** | **~18 s** |

- Ajustes que vieram dos testes:
  - vai para a IA **só a frase nova** (o que já foi dito entra como resumo): com a conversa
    inteira, o modelo repetia a resposta anterior e somava o ajuste de novo;
  - frase com cara de regra geral ("toda", "sempre", "acima de"…) sem regra sugerida → uma
    **segunda pergunta só sobre a regra** (o modelo pequeno às vezes esquece no meio dos ajustes);
  - do manual vão só os **títulos** das regras (o texto inteiro somaria ~12 s por resposta);
  - um exemplo de regra nas instruções **piorou** o acerto (8 → 7): ficou de fora.
- A regra sugerida **nunca entra sozinha** no manual: a pessoa aprova.

## Consequências

- Respostas em 15 a 50 s neste computador; a tela não congela (a IA responde em segundo plano).
- O modelo pode ser trocado sem mexer no programa (arquivo `ia_modelo.txt` na pasta de dados);
  o teste das 8 frases mede o novo antes de trocar.
