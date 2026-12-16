from dotenv import load_dotenv

try:
    load_dotenv()
except PermissionError:
    # Production hides backend/.env from the code runner (systemd
    # InaccessiblePaths) and supplies the environment itself.
    pass

from app.factory import build_app  # noqa: E402

app = build_app()
