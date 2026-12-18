"""Entry point (keeps `python app.py` working). All wiring lives in src/app.py:create_app."""
import logging

from src.app import create_app
from src.config import load_settings

settings = load_settings()
app = create_app(settings)

if __name__ == "__main__":
    logging.getLogger(__name__).info("Servidor iniciado em http://%s:%s", settings.host, settings.port)
    app.run(host=settings.host, port=settings.port, debug=settings.debug)
