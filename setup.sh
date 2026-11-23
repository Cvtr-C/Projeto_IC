#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
    echo "Criando ambiente virtual..."
    python3 -m venv .venv
fi

echo "Instalando dependencias..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

echo
echo "Pronto. Para ativar o ambiente: source .venv/bin/activate"

#para rodar
#chmod +x setup.sh
#./setup.sh