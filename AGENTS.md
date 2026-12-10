# AGENTS.md

## Objetivo del proyecto

Mantener un servicio ligero, gratuito y sin servidor 24/7 que detecte automáticamente juegos gratis por tiempo limitado (100% de descuento / giveaways de juegos completos) en **Epic Games Store** y **Steam**, y envíe alertas formateadas a un canal de **Discord** mediante Webhooks, evitando notificaciones duplicadas entre ejecuciones.

## Arquitectura y mapa de archivos

```text
.
├── .github/workflows/
│   ├── ci.yml                  # Lint (Ruff) + tests (pytest) en push/PR
│   └── notify-free-games.yml   # Ejecución programada (cada 2h) y manual + persistencia en git
├── data/
│   └── sent_games.json         # Registro persistente de IDs ya notificados en Discord
├── src/free_games_bot/
│   ├── __init__.py             # Versión del paquete
│   ├── config.py               # Endpoints, colores por tienda, User-Agent y rutas por defecto
│   ├── fetcher.py              # Cliente de GamerPower API, normalización y deduplicación
│   ├── state.py                # Lectura/escritura atómica del estado en JSON
│   ├── discord_webhook.py      # Construcción de embeds y envío HTTP con reintentos ante 429
│   └── main.py                 # CLI (--dry-run, --state-file, --limit) y orquestación
└── tests/
    ├── test_fetcher.py
    ├── test_state.py
    ├── test_discord_webhook.py
    └── test_main.py
```

## Principios y restricciones técnicas

1. **Cero dependencias externas en runtime:** el código bajo `src/free_games_bot/` solo debe usar la librería estándar de Python (`urllib`, `json`, `dataclasses`, `pathlib`, `argparse`, `logging`, `time`). Esto permite que el workflow programado se ejecute en segundos sin instalar paquetes. Las herramientas de desarrollo (`pytest`, `ruff`) se gestionan con `uv` en `[dependency-groups].dev`.
2. **Secretos fuera del repositorio:** nunca guardar `DISCORD_WEBHOOK_URL` ni tokens en archivos versionados. Usar variables de entorno localmente y **GitHub Actions Secrets** en producción.
3. **User-Agent explícito:** toda petición HTTP (especialmente hacia Discord Webhooks y GamerPower) debe incluir `User-Agent` definido en `config.py` para evitar bloqueos de Cloudflare (`403` / error `1010`).
4. **Idempotencia y tolerancia a fallos parciales:**
   - Si GamerPower no tiene juegos activos para una tienda y devuelve un objeto JSON (`{"status": 0, ...}`) en lugar de una lista, tratarlo como lista vacía.
   - Si falla una tienda pero la otra responde, continuar enviando las ofertas disponibles.
   - Al enviar múltiples alertas, guardar `data/sent_games.json` dentro de un bloque `try ... finally` siempre que al menos un juego se haya enviado, evitando reenviar los que ya salieron si ocurre un fallo en el siguiente.
   - Respetar rate limits `429` de Discord leyendo `retry_after`.
5. **No contaminar el estado en pruebas:** las pruebas y ejecuciones con `--dry-run` no deben modificar `data/sent_games.json`.

## Comandos de desarrollo

```bash
# Instalar dependencias de desarrollo (pytest, ruff) y crear .venv
uv sync

# Lint y verificación de formato
uv run ruff check .
uv run ruff format --check .

# Ejecutar suite de tests
uv run pytest -v

# Probar consulta en vivo sin enviar nada a Discord ni escribir estado
uv run free-games-notify --dry-run
```

## Guía de extensibilidad

- **Agregar otra tienda (GOG, Prime Gaming, etc.):** añadir el slug de GamerPower en `STORE_ENDPOINTS` y su color hexadecimal en `STORE_COLORS` dentro de `src/free_games_bot/config.py`.
- **Evolucionar a un bot interactivo con comandos (`/gratis`):** reutilizar `fetcher.fetch_all_free_games` y `discord_webhook.build_embed` como capa compartida y añadir un entrypoint separado con `discord.py` sin acoplarlo al runner de Webhooks.
- **Notificar también DLCs o loot:** ajustar el parámetro `type=game` en `STORE_ENDPOINTS` (o eliminar el filtro `type` si se desean `loot` y `beta`).
