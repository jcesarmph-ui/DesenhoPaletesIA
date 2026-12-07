"""Ponto de entrada do programa (e do .exe): python -m desenho_paletes [pasta de dados]."""

import sys

from desenho_paletes.app import main

sys.exit(main(sys.argv))
