from datetime import datetime
from zoneinfo import ZoneInfo
import discord
from discord import app_commands
from discord.ext import commands
import random
import json
import os


class DiscussionBot(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.dict_file = 'data/dictionnary.json'
        
        # Charger le dictionnaire
        self.load_dictionary()
        
        print(f"✓ Module Discussion initialisé avec {len(self.responses)} réponses")
    
    def load_dictionary(self):
        """Charge le dictionnaire depuis dictionnary.json"""
        try:
            if not os.path.exists(self.dict_file):
                print(f"⚠  Fichier {self.dict_file} introuvable, création...")
                self.create_default_dictionary()
            
            with open(self.dict_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.responses = data.get('responses', {})
                self.error_message = data.get('error_message', 'Désolé, je ne comprends pas.')
                self.timezone = data.get('timezone', 'Europe/Paris')
            
            print(f"✓ Dictionnaire chargé: {len(self.responses)} réponses disponibles")
            
        except Exception as e:
            print(f"✗ Erreur lors du chargement du dictionnaire: {e}")
            # Fallback: dictionnaire minimal
            self.responses = {
                "salut": "Salut ! 👋",
                "ping": "Pong ! 🏓"
            }
            self.error_message = "Erreur de chargement du dictionnaire."
            self.timezone = "Europe/Paris"
    
    def create_default_dictionary(self):
        """Crée un dictionnaire par défaut"""
        default_dict = {
            "responses": {
                "salut": "Salut ! Ça va toi ? 😏",
                "ping": "Pong ! 🏓",
                "merci": "De rien ! ❤️"
            },
            "error_message": "Désolé, essaie de reformuler ta demande.",
            "timezone": "Europe/Paris",
            "version": "1.0"
        }
        
        os.makedirs(os.path.dirname(self.dict_file), exist_ok=True)
        
        with open(self.dict_file, 'w', encoding='utf-8') as f:
            json.dump(default_dict, f, indent=2, ensure_ascii=False)
        
        print("✓ Dictionnaire par défaut créé")
    
    def reload_dictionary(self):
        """Recharge le dictionnaire (utile pour les mises à jour à chaud)"""
        print("🔄 Rechargement du dictionnaire...")
        self.load_dictionary()
    
    def get_current_time(self):
        """Récupère l'heure actuelle selon le fuseau horaire configuré"""
        try:
            tz = ZoneInfo(self.timezone)
            now = datetime.now(tz)
            return now.strftime("%H:%M")
        except Exception as e:
            print(f"✗ Erreur récupération heure: {e}")
            return datetime.now().strftime("%H:%M")
    
    @commands.hybrid_command(
    name="write",
    description="Le bot répond à une question ou un message simple"
)
    @app_commands.describe(message="La question ou le message à envoyer au bot")
    async def write(self, ctx: commands.Context, *, message: str):
        """Commande principale de discussion"""
        try:
            msg = message.strip().lower()

            # ── Cas spécial : aide complète ──
            if msg in ("help", "aide", "commands", "liste", "list"):
                embed = discord.Embed(
                    title="📖 Toutes les réponses disponibles",
                    description=f"Total : **{len(self.responses)}** réponses",
                    color=discord.Color.from_rgb(88, 101, 242)  # couleur un peu discord-like
                )
            
                # On trie pour que ce soit plus lisible
                for trigger in sorted(self.responses.keys()):
                    response = self.responses[trigger]
                    # On coupe si trop long (évite de dépasser la limite field)
                    value = (response[:400] + "...") if len(response) > 400 else response
                    embed.add_field(
                        name=f"→ {trigger}",
                        value=value,
                        inline=False
                    )

            # ── Comportement normal ──
            response = self.responses.get(msg)
            if response:
                if "{heure}" in response:
                    heure = self.get_current_time()
                    final_response = response.format(heure=heure)
                else:
                    final_response = response
                
                await ctx.send(final_response)
                print(f"✓ /write: Réponse trouvée pour '{msg}'")
            else:
                # ton ancien message d'erreur avec exemples...
                available = "\n".join(f"• {key}" for key in sorted(self.responses.keys())[:20])
                if len(self.responses) > 20:
                    available += f"\n... et {len(self.responses) - 20} autres"
                
                error_msg = f"{self.error_message}\n\n**Exemples de commandes reconnues:**\n{available}"
                await ctx.send(error_msg, ephemeral=True)
                print(f"⚠ /write: Aucune réponse pour '{msg}'")

        except Exception as e:
            print(f"✗ Erreur dans /write: {e}")
            await ctx.send("❌ Une erreur s'est produite.", ephemeral=True)
    
    @commands.hybrid_command(
        name="reload_dict",
        description="Recharge le dictionnaire (admin seulement)"
    )
    @commands.has_permissions(administrator=True)
    async def reload_dict(self, ctx: commands.Context):
        """Recharge le dictionnaire de réponses"""
        
        try:
            old_count = len(self.responses)
            self.reload_dictionary()
            new_count = len(self.responses)
            
            await ctx.send(
                f"✅ Dictionnaire rechargé !\n"
                f"📊 Anciennes réponses: {old_count}\n"
                f"📊 Nouvelles réponses: {new_count}",
                ephemeral=True
            )
            
            print(f"✓ Dictionnaire rechargé: {old_count} → {new_count} réponses")
        
        except Exception as e:
            print(f"✗ Erreur reload_dict: {e}")
            await ctx.send("❌ Erreur lors du rechargement.", ephemeral=True)
    
    @commands.hybrid_command(
        name="add_response",
        description="Ajoute une nouvelle réponse au dictionnaire (admin seulement)"
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        trigger="Le mot/phrase qui déclenche la réponse",
        response="La réponse à donner"
    )
    async def add_response(self, ctx: commands.Context, trigger: str, *, response: str):
        """Ajoute une nouvelle réponse au dictionnaire"""
        
        try:
            trigger_lower = trigger.strip().lower()
            
            # Charger le fichier JSON
            with open(self.dict_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Ajouter la réponse
            data['responses'][trigger_lower] = response
            
            # Sauvegarder
            with open(self.dict_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            # Recharger
            self.reload_dictionary()
            
            await ctx.send(
                f"✅ Réponse ajoutée !\n"
                f"🔑 Trigger: `{trigger_lower}`\n"
                f"💬 Réponse: {response}",
                ephemeral=True
            )
            
            print(f"✓ Réponse ajoutée: '{trigger_lower}' → '{response[:50]}'")
        
        except Exception as e:
            print(f"✗ Erreur add_response: {e}")
            await ctx.send("❌ Erreur lors de l'ajout.", ephemeral=True)
    
    @commands.hybrid_command(
        name="remove_response",
        description="Supprime une réponse du dictionnaire (admin seulement)"
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(trigger="Le mot/phrase à supprimer")
    async def remove_response(self, ctx: commands.Context, trigger: str):
        """Supprime une réponse du dictionnaire"""
        
        try:
            trigger_lower = trigger.strip().lower()
            
            # Charger le fichier JSON
            with open(self.dict_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if trigger_lower in data['responses']:
                # Supprimer la réponse
                removed = data['responses'].pop(trigger_lower)
                
                # Sauvegarder
                with open(self.dict_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                
                # Recharger
                self.reload_dictionary()
                
                await ctx.send(
                    f"✅ Réponse supprimée !\n"
                    f"🔑 Trigger: `{trigger_lower}`\n"
                    f"💬 Ancienne réponse: {removed}",
                    ephemeral=True
                )
                
                print(f"✓ Réponse supprimée: '{trigger_lower}'")
            else:
                await ctx.send(f"❌ Aucune réponse trouvée pour `{trigger_lower}`", ephemeral=True)
                print(f"⚠  Tentative de suppression d'une réponse inexistante: '{trigger_lower}'")
        
        except Exception as e:
            print(f"✗ Erreur remove_response: {e}")
            await ctx.send("❌ Erreur lors de la suppression.", ephemeral=True)
    
    @commands.hybrid_command(
        name="list_responses",
        description="Liste toutes les réponses disponibles"
    )
    async def list_responses(self, ctx: commands.Context):
        """Liste toutes les réponses du dictionnaire"""
        
        try:
            # Créer un embed avec toutes les réponses
            embed = discord.Embed(
                title="📚 Dictionnaire de Réponses",
                description=f"Total: {len(self.responses)} réponses disponibles",
                color=discord.Color.blue()
            )
            
            # Limiter l'affichage à 25 réponses (limite des fields Discord)
            responses_list = list(self.responses.items())[:25]
            
            for trigger, response in responses_list:
                # Limiter la longueur de la réponse affichée
                display_response = response[:50] + "..." if len(response) > 50 else response
                embed.add_field(
                    name=f"🔑 {trigger}",
                    value=f"💬 {display_response}",
                    inline=False
                )
            
            if len(self.responses) > 25:
                embed.set_footer(text=f"Et {len(self.responses) - 25} autres réponses...")
            
            await ctx.send(embed=embed, ephemeral=True)
            print(f"✓ Liste des réponses affichée pour {ctx.author}")
        
        except Exception as e:
            print(f"✗ Erreur list_responses: {e}")
            await ctx.send("❌ Erreur lors de l'affichage.", ephemeral=True)
    
    @commands.hybrid_command(
        name="bac",
        description="Jeu du petit bac - tire une lettre aléatoire"
    )
    async def bac(self, ctx: commands.Context):
        """Tire une lettre aléatoire pour le jeu du petit bac"""
        
        try:
            lettre = random.choice([
                "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", 
                "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", 
                "U", "V", "W", "X", "Y", "Z"
            ])
            
            await ctx.send(f"🎲 **{ctx.author.mention} Vous devez jouer avec la lettre : {lettre}**\nBonne chance ! 🍀")
            print(f"✓ /bac: Lettre '{lettre}' tirée pour {ctx.author}")
        
        except Exception as e:
            print(f"✗ Erreur bac: {e}")
            await ctx.send("❌ Erreur lors du tirage de la lettre.", ephemeral=True)


async def setup(bot):
    """Setup du module"""
    await bot.add_cog(DiscussionBot(bot))
    print("✓ Module Discussion chargé et prêt")