import discord
from discord import app_commands
from discord.ext import commands
import random


class TestGame(commands.Cog):
    """Module de test pour commandes prefix + hybrid"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="pileouface", aliases=["pof", "coin"])
    async def pile_ou_face(self, ctx: commands.Context):
        """Lance une pièce : pile ou face"""
        resultat = random.choice(["Pile !", "Face !"])
        await ctx.send(f"**{ctx.author.mention} lance la pièce...**\n🎲 Résultat : **{resultat}** !")

    @commands.hybrid_command(name="dé", aliases=["de", "dice"], with_app_command=True)
    @app_commands.describe(sides="Nombre de faces du dé (par défaut 6)")
    async def des(self, ctx: commands.Context, sides: int = 6):
        """Lance un dé à X faces (par défaut 6)"""
        if sides < 2:
            await ctx.send("😅 Il faut au moins 2 faces")
            return

        if sides > 10000:
            await ctx.send("Trop gros dé... Je n'ai pas assez de doigts ! 😅")
            return

        resultat = random.randint(1, sides)
        await ctx.send(
            f"🎲 **{ctx.author.name}** a lancé un dé à **{sides}** faces...\n"
            f"Résultat : **{resultat}** !"
        )

    @des.error
    async def des_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.BadArgument):
            await ctx.send("⚠️ Le nombre de faces doit être un nombre entier ! 😅")

    @commands.command(name="status")
    async def voir_status(self, ctx: commands.Context):
        """Montre le statut du bot (uniquement préfixe)"""
        latency = round(self.bot.latency * 1000)
        await ctx.send(f"🏓 Latence : **{latency} ms**")


async def setup(bot: commands.Bot):
    await bot.add_cog(TestGame(bot))