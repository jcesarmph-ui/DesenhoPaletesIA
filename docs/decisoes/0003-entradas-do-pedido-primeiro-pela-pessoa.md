# 0003 — Dados do pedido entram primeiro pela pessoa; a regressão vem depois

- **Data:** 2026-12-04
- **Situação:** aceita

## Contexto

Os desenhos de palete trazem as medidas da chapa, o tamanho do palete, as cotas das madeiras, a
lista de peças (com os reforços) e o peso do próprio palete. **Não trazem o pedido**: o peso total,
em quantos paletes ele foi dividido e em quantas pilhas as chapas foram arrumadas em cada palete.

Essas decisões vêm antes do desenho. Um pedido de 2500 kg, por exemplo, pode virar 3 paletes,
para que nenhum fique pesado demais, comprido demais ou fora do alcance do garfo da empilhadeira.
O objetivo é sempre a carga **mais uniforme possível**, sem um volume com medidas muito
desproporcionais. Os limites matemáticos dessa divisão ainda vão ser levantados.

## Decisão

1. **Primeiro, a pessoa informa** os dados do pedido junto com as medidas da chapa: peso total do
   pedido, quantidade de paletes e quantidade de pilhas (e o que mais for preciso). A rede neural
   propõe o palete a partir disso e entrega o desenho igual aos já existentes.
2. **Depois**, quando o programa já estiver funcionando e a divisão do pedido estiver entendida,
   entra um **modelo de regressão** que devolve esses dados sozinho a partir só do peso total do
   pedido e das medidas da chapa: tamanho do palete, quantidade de pilhas, altura de cada pilha e
   quantidade de paletes.
3. Mais adiante, os dados do pedido podem chegar de forma automática (ex.: de um e-mail do
   Outlook) em vez de digitados.

## Consequências

- A rede da Etapa 4 tem como entrada as medidas da chapa **mais os dados do pedido**. Assim ela
  pode relacionar o reforço ao peso, que é o que faz um palete quebrar.
- Os exemplos tirados dos desenhos precisam desses dados. Parte dos desenhos traz a capacidade
  escrita ("p/ 2500 kg"). Nos outros, o dado é calculado quando possível ou fica em branco.
- As regras de divisão do pedido (limites de peso, de tamanho e do garfo) entram no manual de
  regras assim que forem levantadas.
