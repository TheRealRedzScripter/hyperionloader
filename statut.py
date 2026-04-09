import discord
from discord import app_commands
from discord.ext import commands


class Statut(commands.Cog):
    """Gestion du statut/presence du bot (owner only)"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_check(self, interaction: discord.Interaction) -> bool:
        """Réservé au propriétaire du bot uniquement"""
        return await self.bot.is_owner(interaction.user)

    @commands.hybrid_command(name="statut")
    @app_commands.describe(
        status="Statut visible (online, idle, dnd, offline)",
        type_act="Type d'activité",
        name="Texte de l'activité (ex: Blox Fruits)",
        url="Lien twitch/youtube (seulement pour Streaming)"
    )
    @app_commands.choices(
        status=[
            app_commands.Choice(name="online", value="online"),
            app_commands.Choice(name="idle", value="idle"),
            app_commands.Choice(name="dnd", value="dnd"),
            app_commands.Choice(name="offline/invisible", value="offline")
        ],
        type_act=[
            app_commands.Choice(name="Playing", value="playing"),
            app_commands.Choice(name="Watching", value="watching"),
            app_commands.Choice(name="Listening", value="listening"),
            app_commands.Choice(name="Streaming", value="streaming"),
            app_commands.Choice(name="Competing", value="competing")
        ]
    )
    async def statut(
        self,
        interaction: discord.Interaction,
        status: str,
        type_act: str,
        name: str,
        url: str = None
    ):
        """Change le statut et l'activité du bot (owner only)"""

        # Conversion du statut
        status_map = {
            "online": discord.Status.online,
            "idle": discord.Status.idle,
            "dnd": discord.Status.dnd,
            "offline": discord.Status.offline,
        }
        discord_status = status_map.get(status, discord.Status.online)

        # Création de l'activité
        activity = None

        if type_act == "playing":
            activity = discord.Game(name=name)

        elif type_act == "watching":
            activity = discord.Activity(type=discord.ActivityType.watching, name=name)

        elif type_act == "listening":
            activity = discord.Activity(type=discord.ActivityType.listening, name=name)

        elif type_act == "competing":
            activity = discord.Activity(type=discord.ActivityType.competing, name=name)

        elif type_act == "streaming":
            if not url:
                return await interaction.response.send_message(
                    "❌ Pour le mode Streaming, il faut obligatoirement un **url** (twitch/youtube) !",
                    ephemeral=True
                )
            activity = discord.Streaming(name=name, url=url)

        try:
            await self.bot.change_presence(status=discord_status, activity=activity)
            await interaction.response.send_message(
                f"✅ Statut mis à jour !\n"
                f"• Status : **{status}**\n"
                f"• Activité : **{type_act} {name}**"
                + (f"\n• Lien : {url}" if url else ""),
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(f"Erreur : {e}", ephemeral=True)


    @commands.hybrid_command(name="statut_reset")
    async def reset(self, interaction: discord.Interaction):
        """Remet le statut par défaut (online + aucun jeu)"""
        await self.bot.change_presence(status=discord.Status.online, activity=None)
        await interaction.response.send_message("✅ Statut remis à online classique", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Statut(bot))