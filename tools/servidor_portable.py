"""Servidor de planos para la versión portable (Windows).

Escucha sólo en 127.0.0.1. En el ejecutable empaquetado, los planos generados
se guardan en la carpeta ``output`` junto al propio ejecutable.
"""
from pathlib import Path
import argparse
import socket
import sys

if getattr(sys, "frozen", False):
    BASE = Path(sys.executable).resolve().parent
else:
    BASE = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(BASE))

from api import service  # noqa: E402
from api.app import create_app  # noqa: E402

service.ROOT_DIR = BASE
service.OUTPUT_DIR = BASE / "output"


def puerto_ocupado(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    if puerto_ocupado(args.port):
        print(f"El puerto {args.port} ya está en uso: el servidor de planos probablemente ya está abierto.")
        sys.exit(0)
    service.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Servidor de planos listo en http://127.0.0.1:{args.port}")
    print(f"Planos guardados en: {service.OUTPUT_DIR}")
    print("Deja esta ventana abierta mientras usas Unity; ciérrala para detener el servidor.")
    create_app().run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False)
