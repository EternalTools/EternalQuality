# Testes do EternalQuality:  python -m unittest discover -s tests -t .
import os
import tempfile

# cache e configuracao dos testes numa pasta propria (nao mexe no ~/.eternalquality de verdade)
os.environ.setdefault("ETERNALQUALITY_DADOS", tempfile.mkdtemp(prefix="eq_testes_dados_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import os

os.environ.setdefault("ETERNALTOOLS_IDIOMA", "pt")          # os testes conferem os textos originais
