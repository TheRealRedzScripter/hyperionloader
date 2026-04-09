import discord
from discord import app_commands
from discord.ext import commands
import json
import os
from pathlib import Path


class LogsAdvanceModule(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # === Chemins dynamiques par serveur ===
    def get_config_path(self, guild_id: int) -> Path:
        """Retourne le chemin du fichier config pour ce serveur"""
        path = Path("data") / f"data-{guild_id}"
        path.mkdir(parents=True, exist_ok=True)
        return path / "channel_set.json"

    def load_config(self, guild_id: int) -> dict:
        """Charge la config d'un serveur donné"""
        path = self.get_config_path(guild_id)
        if not path.exists():
            return {}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Erreur chargement config {path}: {e}")
            return {}

    def save_config(self, guild_id: int, config: dict):
        """Sauvegarde la config pour un serveur"""
        path = self.get_config_path(guild_id)
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
            print(f"Config sauvegardée pour guild {guild_id}")
        except Exception as e:
            print(f"Erreur sauvegarde {path}: {e}")

    # === Création automatique quand le bot rejoint un serveur ===
    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        config_path = self.get_config_path(guild.id)

        # Si le fichier existe déjà → on ne fait rien
        if config_path.exists():
            print(f"Config existe déjà pour {guild.name} ({guild.id}) → skip")
            return

        # Trouver le premier salon textuel où le bot peut écrire
        default_channel_id = None
        for channel in guild.text_channels:
            if channel.permissions_for(guild.me).send_messages:
                default_channel_id = channel.id
                break

        # Configuration par défaut
        default_config = {
            "log_channel": default_channel_id,
            "welcome_channel": None,
            "alert_channel": default_channel_id if default_channel_id else None,
            "allowed_everyone_channel": None,
            "admin_role_id": None,
        }

        # Sauvegarde
        self.save_config(guild.id, default_config)

        print(f"[on_guild_join] Config créée pour {guild.name} ({guild.id}) - log_channel: {default_channel_id}")

        # Optionnel : petit message de bienvenue dans le salon par défaut
        if default_channel_id:
            try:
                channel = self.bot.get_channel(default_channel_id)
                if channel:
                    embed = discord.Embed(
                        title="Merci de m'avoir ajouté !",
                        description=(
                            "Je suis maintenant actif sur votre serveur.\n\n"
                            "→ Utilisez `/setlogchannel` pour configurer les salons\n"
                            "→ Les logs de base sont activés ici pour le moment"
                        ),
                        color=discord.Color.green(),
                        timestamp=discord.utils.utcnow()
                    )
                    await channel.send(embed=embed)
            except Exception as e:
                print(f"Impossible d'envoyer message bienvenue sur {guild.name} : {e}")

    # === Événements existants (inchangés ou légèrement améliorés) ===
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.guild is None:
            return
        config = self.load_config(member.guild.id)
        log_channel = self.bot.get_channel(config.get("log_channel"))
        welcome_channel = self.bot.get_channel(config.get("welcome_channel"))

        if welcome_channel:
            embed = discord.Embed(
                title="Un Nouveau Membre est Arrivé(e) !",
                description=f"Bienvenue à toi, {member.mention} !\nNous sommes maintenant **{member.guild.member_count}** membres.",
                color=discord.Color.green(),
                timestamp=discord.utils.utcnow()
            )
            await welcome_channel.send(embed=embed)

        if log_channel:
            embed = discord.Embed(
                title="Nouveau Membre",
                description=f"`{member}` ({member.id}) a rejoint le serveur.\nMembres : **{member.guild.member_count}**",
                color=discord.Color.blue(),
                timestamp=discord.utils.utcnow()
            )
            await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        config = self.load_config(member.guild.id)
        log_channel = self.bot.get_channel(config.get("log_channel"))
        if log_channel:
            embed = discord.Embed(
                title="Membre Parti",
                description=f"`{member}` ({member.id}) a quitté le serveur.\nMembres restants : **{member.guild.member_count}**",
                color=discord.Color.orange(),
                timestamp=discord.utils.utcnow()
            )
            await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        if member.guild is None:
            return
        config = self.load_config(member.guild.id)
        log_channel = self.bot.get_channel(config.get("log_channel"))
        if not log_channel:
            return

        if before.channel is None and after.channel is not None:
            embed = discord.Embed(
                title="Connexion Vocale",
                description=f"{member.mention} a rejoint **{after.channel.name}**",
                color=discord.Color.blue()
            )
            await log_channel.send(embed=embed)

        elif before.channel is not None and after.channel is None:
            embed = discord.Embed(
                title="Déconnexion Vocale",
                description=f"{member.mention} a quitté **{before.channel.name}**",
                color=discord.Color.red()
            )
            await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        config = self.load_config(message.guild.id)
        alert_channel_id = config.get("alert_channel") or config.get("log_channel")
        alert_channel = self.bot.get_channel(alert_channel_id)
        if not alert_channel:
            return

        allowed_channel = config.get("allowed_everyone_channel", 0)
        admin_role_id = config.get("admin_role_id")

        if message.channel.id == allowed_channel:
            return
        if admin_role_id and any(role.id == admin_role_id for role in message.author.roles):
            return

        if "@everyone" in message.content or "@here" in message.content:
            embed = discord.Embed(
                title="⚠️ Mention Massive Interdite",
                description=f"{message.author.mention} a utilisé `@everyone` ou `@here` dans {message.channel.mention}",
                color=discord.Color.red(),
                timestamp=message.created_at
            )
            embed.add_field(name="Contenu", value=message.content[:1000] or "[contenu vide]", inline=False)
            await alert_channel.send(embed=embed)

            try:
                await message.delete()
            except discord.Forbidden:
                await alert_channel.send("❌ Je n'ai pas la permission de supprimer le message !")

    # === COMMANDE DE CONFIGURATION ===
    @app_commands.command(name="setlogchannel", description="Configurer les salons de logs")
    @app_commands.describe(
        log_channel="Salon principal des logs (join/leave/voice)",
        welcome_channel="Salon de bienvenue public (optionnel)",
        alert_channel="Salon pour les alertes @everyone (optionnel, sinon = log_channel)"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def set_log_channel(
        self,
        interaction: discord.Interaction,
        log_channel: discord.TextChannel,
        welcome_channel: discord.TextChannel = None,
        alert_channel: discord.TextChannel = None
    ):
        guild_id = interaction.guild.id
        config = self.load_config(guild_id)

        # Mise à jour
        config["log_channel"] = log_channel.id
        if welcome_channel:
            config["welcome_channel"] = welcome_channel.id
        if alert_channel:
            config["alert_channel"] = alert_channel.id
        else:
            config["alert_channel"] = log_channel.id  # fallback

        self.save_config(guild_id, config)

        embed = discord.Embed(
            title="✅ Configuration Logs mise à jour !",
            color=discord.Color.green()
        )
        embed.add_field(name="Salon Logs", value=log_channel.mention, inline=False)
        embed.add_field(name="Salon Bienvenue", value=welcome_channel.mention if welcome_channel else "Non défini", inline=False)
        embed.add_field(name="Salon Alertes", value=(alert_channel or log_channel).mention, inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(LogsAdvanceModule(bot))