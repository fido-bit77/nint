"""Quien presta por trozos guarda las capas de otros repartos y solo borra lo que llama.cpp guardó por su cuenta."""
import hashlib, json, os, tempfile, time
from pathlib import Path
import nint_trozos as nt, nint_presta as P
from test_trozos import gguf_mini, servidor


def montar(tmp):
    nt.UMBRAL_HUELLA = 1000
    g = tmp / "srv" / "m.gguf"; g.parent.mkdir(); gguf_mini(g)
    s, H = servidor(g.parent)
    url = f"http://127.0.0.1:{s.server_port}/m.gguf"
    m = json.loads(json.dumps(nt.manifiesto({"nombre": "m", "gguf_url": url, "sha256": hashlib.sha256(g.read_bytes()).hexdigest(), "tamaño": g.stat().st_size})))
    return m, H


def como_el_nodo(m, capas, cache, max_gb=30):
    """Los mismos pasos que hace prestar() en modo por trozos antes de abrir el túnel."""
    raros = P.raros_cache(m, capas, cache)
    P.asegurar_propios(m, capas, cache)
    nt.preparar_cache(m, capas, cache)
    P.apuntar_cache(cache, nt.esperados(m, capas))
    P.podar_cache(cache, max_gb, guardar=set(nt.esperados(m, capas)))
    return raros


def test_cambiar_de_parte_no_borra_la_anterior(tmp_path):
    m, H = montar(tmp_path); c = tmp_path / "cache"
    como_el_nodo(m, [0, 1], c)
    capa0 = set(nt.esperados(m, [0, 1]))
    H.servidos = 0; como_el_nodo(m, [1, 3], c)
    assert capa0 <= {p.name for p in c.iterdir()}                   # la capa 0 sigue en disco
    assert P.raros_cache(m, [1, 3], c) == []                         # y no cuenta como fallo de caché
    H.servidos = 0; como_el_nodo(m, [0, 1], c)
    assert H.servidos == 0                                           # vuelve a su parte de antes: no baja nada


def test_lo_que_guarda_llama_se_borra_y_avisa(tmp_path):
    m, _ = montar(tmp_path); c = tmp_path / "cache"
    como_el_nodo(m, [1, 3], c)
    # fallo de caché: le llegan los ceros de una capa que no es suya y llama.cpp los guarda con la huella del hueco
    t0 = next(t for t in nt.de_trozo(m, [0, 1]))
    junk = c / nt.huella_hueco(m["pesos_sha256"], t0["n"], t0["b"]); junk.write_bytes(b"\0" * t0["b"])
    (c / "0123456789abcdef").write_bytes(b"ceros")
    assert sorted(P.raros_cache(m, [1, 3], c)) == sorted([junk.name, "0123456789abcdef"])
    assert not junk.exists()


def test_la_suya_con_otro_tamano_se_borra(tmp_path):
    m, _ = montar(tmp_path); c = tmp_path / "cache"
    como_el_nodo(m, [1, 3], c)
    n = next(iter(nt.esperados(m, [1, 3]))); (c / n).write_bytes(b"corta")
    assert P.raros_cache(m, [1, 3], c) == [n]


def test_cache_de_antes_se_comprueba_una_vez(tmp_path):
    m, H = montar(tmp_path); c = tmp_path / "cache"
    nt.preparar_cache(m, [1, 3], c)                                  # como la versión de antes: sin libro
    malo = sorted(nt.esperados(m, [1, 3]))[0]; b = (c / malo).stat().st_size
    (c / malo).write_bytes(b"\0" * b)                                # mismo tamaño, bytes malos
    assert P.asegurar_propios(m, [1, 3], c) == len(nt.esperados(m, [1, 3])) - 1
    assert not (c / malo).exists()
    H.servidos = 0; nt.preparar_cache(m, [1, 3], c); assert H.servidos == b   # solo vuelve a bajar la mala


def test_huellas_reales_se_guardan(tmp_path):
    m, _ = montar(tmp_path); c = tmp_path / "cache"; c.mkdir()
    t = nt.de_trozo(m, [0, 1])[0]; t["f"] = "00000000000000aa"; (c / t["f"]).write_bytes(b"x" * t["b"])   # bajada en modo normal
    assert P.raros_cache(m, [1, 3], c) == [] and (c / t["f"]).exists()


def test_podar_nunca_borra_la_suya(tmp_path):
    m, _ = montar(tmp_path); c = tmp_path / "cache"
    como_el_nodo(m, [0, 1], c); como_el_nodo(m, [1, 3], c)
    suyas = set(nt.esperados(m, [1, 3])); otras = set(nt.esperados(m, [0, 1]))
    viejo = time.time() - 3600
    for n in otras: os.utime(c / n, (viejo, viejo))
    P.podar_cache(c, 1e-9, guardar=suyas)                            # tope casi cero
    hay = {p.name for p in c.iterdir()}
    assert suyas <= hay and not (otras & hay)


if __name__ == "__main__":
    import sys, traceback
    ok = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try:
                f(Path(tempfile.mkdtemp())); ok += 1; print("OK", k)
            except Exception:
                traceback.print_exc(); print("FALLA", k)
    print(ok, "OK")
