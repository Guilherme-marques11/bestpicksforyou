"""Manda um exemplo do post para o webhook da Make, para ela aprender o formato dos dados.

Use quando a Make estiver em "Determine data structure" / "Redetermine data structure"
(ouvindo o webhook). Nada é publicado: a Make só registra os campos.

    pip install requests
    python scripts/ensinar_make.py https://hook.us2.make.com/SEU-WEBHOOK
"""
import sys

import requests

if len(sys.argv) != 2:
    raise SystemExit(__doc__)

imgs = [f"https://go.bestpicksforyou.com/posts/exemplo/{i:02d}.jpg" for i in range(1, 4)]
corpo = {
    "imagens": imgs,
    "ig_files": [{"media_type": "IMAGE", "image_url": u} for u in imgs],
    "fb_photos": [{"type": "url", "url": u} for u in imgs],
    "legenda_instagram": "Exemplo de legenda do Instagram",
    "legenda_facebook": "Exemplo de legenda do Facebook",
    "numeros": [1],
    "criado_em": "2026-01-01T19:07:00-05:00",
}
r = requests.post(sys.argv[1], json=corpo, timeout=30)
print(r.status_code, r.text[:200])
