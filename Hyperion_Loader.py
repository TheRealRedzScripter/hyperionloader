import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import asyncio
from datetime import datetime
import binascii
from aiohttp import web

# ╔══════════════════════════════════════════════╗
# ║Hyperion Auto Initializer file/directory paths║
# ╚══════════════════════════════════════════════╝
def hyperion_initialize():
    """Initialise les dossiers et fichiers nécessaires"""
    critical_dirs = ['data', 'data/backups', 'config', 'cogs', 'assets']
    critical_files = ['data/data-log-hyperion.json', 'config/config-hyperion.json']
    needs_init = False
    for directory in critical_dirs:
        if not os.path.exists(directory):
            needs_init = True
            break
    if not needs_init:
        for filepath in critical_files:
            if not os.path.exists(filepath):
                needs_init = True
                break
    if needs_init:
        print("╔═════════════════════════════════╗")
        print("║Initializing Hyperion Auto Loader║")
        print("╚═════════════════════════════════╝")
        for directory in critical_dirs:
            os.makedirs(directory, exist_ok=True)
        default_files = {
            'data/data-log-hyperion.json': [],
            'data/mod-log-hyperion.json': [],
            'data/stats.json': {},
        }
        for filepath, content in default_files.items():
            if not os.path.exists(filepath):
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(content, f, indent=2, ensure_ascii=False)
                print(f" Created: {filepath}")
        print("\nHyperion Auto Loader initialization completed.\n")

hyperion_initialize()

# ╔══════════════════════════════╗
# ║Hyperion Config and File Paths║
# ╚══════════════════════════════╝
CONFIG_PATH = 'config/config-hyperion.json'
DATA_LOG_PATH = 'data/data-log-hyperion.json'

def load_config():
    """Charge ou crée la configuration"""
    default_config = {
        "token": "",
        "python_modules": [],
        "javascript_modules": [],
        "database": {},
        "disabled_modules": []
    }
    if not os.path.exists(CONFIG_PATH):
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(default_config, f, indent=2, ensure_ascii=False)
        return default_config
    try:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Erreur lecture config : {e}")
        return default_config

config = load_config()
TOKEN = config.get('token')

# Flag pour empêcher le double chargement
_modules_already_loaded = False
module_status = {}

# ╔══════════════════╗
# ║Hyperion Utilities║
# ╚══════════════════╝
def save_config():
    """Sauvegarde la configuration"""
    try:
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving config: {e}")

def log_action(action: str, details: dict = None):
    """Log une action"""
    os.makedirs(os.path.dirname(DATA_LOG_PATH), exist_ok=True)
    logs = []
    if os.path.exists(DATA_LOG_PATH):
        try:
            with open(DATA_LOG_PATH, 'r', encoding='utf-8') as f:
                logs = json.load(f)
        except:
            pass
    logs.append({
        'timestamp': datetime.now().isoformat(),
        'action': action,
        'details': details or {}
    })
    try:
        with open(DATA_LOG_PATH, 'w', encoding='utf-8') as f:
            json.dump(logs, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error writing log: {e}")

# ╔═══════════════╗
# ║Hyperion Banner║
# ╚═══════════════╝
def print_banner():
    banner_path = 'BANNER.txt'
    if os.path.exists(banner_path):
        try:
            with open(banner_path, 'r', encoding='utf-8') as f:
                print(f.read())
        except:
            pass
    else:
        print("╔═══════════════════════════════════════════════╗")
        print("║Hyperion - Global Functionnality - 2026 edition║")
        print("╚═══════════════════════════════════════════════╝")

print_banner()

# ╔═══════════════════════╗
# ║Hyperion Initialization║
# ╚═══════════════════════╝
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True
intents.presences = True

bot = commands.Bot(
    command_prefix="!!",
    intents=intents,
    help_command=None,
    case_insensitive=True
)

# ╔════════════════════╗
# ║Hyperion Cogs Loader║
# ╚════════════════════╝
async def load_modules():
    global _modules_already_loaded
    if _modules_already_loaded:
        print("Hyperion Cogs already loaded, skipping...")
        return
    _modules_already_loaded = True
    print("starting module loading...\n")
    for module_name in config.get('python_modules', []):
        if module_name in config.get('disabled_modules', []):
            module_status[module_name] = "DESACTIVATE"
            print(f" {module_name:20} -> DESACTIVED")
            continue
        try:
            await bot.load_extension(f'cogs.{module_name}')
            module_status[module_name] = "LOADED"
            print(f" {module_name:20} -> loaded")
            log_action("module_loaded", {"name": module_name, "status": "success"})
        except Exception as e:
            module_status[module_name] = f"Failled -> {str(e)[:60]}"
            print(f" {module_name:20} -> {e}")
            log_action("module_load_failed", {"name": module_name, "error": str(e)})
    print("\nJavaScript Cogs (not loaded dynamically) :")
    js_modules = config.get('javascript_modules', [])
    if not js_modules:
        print(" No JavaScript modules configured.")
    for module in js_modules:
        path = f'cogs/{module}.js'
        if os.path.exists(path):
            module_status[module] = "JS - Available"
            print(f" {module:20} -> file found")
        else:
            module_status[module] = "JS - Not Found"
            print(f" {module:20} -> file missing")

# ╔═══════════════════╗
# ║Mini API Dashboard║
# ╚═══════════════════╝
API_SECRET = "CHANGEZ_CETTE_CLE_TRES_LONGUE_ET_UNIQUE"  # ← À MODIFIER OBLIGATOIREMENT !

async def api_toggle_module(request):
    try:
        data = await request.json()
    except:
        return web.json_response({"error": "JSON invalide"}, status=400)
    if data.get("secret") != API_SECRET:
        return web.json_response({"error": "Clé API invalide"}, status=401)
    module = data.get("module", "").strip().lower()
    action = data.get("action")
    if not module or action not in ("enable", "disable"):
        return web.json_response({"error": "Paramètres manquants"}, status=400)
    python_modules = config.get("python_modules", [])
    real_module = next((m for m in python_modules if m.lower() == module), None)
    if not real_module:
        return web.json_response({"error": f"Module '{module}' non trouvé"}, status=404)
    cog_path = f"cogs.{real_module}"
    try:
        if action == "disable":
            if real_module in bot.extensions:
                await bot.unload_extension(cog_path)
            status = "désactivé"
        else:
            if real_module not in bot.extensions:
                await bot.load_extension(cog_path)
            status = "activé"
        disabled = config.setdefault("disabled_modules", [])
        if action == "disable" and real_module not in disabled:
            disabled.append(real_module)
        elif action == "enable" and real_module in disabled:
            disabled.remove(real_module)
        save_config()
        log_action("module_toggle_via_api", {"module": real_module, "action": action, "status": status})
        return web.json_response({"status": "success", "message": f"{real_module} → {status} !"})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

async def start_api():
    app = web.Application()
    app.router.add_post("/api/toggle", api_toggle_module)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '127.0.0.1', 8123)
    await site.start()
    print("\n🌐 API active sur http://127.0.0.1:8123/api/toggle")
    print(f" (clé: {API_SECRET[:8]}...)\n")

