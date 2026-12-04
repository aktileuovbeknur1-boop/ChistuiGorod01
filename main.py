"""Точка входа Android-приложения: запускает сервер, а WebView показывает его."""
import os
from pathlib import Path

# База лежит вне папки с кодом, чтобы не пропасть при обновлении приложения.
data_dir = os.environ.get("ANDROID_PRIVATE", str(Path(__file__).resolve().parent))
os.environ.setdefault("DB_PATH", os.path.join(data_dir, "chistyi_gorod.db"))

import chistyi_gorod as app

app.init_db()
app.ThreadingHTTPServer(("127.0.0.1", 8000), app.App).serve_forever()
