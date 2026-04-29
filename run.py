"""
Point d'entrée de l'application AgroData.
Usage : python run.py  (dev)
        gunicorn "run:app" (prod)
"""
import os
from app import create_app

app = create_app()

if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    port = int(os.environ.get("PORT", 5000))
    print(f"🌾 AgroData démarré sur http://localhost:{port}")
    app.run(debug=debug, host="0.0.0.0", port=port)
