# ADR 0004 — Rede neural MLP que corrige as regras escritas

- **Situação:** aceita
- **Data:** 2026-12-04

## Contexto

A base de exemplos tem cerca de 340 desenhos de palete úteis (lado menor ≠ lado maior). As
regras escritas no manual acertam o número das duas madeiras em 60% deles e **não têm
critério para o reforço** (hoje o reforço entra quando um palete quebra). É pouco dado para
uma rede grande, e o projeto precisa rodar de graça, no próprio computador (ADR 0001).

## Decisão

- Rede **MLP** (perceptron de várias camadas) do scikit-learn, uma por resposta: nº de
  madeiras de cima, nº de madeiras de baixo e se leva reforço.
- A rede recebe, além das medidas, **a resposta das regras escritas**. Ela não substitui o
  manual: aprende onde as regras erram e corrige.
- Medição honesta: **validação cruzada em 5 partes, separando pelo código do item** (revisões
  do mesmo item nunca ficam uma no treino e outra no teste, senão a rede "cola").
- A rede só é aceita se passar das regras escritas no teste.
- A rede treinada fica em `dados/` (fora do Git), porque aprendeu com desenhos reais (ADR 0002).

## Consequências

- Rede pequena treina em segundos na CPU; dá para retreinar a cada lição aprendida (Etapa 6).
- Com pouco dado, a nota de teste varia de uma rodada para outra: medir com várias sementes.
- Quando a base crescer (mais desenhos, palete que quebrou), o mesmo código retreina.
