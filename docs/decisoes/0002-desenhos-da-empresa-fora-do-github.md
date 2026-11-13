# 0002 — Desenhos e dados da empresa ficam fora do GitHub

**Data:** 2026-11-13 · **Situação:** aceita

## Contexto
O repositório começa **privado**, mas os projetos do autor costumam virar **portfólio público**.
Os desenhos de palete, as dimensões dos materiais, as instruções internas e qualquer modelo
treinado com eles são **dados da empresa**.

## Decisão
- Arquivos reais (`.dwg`, `.dxf`, planilhas, fotos) ficam só na pasta `dados/`, que o Git ignora.
  O `.gitignore` também bloqueia esses tipos de arquivo em qualquer pasta.
- **Modelos treinados** com desenhos reais também ficam fora do Git (`modelos/`).
- Testes e exemplos versionados usam só **dados fictícios** gerados pelo próprio projeto.
- O README mostra o que o programa faz, a tecnologia e os números — **nunca** desenhos reais,
  nomes de materiais ou clientes, nem "como rodar".

## Consequências
- Se o repositório virar público, nada precisa ser apagado do histórico.
- Num PC novo, os dados reais são copiados à mão para `dados/` (não vêm com o `git clone`).
