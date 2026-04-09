import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import yt_dlp
from urllib.parse import urlparse

# Configuration yt-dlp (options pour extraire l'audio sans télécharger la vidéo entière)
YTDL_OPTIONS = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'ytsearch',
    'source_address': '0.0.0.0',  # aide sur certains réseaux
}

FFMPEG_OPTIONS = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}


class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('url')
        self.webpage_url = data.get('webpage_url')
        self.thumbnail = data.get('thumbnail')
        self.duration = data.get('duration')

    @classmethod
    async def from_url(cls, url, *, loop=None, stream=True):
        loop = loop or asyncio.get_event_loop()
        data = await loop.run_in_executor(None, lambda: yt_dlp.YoutubeDL(YTDL_OPTIONS).extract_info(url, download=not stream))

        if 'entries' in data:
            # c'est une playlist → on prend la première vidéo
            data = data['entries'][0]

        filename = data['url'] if stream else yt_dlp.YoutubeDL(YTDL_OPTIONS).prepare_filename(data)
        return cls(discord.FFmpegPCMAudio(filename, **FFMPEG_OPTIONS), data=data)


class MusicPlayer:
    """Classe par serveur qui gère la musique"""
    def __init__(self, bot):
        self.bot = bot
        self.queue = asyncio.Queue()               # file d'attente des sources
        self.current = None                        # chanson en cours
        self.voice_client = None
        self.text_channel = None
        self.control_message = None                # le message avec les boutons
        self.volume = 0.7
        self.is_playing = False
        self.skip_votes = set()

    async def play_next(self):
        if self.queue.empty():
            self.is_playing = False
            if self.control_message:
                try:
                    await self.control_message.edit(content="Aucune musique dans la file. En attente...", embed=None, view=None)
                except:
                    pass
            return

        try:
            source = await self.queue.get()
            self.current = source

            if self.voice_client and self.voice_client.is_connected():
                self.voice_client.play(
                    source,
                    after=lambda e: asyncio.run_coroutine_threadsafe(self.after_playing(e), self.bot.loop)
                )
                self.is_playing = True
                await self.update_control_panel()
        except Exception as e:
            print(f"Erreur lecture : {e}")
            await self.play_next()

    async def after_playing(self, error):
        if error:
            print(f"Erreur après lecture : {error}")
        self.current = None
        await self.play_next()

    async def update_control_panel(self):
        if not self.text_channel or not self.current:
            return

        embed = discord.Embed(
            title="Maintenant en cours",
            description=f"**{self.current.title}**\nDurée : {self.current.duration//60}:{self.current.duration%60:02d}",
            color=discord.Color.blue(),
            url=self.current.webpage_url
        )
        if self.current.thumbnail:
            embed.set_thumbnail(url=self.current.thumbnail)

        embed.add_field(name="Volume", value=f"{int(self.volume*100)}%", inline=True)
        embed.add_field(name="File d'attente", value=f"{self.queue.qsize()} chansons", inline=True)

        view = MusicControlView(self)

        if self.control_message:
            try:
                await self.control_message.edit(embed=embed, view=view)
            except discord.NotFound:
                self.control_message = await self.text_channel.send(embed=embed, view=view)
        else:
            self.control_message = await self.text_channel.send(embed=embed, view=view)


