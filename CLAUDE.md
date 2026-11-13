# DesenhoPaletesIA — regras do projeto

Projeto de **estudo e uso na empresa**: uma **rede neural** que, recebendo as dimensões de um
material, **propõe o desenho do palete** (para o ZWCAD) e **aprende com o uso** — a pessoa aponta o
que não faz sentido ou o que deu problema, e a próxima proposta já sai melhor. Repositório
**privado** por enquanto (`jcesarmph-ui/DesenhoPaletesIA`). Parente do **CalculoPaletes** (a
calculadora de palete e chapa).

O padrão geral (idioma, Git, README, versão, visual) está no `CLAUDE.md` do usuário; aqui fica só o
que é deste projeto. A ideia original, com as palavras do usuário, está em
`claude-config/ideias/palete-desenho-com-ia.md` (repositório privado).

## Regras
- **Nunca** versionar desenho real, dimensão real de material, nome de cliente/material, instrução
  interna ou modelo treinado com dados reais (ADR 0002). Reais só em `dados/` (fora do Git).
- **De graça e local**: rede neural em scikit-learn ou PyTorch, leitura do DXF com `ezdxf`;
  nenhuma IA paga, nada sai do computador (ADR 0001).
- O usuário quer **aprender**: explicar cada passo (o porquê), uma etapa por vez.
- Testes com desenhos/materiais **fictícios** gerados pelo próprio projeto.
- README: hoje privado, mas escrito como mostruário (sem "como rodar"), no estilo dos outros.
- **Perguntar sempre** as regras de negócio do palete (garfo, ponte rolante, reforços…): o
  conhecimento está na cabeça do usuário e nos desenhos — nunca supor.

## Roteiro (proposta; cada etapa = branch + PR; versão 0.MENOR = etapa)
0. Fundação — pasta, `.venv`, Git, repositório privado, README, ADRs.
1. **Ler o arquivo do ZWCAD** (DXF): inventário dos desenhos (peças, cotas, textos, camadas,
   blocos) + imagem de cada um; lista de dúvidas para o usuário.
2. **Manual vivo de regras**: cada aprendizado vira regra escrita (o quê, por quê, data, exemplo)
   num banco SQLite; consultar e editar pela tela.
3. **Base de exemplos** (material → palete) tirada dos desenhos + gerador de exemplos fictícios.
4. **Rede neural** que propõe a composição/medidas do palete; medir treino × teste.
5. **Gerar o desenho** (DXF) para abrir no ZWCAD.
6. **Conversa e aprendizado com o uso**: a pessoa aponta o problema → vira regra/correção →
   retreino.

## Onde paramos
- **2026-11-13**: projeto criado (etapa 0). O usuário vai colocar em `dados/` um arquivo do ZWCAD
  com várias informações e instruções sobre desenhos de palete; pedir também uma cópia em **DXF**
  (Arquivo → Salvar como → DXF), porque o DWG é fechado.
