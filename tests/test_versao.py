"""Primeiro teste: confere que o pacote abre e tem uma versão no formato MAIOR.MENOR.CORREÇÃO."""

import re

import desenho_paletes


def test_versao_no_formato_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+", desenho_paletes.__version__)