# ╔═══════════════╗
# ║Hyperion Events║
# ╚═══════════════╝
@bot.event
async def on_ready():
    print(f"\n{'=' * 70}")
    print(f"Logged in as : {bot.user} ({bot.user.id})")
    print(f"Date : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 70}\n")
    await asyncio.sleep(0.3)
    await load_modules()
    print("\nStats of Cogs :")
    for name, status in module_status.items():
        print(f" {status:35} | {name}")
    try:
        synced = await bot.tree.sync()
        print(f"\n{len(synced)} commande slash synchronised")
    except Exception as e:
        print(f"Error synchronisation slash : {e}")
    log_action('bot_started', {'user': str(bot.user)})

# ╔═══════════════════════════════╗
# ║Hyperion Commands Cogs Activate║
# ╚═══════════════════════════════╝
async def module_autocomplete(interaction: discord.Interaction, current: str):
    python_modules = config.get('python_modules', [])
    filtered = [m for m in python_modules if current.lower() in m.lower()]
    return [
        app_commands.Choice(name=module, value=module)
        for module in filtered[:25]
    ]

@bot.tree.command(name="activate", description="Activate or disable a Python module") 
@app_commands.describe(module="Module name", state="Enable or disable")
@app_commands.autocomplete(module=module_autocomplete)
@app_commands.choices(state=[
    app_commands.Choice(name="Enable", value="enable"),
    app_commands.Choice(name="Disable", value="disable")
])
@commands.has_permissions(administrator=True)
async def activate_module(interaction: discord.Interaction, module: str, state: str):
    await interaction.response.defer(ephemeral=True)
    module = module.strip().lower()
    python_modules = [m.lower() for m in config.get('python_modules', [])]

    if module not in python_modules:
        await interaction.followup.send(f"Module '{module}' not found", ephemeral=True)
        return

    disabled = config.setdefault('disabled_modules', [])

    if state == "disable":
        if module not in disabled:
            disabled.append(module)
            new_status = "disabled"
        else:
            await interaction.followup.send(f"{module} already disabled", ephemeral=True)
            return
    else:
        if module in disabled:
            disabled.remove(module)
            new_status = "enabled"
        else:
            await interaction.followup.send(f"{module} already enabled", ephemeral=True)
            return

    save_config()
    emoji = "🟢" if new_status == "enabled" else "🔴"
    await interaction.followup.send(
        f"{emoji} Module **{module}** → **{new_status.upper()}** !\n"
        f"(Restart of the bot required to apply changes)",
        ephemeral=True
    )
    log_action("module_toggle", {"module": module, "state": new_status, "user": str(interaction.user)})

# ╔═════════════╗
# ║Hyperion Load║
# ╚═════════════╝
async def main():
    if not TOKEN:
        print("ERROR : No valid token found !")
        print("Check config/config-hyperion.json → token")
        return
    print("=" * 40)
    print("Token detected")
    print("=" * 40)
    asyncio.create_task(start_api())
    async with bot:
        await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())