import discord
from discord.ext import commands, tasks
import requests
from bs4 import BeautifulSoup


class LogModule(commands.Cog):

    def __init__(self, bot):
        self.bot = bot
        self.active_members_count = {}
        self.update_tiktok_followers = tasks.loop(minutes=30)(self._update_tiktok_followers)

    # ==========================
    # UTILITAIRES
    # ==========================

    async def update_member_count_channel(self, guild: discord.Guild):
        channel = self.bot.get_channel(1465707027786371308)
        if channel is None:
            return

        try:
            await channel.edit(name=f"{guild.member_count}🧑‍🧑‍🧒")
        except discord.Forbidden:
            print("Permission manquante pour éditer le canal membres.")
        except Exception as e:
            print(f"Erreur édition canal membres: {e}")

    def count_connected_bots(self, guild: discord.Guild) -> int:
        return sum(
            1 for m in guild.members
            if m.bot and m.status != discord.Status.offline
        )

    # ==========================
    # TIKTOK FOLLOWERS
    # ==========================

    async def _update_tiktok_followers(self):
        try:
            url = "https://www.tiktok.com/@renzu.x"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
            }

            response = requests.get(url, headers=headers)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')
            follower_element = soup.find('strong', {'data-e2e': 'followers-count'})
            followers = follower_element.text if follower_element else 'N/A'

            channel_voc = self.bot.get_channel(1465647604770799748)
            if channel_voc:
                await channel_voc.edit(name=f"{followers} abonnés")

        except Exception as e:
            print(f"Erreur mise à jour abonnés TikTok: {e}")

    # ==========================
    # EVENTS MEMBRES
    # ==========================

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        channel = self.bot.get_channel(1461857357658193993)

        if channel:
            embed = discord.Embed(
                title="Un nouveau membre est arrivé !",
                description=(
                    f"Bienvenue à toi, {member.mention} !\n"
                    f"Nous sommes maintenant {member.guild.member_count} membres."
                ),
                color=discord.Color.green()
            )
            await channel.send(embed=embed)

        await self.update_member_count_channel(member.guild)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        channel = self.bot.get_channel(1461857357658193993)

        if channel:
            embed = discord.Embed(
                title="Un membre nous a quittés",
                description=(
                    f"{member.name} nous a quittés.\n"
                    f"Nous sommes maintenant {member.guild.member_count} membres."
                ),
                color=discord.Color.orange()
            )
            await channel.send(embed=embed)

        await self.update_member_count_channel(member.guild)

    # ==========================
    # COMMANDES TEXTE
    # ==========================

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        if message.content.lower().startswith(("!members", "$members")):
            bots = self.count_connected_bots(message.guild)
            await message.channel.send(
                f"👥 Membres : {message.guild.member_count}\n"
                f"🤖 Bots connectés : {bots}"
            )

        await self.bot.process_commands(message)

    # ==========================
    # VOICE LOGS
    # ==========================

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        channel = self.bot.get_channel(1461857412574351464)
        if not channel:
            return

        if before.channel is None and after.channel is not None:
            await channel.send(
                embed=discord.Embed(
                    title="🔊 Connexion vocale",
                    description=f"{member.mention} a rejoint **{after.channel.name}**",
                    color=discord.Color.blue()
                )
            )

        elif before.channel and after.channel is None:
            await channel.send(
                embed=discord.Embed(
                    title="🔈 Déconnexion vocale",
                    description=f"{member.mention} a quitté **{before.channel.name}**",
                    color=discord.Color.blue()
                )
            )

    # ==========================
    # PRESENCE / ACTIFS
    # ==========================

    @commands.Cog.listener()
    async def on_presence_update(self, before, after):
        guild = after.guild

        if guild.id not in self.active_members_count:
            self.active_members_count[guild.id] = sum(
                1 for m in guild.members if m.status != discord.Status.offline
            )

        was_active = before.status != discord.Status.offline
        is_active = after.status != discord.Status.offline

        if was_active != is_active:
            self.active_members_count[guild.id] += 1 if is_active else -1

            channel_voc = self.bot.get_channel(1465647724513722391)
            if channel_voc:
                await channel_voc.edit(
                    name=f"{self.active_members_count[guild.id]}🟢"
                )

        await self.update_member_count_channel(guild)

    # ==========================
    # READY
    # ==========================

    @commands.Cog.listener()
    async def on_ready(self):
        print(f"Bot connecté en tant que {self.bot.user}")

        for guild in self.bot.guilds:
            self.active_members_count[guild.id] = sum(
                1 for m in guild.members if m.status != discord.Status.offline
            )

            await self.update_member_count_channel(guild)

            bots = self.count_connected_bots(guild)
            print(f"[INFO] Bots connectés sur {guild.name} : {bots}")

        self.update_tiktok_followers.start()
        await self._update_tiktok_followers()


async def setup(bot):
    await bot.add_cog(LogModule(bot))
