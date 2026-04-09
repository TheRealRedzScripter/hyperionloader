import discord
from discord import app_commands
from discord.ext import commands

class JoinCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="join", description="Rejoint le canal vocal de l'utilisateur.")
    async def join(self, interaction: discord.Interaction):
        # Vérifie si l'utilisateur est dans un canal vocal
        if not interaction.user.voice or not interaction.user.voice.channel:
            await interaction.response.send_message("Tu dois être dans un canal vocal pour que je puisse te rejoindre !", ephemeral=True)
            return

        # Rejoint le canal vocal
        channel = interaction.user.voice.channel
        try:
            await channel.connect()
            await interaction.response.send_message("J'ai rejoint le canal vocal !", ephemeral=True)
        except discord.ClientException:
            await interaction.response.send_message("Je suis déjà connecté à un canal vocal !", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"Erreur lors de la connexion : {str(e)}", ephemeral=True)

async def setup(bot):
    await bot.add_cog(JoinCog(bot))