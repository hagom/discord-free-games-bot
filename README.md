# Discord Free Games Bot (Epic Games & Steam)

Notificador automático y gratuito que revisa cada 2 horas los juegos gratis por tiempo limitado en **Epic Games Store** y **Steam** (vía [GamerPower API](https://www.gamerpower.com/api-read)) y publica tarjetas (embeds) en tu canal de Discord usando **GitHub Actions + Webhooks**, sin necesidad de pagar ni mantener un servidor 24/7.

## Cómo funciona

1. El workflow `.github/workflows/notify-free-games.yml` se ejecuta automáticamente cada 2 horas (`cron: "15 */2 * * *"`), o de forma manual desde la pestaña **Actions**.
2. El script consulta los giveaways activos de tipo `game` para Epic Games Store y Steam.
3. Compara los IDs obtenidos con `data/sent_games.json` para ignorar juegos ya anunciados.
4. Envía un embed a Discord con título, descripción, tienda, valor original, fecha límite, imagen y enlace directo para reclamarlo.
5. Si hubo envíos nuevos, GitHub Actions actualiza `data/sent_games.json` mediante un commit automático (`[skip ci]`).

## Requisitos previos (pasos manuales para activarlo)

1. **Crear el Webhook en Discord:**
   - Abre tu servidor de Discord y ve a **Configuración del canal** (en el canal donde quieres recibir las alertas) → **Integraciones** → **Webhooks** → **Nuevo Webhook**.
   - Ponle nombre/avatar si quieres y haz clic en **Copiar URL de Webhook**.
2. **Configurar el Secret en GitHub:**
   - En tu repositorio en GitHub ve a **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
   - Nombre: `DISCORD_WEBHOOK_URL`
   - Valor: pega la URL del Webhook que copiaste.
3. *(Opcional)* **Mencionar un rol de Discord en cada alerta:**
   - Activa el **Modo Desarrollador** en Discord (*Ajustes de usuario → Avanzado*).
   - Haz clic derecho sobre el rol que quieres avisar → **Copiar ID del rol**.
   - Crea otro secret en GitHub llamado `DISCORD_MENTION_ROLE_ID` con ese ID numérico.
4. **Verificar permisos de escritura para Actions:**
   - En GitHub ve a **Settings** → **Actions** → **General** → sección **Workflow permissions**.
   - Confirma que **Read and write permissions** esté habilitado (el workflow ya declara `permissions: contents: write`, pero algunas cuentas/organizaciones restringen el permiso por defecto).
5. **Hacer la primera prueba manual:**
   - Ve a la pestaña **Actions** → selecciona **Notify Free Games** → **Run workflow**.
   - Puedes probar primero marcando `dry_run = true` (solo muestra los juegos en el log) y luego ejecutarlo con `dry_run = false` para recibir las primeras alertas en tu canal de Discord.

## Uso local

Requisitos: Python `>= 3.11` y [`uv`](https://docs.astral.sh/uv/) (o simplemente Python estándar para ejecutar el módulo directamente).

```bash
# 1. Instalar dependencias de desarrollo (pytest y ruff)
uv sync

# 2. Probar consulta en vivo sin enviar mensajes ni modificar data/sent_games.json
uv run free-games-notify --dry-run

# 3. Ejecutar pruebas y linter
uv run pytest -v
uv run ruff check .
```

Para enviar una alerta desde tu máquina:

```bash
cp .env.example .env
# Edita .env con tu DISCORD_WEBHOOK_URL real
set -a && source .env && set +a
uv run free-games-notify --limit 1
```
