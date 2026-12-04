# ADR 0005 — Ciclo de aprendizado: ajustes na proposta e retreino a cada aprovação

- **Situação:** aceita
- **Data:** 2026-12-04

## Contexto

A rede (ADR 0004) acerta bem mais que as regras, mas ainda erra; e o jeito de fazer palete muda
com o tempo (palete que quebra ganha reforço, palete reforçado demais gasta madeira à toa).
Esperar acumular centenas de desenhos novos para melhorar a rede seria lento demais.

## Decisão

- A proposta ganha **ajustes de um clique**: + / − madeira de cima (por pilha, quando há
  várias), + / − reforço e **duas madeiras juntas entre pilhas** (o padrão é uma madeira no
  meio, centrada na divisa, como nos desenhos da empresa).
- "+ reforço" escolhe o próximo padrão de reforço que gasta **mais madeira naquele palete**
  (e "−", o que gasta menos); padrões que dariam o mesmo palete são pulados, para todo clique
  mudar alguma coisa.
- Ao **gerar o desenho**, o palete aprovado é guardado (`aprovados.csv`, nas colunas da base,
  com quem, quando e os ajustes) e a rede é **retreinada na hora** (cerca de 7 s), com os
  desenhos antigos + os aprovados.
- Cada aprovado conta **5 vezes** no treino: é a decisão mais nova e conferida por uma pessoa;
  sem peso, 1 exemplo no meio de ~340 quase não mudaria a rede.
- Os aprovados ficam fora do GitHub, como toda medida real (ADR 0002).

## Consequências

- A cada desenho aprovado a próxima proposta parecida já sai mais perto do que a pessoa quer.
- Um ajuste errado também ensina: por isso o ajuste é sempre de quem aprova o desenho, e a
  mesma revisão gerada de novo substitui a aprovação anterior.
- O peso 5 é um ponto de partida; pode ser revisto quando houver muitos aprovados.
