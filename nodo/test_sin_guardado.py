"""Con el modelo partido, llama-server no guarda el estado entre preguntas (viajaría desde cada prestamista)."""
import re
import unittest
from pathlib import Path

import nint_presta as P


class SinGuardado(unittest.TestCase):
    def test_opciones(self):
        self.assertEqual(P.SIN_GUARDAR, ["--cache-ram", "0", "--ctx-checkpoints", "0"])

    def test_en_todos_los_arranques_del_modelo_partido(self):
        t = Path(P.__file__).read_text(encoding="utf-8")
        arranques = re.findall(r'"--no-webui"(.{0,15})', t)
        self.assertEqual(len(arranques), 2)
        self.assertTrue(all(x.startswith(", *SIN_GUARDAR") for x in arranques), arranques)


if __name__ == "__main__":
    unittest.main()
