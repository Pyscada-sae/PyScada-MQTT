#!/bin/sh
# Prépare le projet PyScada au premier lancement, puis démarre le serveur web.
set -e
PROJECT=/src/project

if [ ! -f "$PROJECT/manage.py" ]; then
    echo "Premier lancement : création du projet PyScada..."

    # 1. Remplir le modèle de réglages fourni par PyScada (comme install_venv.sh)
    rm -rf /tmp/project_template
    cp -r /src/PyScada/tests/project_template /tmp/project_template
    python - <<'PYEOF'
import os
import django
from django.conf import settings
from django.template import Context, Template

settings.configure(TEMPLATES=[{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "OPTIONS": {"string_if_invalid": "{{ %s }}"},
}])
django.setup()

chemin = "/tmp/project_template/project_name/settings.py-tpl"
with open(chemin) as f:
    modele = Template(f.read())
contexte = Context({
    "db_name": os.environ["DB_NAME"],
    "db_user": os.environ["DB_USER"],
    "db_password": os.environ["DB_PASSWORD"],
    "project_root": "/src/project",
    "pyscada_home": "/src/project",
    "log_file_dir": "/src/project/log/",
    "project_admins": "('Admin', 'admin@example.com' )",
    "auto_add_apps": "True",
    "additional_apps": "",
    "additional_settings": "",
})
with open(chemin, "w") as f:
    f.write(modele.render(contexte))
PYEOF

    # 2. Créer le projet Django à partir du modèle
    mkdir -p "$PROJECT/log"
    django-admin startproject PyScadaServer "$PROJECT" --template /tmp/project_template

    # 3. Réglages propres au développement sous Docker
    cat >> "$PROJECT/PyScadaServer/settings.py" <<'SETEOF'

# --- Développement sous Docker ---
DEBUG = True
DATABASES["default"]["HOST"] = "db"
SETEOF

    # 4. Base de données, données de base et compte administrateur
    cd "$PROJECT"
    python manage.py migrate
    python manage.py loaddata color
    python manage.py loaddata units
    python manage.py createsuperuser --noinput || true
fi

cd "$PROJECT"
python manage.py migrate

# Créer les variables des nouveaux capteurs, en arrière-plan
python manage.py decouvrir_capteurs &

# Lancer la collecte des données (le "daemon" PyScada), 20 s après le site web
(sleep 20 && python manage.py pyscada_daemon init && python manage.py pyscada_daemon start) &

exec python manage.py runserver 0.0.0.0:8000
