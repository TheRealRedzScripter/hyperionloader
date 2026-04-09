import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import re  # Ajouté pour valider les noms
from cryptography.fernet import Fernet
from datetime import datetime

# Config
NOTES_FILE = "data/notes.json"
ADMIN_CODE = "091216"  # Ton code secret !
ENCRYPT_KEY = Fernet.generate_key()  # Génère une clé (en prod, stocke-la sécurisé ! Pour démo, on la regen à chaque run)

class Notes(commands.Cog):
    """Système de notes sécurisées avec MDP et code admin"""

    def __init__(self, bot):
        self.bot = bot
        self.notes = self.load_notes()
        self.cipher = Fernet(ENCRYPT_KEY)  # Pour chiffrer les notes

    def load_notes(self):
        if os.path.exists(NOTES_FILE):
            with open(NOTES_FILE, 'r') as f:
                return json.load(f)
        return {}  # {note_name: {"text": encrypted_text, "mdp": mdp, "creator": user_id, "date": iso_date}}

    def save_notes(self):
        with open(NOTES_FILE, 'w') as f:
            json.dump(self.notes, f, indent=2)

    @app_commands.command(name="note", description="Créer une note sécurisée avec nom personnalisé")
    @app_commands.describe(text="Le texte de la note", mdp="Mot de passe pour la note", name="Nom personnalisé (optionnel, alphanum + -_ )")
    async def create_note(self, interaction: discord.Interaction, text: str, mdp: str, name: str = None):
        # Valider le nom si fourni (alphanum + tirets/underscores, 3-50 chars)
        if name:
            if not re.match(r'^[a-zA-Z0-9_-]{3,50}$', name):
                return await interaction.response.send_message("❌ Nom invalide ! Utilise lettres/chiffres/tirets/underscores (3-50 chars).", ephemeral=True)
            if name in self.notes:
                return await interaction.response.send_message("❌ Ce nom existe déjà ! Choisis-en un autre.", ephemeral=True)
        else:
            # Fallback auto-numéro si pas de name
            auto_id = 1
            while str(auto_id) in self.notes:
                auto_id += 1
            name = str(auto_id)

        encrypted_text = self.cipher.encrypt(text.encode()).decode()
        self.notes[name] = {
            "text": encrypted_text,
            "mdp": mdp,
            "creator": interaction.user.id,
            "date": datetime.now().isoformat()
        }
        self.save_notes()
        await interaction.response.send_message(f"✅ Note '{name}' créée ! MDP: {mdp} (garde-le secret !)", ephemeral=True)

    @app_commands.command(name="lnote", description="Lister ou voir une note avec MDP ou code admin")
    @app_commands.describe(note_name="Nom de la note (vide pour liste)", mdp="MDP de la note ou code admin (091216)")
    async def list_or_view_note(self, interaction: discord.Interaction, note_name: str = None, mdp: str = None):
        if not mdp:
            return await interaction.response.send_message("❌ Fournis un MDP ou le code admin !", ephemeral=True)
        
        embed = discord.Embed(title="📝 Système de Notes", color=discord.Color.blue())
        
        if note_name:  # Voir une note spécifique
            if note_name not in self.notes:
                return await interaction.response.send_message("❌ Note introuvable !", ephemeral=True)
            note = self.notes[note_name]
            if mdp == note["mdp"] or mdp == ADMIN_CODE:
                decrypted_text = self.cipher.decrypt(note["text"].encode()).decode()
                embed.add_field(name=f"Note '{note_name}'", value=decrypted_text, inline=False)
                embed.set_footer(text=f"Créée par {note['creator']} le {note['date']}")
            else:
                return await interaction.response.send_message("❌ MDP incorrect !", ephemeral=True)
        else:  # Lister toutes (seulement avec code admin)
            if mdp != ADMIN_CODE:
                return await interaction.response.send_message("❌ Code admin requis pour lister tout !", ephemeral=True)
            if not self.notes:
                embed.description = "Aucune note créée pour l'instant !"
            for nname, note in self.notes.items():
                embed.add_field(name=f"Note '{nname}'", value=f"Créée le {note['date']} (MDP requis pour voir)", inline=False)
        
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="delnote", description="Supprimer une note (admin only)")
    @app_commands.describe(note_name="Nom de la note", code="Code admin (091216)")
    async def delete_note(self, interaction: discord.Interaction, note_name: str, code: str):
        if code != ADMIN_CODE:
            return await interaction.response.send_message("❌ Code admin incorrect !", ephemeral=True)
        if note_name in self.notes:
            del self.notes[note_name]
            self.save_notes()
            await interaction.response.send_message(f"✅ Note '{note_name}' supprimée !", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Note introuvable !", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Notes(bot))