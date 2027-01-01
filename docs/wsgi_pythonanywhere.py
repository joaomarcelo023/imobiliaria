from pathlib import Path
import os, sys
from dotenv import load_dotenv

root = Path.home() / "Serra"
sys.path.insert(0, str(root))
load_dotenv(root / ".env")
os.environ["PRODUCAO"] = "1"
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