class MusicControlView(discord.ui.View):
    def __init__(self, player: MusicPlayer):
        super().__init__(timeout=None)
        self.player = player

    @discord.ui.button(label="Pause", style=discord.ButtonStyle.secondary, emoji="⏸️")
    async def pause(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.player.voice_client.is_playing():
            self.player.voice_client.pause()
            await interaction.response.send_message("⏸️ Musique mise en pause", ephemeral=True)
        else:
            await interaction.response.send_message("Rien n'est en cours de lecture.", ephemeral=True)

    @discord.ui.button(label="Reprendre", style=discord.ButtonStyle.success, emoji="▶️")
    async def resume(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.player.voice_client.is_paused():
            self.player.voice_client.resume()
            await interaction.response.send_message("▶️ Musique reprise", ephemeral=True)
        else:
            await interaction.response.send_message("La musique n'est pas en pause.", ephemeral=True)

    @discord.ui.button(label="Suivante", style=discord.ButtonStyle.primary, emoji="⏭️")
    async def skip(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.player.voice_client.is_playing():
            self.player.voice_client.stop()
            await interaction.response.send_message("⏭️ Skip !", ephemeral=True)
        else:
            await interaction.response.send_message("Rien à skipper.", ephemeral=True)

    @discord.ui.button(label="Stop", style=discord.ButtonStyle.danger, emoji="⏹️")
    async def stop(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.player.voice_client:
            self.player.voice_client.stop()
            self.player.queue = asyncio.Queue()  # vide la file
            await self.player.voice_client.disconnect()
            self.player.voice_client = None
            self.player.current = None
            self.player.is_playing = False
            if self.player.control_message:
                await self.player.control_message.edit(content="Musique arrêtée. File vidée.", embed=None, view=None)
            await interaction.response.send_message("⏹️ Arrêt total et déconnexion.", ephemeral=True)


class MusicCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.players = {}  # guild_id -> MusicPlayer

    def get_player(self, guild: discord.Guild):
        if guild.id not in self.players:
            self.players[guild.id] = MusicPlayer(self.bot)
        return self.players[guild.id]

    @app_commands.command(name="play", description="Joue une musique depuis YouTube")
    @app_commands.describe(query="Nom de la chanson ou lien YouTube")
    async def play(self, interaction: discord.Interaction, query: str):
        if not interaction.user.voice:
            return await interaction.response.send_message("Tu dois être dans un salon vocal !", ephemeral=True)

        channel = interaction.user.voice.channel
        player = self.get_player(interaction.guild)

        if not player.voice_client or not player.voice_client.is_connected():
            player.voice_client = await channel.connect()
            player.text_channel = interaction.channel

        await interaction.response.defer()

        try:
            source = await YTDLSource.from_url(query, loop=self.bot.loop, stream=True)
            await player.queue.put(source)

            if not player.is_playing:
                await player.play_next()

            embed = discord.Embed(
                title="Ajoutée à la file",
                description=f"**{source.title}**",
                url=source.webpage_url,
                color=discord.Color.green()
            )
            if source.thumbnail:
                embed.set_thumbnail(url=source.thumbnail)

            await interaction.followup.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(f"Erreur : {e}", ephemeral=True)

    @app_commands.command(name="skip", description="Passe à la chanson suivante")
    async def skip(self, interaction: discord.Interaction):
        player = self.get_player(interaction.guild)
        if player.voice_client and player.voice_client.is_playing():
            player.voice_client.stop()
            await interaction.response.send_message("⏭️ Skip !")
        else:
            await interaction.response.send_message("Rien à skipper.", ephemeral=True)

    @app_commands.command(name="pause", description="Met en pause la musique")
    async def pause(self, interaction: discord.Interaction):
        player = self.get_player(interaction.guild)
        if player.voice_client and player.voice_client.is_playing():
            player.voice_client.pause()
            await interaction.response.send_message("⏸️ Pause")
        else:
            await interaction.response.send_message("Rien en cours.", ephemeral=True)

    @app_commands.command(name="resume", description="Reprend la musique")
    async def resume(self, interaction: discord.Interaction):
        player = self.get_player(interaction.guild)
        if player.voice_client and player.voice_client.is_paused():
            player.voice_client.resume()
            await interaction.response.send_message("▶️ Reprise")
        else:
            await interaction.response.send_message("Pas en pause.", ephemeral=True)

    @app_commands.command(name="stop", description="Arrête tout et vide la file")
    async def stop(self, interaction: discord.Interaction):
        player = self.get_player(interaction.guild)
        if player.voice_client:
            player.voice_client.stop()
            player.queue = asyncio.Queue()
            await player.voice_client.disconnect()
            player.voice_client = None
            player.current = None
            player.is_playing = False
            if player.control_message:
                await player.control_message.delete()
                player.control_message = None
            await interaction.response.send_message("⏹️ Arrêt total.")
        else:
            await interaction.response.send_message("Rien n'est connecté.", ephemeral=True)

    @app_commands.command(name="queue", description="Affiche la file d'attente")
    async def queue_cmd(self, interaction: discord.Interaction):
        player = self.get_player(interaction.guild)
        if player.queue.empty() and not player.current:
            return await interaction.response.send_message("File vide.", ephemeral=True)

        embed = discord.Embed(title="File d'attente", color=discord.Color.blue())

        if player.current:
            embed.add_field(
                name="En cours",
                value=f"**{player.current.title}** ({player.current.duration//60}:{player.current.duration%60:02d})",
                inline=False
            )

        queue_list = []
        temp_queue = list(player.queue._queue)  # copie
        for i, song in enumerate(temp_queue, 1):
            queue_list.append(f"{i}. **{song.title}**")

        if queue_list:
            embed.add_field(name="À venir", value="\n".join(queue_list[:10]), inline=False)
            if len(queue_list) > 10:
                embed.set_footer(text=f"... et {len(queue_list)-10} autres")

        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(MusicCog(bot))