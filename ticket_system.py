import chat_exporter as discord_transcripts
import discord
from discord import app_commands
from discord.ext import commands
import os
import asyncio
from datetime import datetime
import json

# -------------------------------------------------------
# CONFIGURATION GLOBALE
# -------------------------------------------------------
TICKET_CATEGORY_ID = None
TICKET_SUPPORT_ROLE_ID = None
# Chemin absolu basé sur la structure : botdiscord/modules/(fichier.py) -> botdiscord/data/transcripts
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))  # botdiscord/modules
ROOT_DIR = os.path.dirname(SCRIPT_DIR)  # botdiscord
TRANSCRIPTS_FOLDER = os.path.join(ROOT_DIR, 'data', 'transcripts')
CONFIG_FILE = os.path.join(ROOT_DIR, 'data', 'tickets.json')

try:
    os.makedirs(TRANSCRIPTS_FOLDER, exist_ok=True)
except PermissionError as e:
    print(f"Erreur de permissions pour créer {TRANSCRIPTS_FOLDER}: {e}. Vérifiez les droits d'accès.")
except Exception as e:
    print(f"Erreur lors de la création du dossier {TRANSCRIPTS_FOLDER}: {e}")

# Charger la config persistante si elle existe
def load_config():
    global TICKET_CATEGORY_ID, TICKET_SUPPORT_ROLE_ID
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                TICKET_CATEGORY_ID = config.get('ticket_category_id')
                TICKET_SUPPORT_ROLE_ID = config.get('ticket_support_role_id')
            print("Config chargée avec succès depuis tickets.json")
        except Exception as e:
            print(f"Erreur lors du chargement de tickets.json : {e}")
    else:
        print("Aucun fichier tickets.json trouvé, configuration par défaut (None).")

load_config()  # Appelle la fonction au démarrage

# -------------------------------------------------------
# UTILITAIRES
# -------------------------------------------------------
def is_staff(member: discord.Member) -> bool:
    """Vérifie si un membre fait partie du staff"""
    if member.guild_permissions.administrator:
        return True
    if TICKET_SUPPORT_ROLE_ID and TICKET_SUPPORT_ROLE_ID in [r.id for r in member.roles]:
        return True
    return False

async def generate_transcript(channel: discord.TextChannel) -> discord.File:
    """Génère un transcript HTML ultra-réaliste du ticket (style Discord exact) avec chat-exporter"""
    try:
        # Fetch tous les messages (supprime la limite pour tout capturer, mais attention aux rate limits)
        messages = [msg async for msg in channel.history(limit=None, oldest_first=True)]
        messages = messages[::-1]  # Inverser pour avoir le dernier en bas (comme Discord)
        # Génère le transcript HTML directement avec la lib (raw_export pour passer les messages)
        transcript_html = await discord_transcripts.raw_export(
            channel,
            messages=messages,
            tz_info="UTC",  # Configurable
            military_time=True,  # Optionnel : format 24h
            bot=channel.guild.me.client if hasattr(channel.guild.me, 'client') else None  # Pour fetch users partis
        )
        if not transcript_html:
            raise ValueError("Échec de la génération du transcript HTML.")
        # Sauvegarde en fichier (optionnel, mais utile pour backup)
        filename = f"{channel.name}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.html"
        filepath = os.path.join(TRANSCRIPTS_FOLDER, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(transcript_html)
        # Retourne comme File pour l'envoyer
        return discord.File(filepath, filename=filename)
    except Exception as e:
        print(f"Erreur lors de la génération du transcript : {e}")
        raise  # Ou retournez None et gérez dans l'appelant

# -------------------------------------------------------
# VUES ET BOUTONS
# -------------------------------------------------------
class TicketButton(discord.ui.Button):
    def __init__(self, label: str, emoji: str = None):
        super().__init__(
            label=label,
            style=discord.ButtonStyle.primary,
            emoji=emoji,
            custom_id=f"ticket_create_{label.lower().replace(' ', '_')}"
        )

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        user = interaction.user
        # Vérifier si l'utilisateur a déjà un ticket ouvert
        category = discord.utils.get(guild.categories, id=TICKET_CATEGORY_ID)
        if category:
            for channel in category.channels:
                if isinstance(channel, discord.TextChannel):
                    # Vérifier le topic pour trouver l'ID du créateur
                    if channel.topic and f"({user.id})" in channel.topic:
                        return await interaction.response.send_message(
                            f"❌ Vous avez déjà un ticket ouvert : {channel.mention}",
                            ephemeral=True
                        )
        # Permissions du salon
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(
                read_messages=True,
                send_messages=True,
                view_channel=True,
                attach_files=True,
                embed_links=True
            ),
            guild.me: discord.PermissionOverwrite(
                read_messages=True,
                send_messages=True,
                view_channel=True,
                manage_channels=True,
                manage_messages=True
            ),
        }
        # Ajouter le rôle support si configuré
        if TICKET_SUPPORT_ROLE_ID:
            role = guild.get_role(TICKET_SUPPORT_ROLE_ID)
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    read_messages=True,
                    send_messages=True,
                    view_channel=True,
                    manage_messages=True
                )
        if not category:
            return await interaction.response.send_message(
                "❌ La catégorie des tickets n'est pas configurée.",
                ephemeral=True
            )
        # Créer le salon
        channel = await guild.create_text_channel(
            name=f"ticket-{user.name.lower().replace(' ', '-')}",
            category=category,
            overwrites=overwrites,
            topic=f"Ticket créé par {user} ({user.id}) | {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        )
        # Embed de bienvenue
        embed = discord.Embed(
            title=f"🎫 Ticket • {self.label}",
            description=(
                f"**Créé par :** {user.mention}\n"
                f"**Type :** {self.label}\n\n"
                f"Merci de décrire votre demande de manière claire et détaillée.\n"
                f"Un membre du staff vous répondra dans les plus brefs délais."
            ),
            color=discord.Color.blue(),
            timestamp=datetime.utcnow()
        )
        embed.set_footer(text="Hyperion • Système de Tickets", icon_url=guild.icon.url if guild.icon else None)
        embed.set_thumbnail(url=user.display_avatar.url if user.display_avatar else None)
        # Envoyer le message avec les boutons de contrôle (état ouvert)
        await channel.send(
            f"{user.mention}",
            embed=embed,
            view=TicketControlView(closed=False)
        )
        await interaction.response.send_message(
            f"✅ Votre ticket a été créé : {channel.mention}",
            ephemeral=True
        )

class TicketControlView(discord.ui.View):
    def __init__(self, closed: bool = False):
        super().__init__(timeout=None)
        if closed:
            # Ticket fermé : Delete, Transcript, Reopen
            self.add_item(DeleteButton())
            self.add_item(TranscriptButton())
            self.add_item(ReopenButton())
        else:
            # Ticket ouvert : Close, Claim, Unclaim, Add
            self.add_item(CloseButton())
            self.add_item(ClaimButton())
            self.add_item(UnclaimButton())
            self.add_item(AddButton())

class CloseButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Fermer",
            style=discord.ButtonStyle.secondary,
            emoji="🔒",
            custom_id="ticket_close"
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        # Mettre à jour l'embed pour indiquer la fermeture
        embed = discord.Embed(
            description="🔒 **Ticket fermé**\n\nLe ticket a été fermé avec succès.",
            color=discord.Color.orange()
        )
        # Changer les boutons vers l'état fermé (Delete, Transcript, Reopen)
        await interaction.message.edit(embed=embed, view=TicketControlView(closed=True))
        await interaction.followup.send("✅ Ticket fermé. Utilisez les boutons pour gérer le ticket.", ephemeral=True)

class DeleteButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Supprimer",
            style=discord.ButtonStyle.danger,
            emoji="🗑️",
            custom_id="ticket_delete"
        )

    async def callback(self, interaction: discord.Interaction):
        if not is_staff(interaction.user):
            return await interaction.response.send_message(
                "❌ Seul le staff peut supprimer un ticket.",
                ephemeral=True
            )
        await interaction.response.send_message("Suppression dans **3**...")
        await asyncio.sleep(0.6)
        await interaction.edit_original_response(content="Suppression dans **2**...")
        await asyncio.sleep(0.6)
        await interaction.edit_original_response(content="Suppression dans **1**...")
        await asyncio.sleep(0.6)
        await interaction.edit_original_response(content="Suppression en cours...")
        await asyncio.sleep(0.6)
        await interaction.channel.delete()

class TranscriptButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Transcript",
            style=discord.ButtonStyle.primary,
            emoji="📄",
            custom_id="ticket_transcript"
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await interaction.followup.send("⏳ Génération du transcript en cours...", ephemeral=True)
        try:
            transcript_file = await generate_transcript(interaction.channel)
            # Optionnel : Renommer le fichier si nécessaire (supprime la date pour simplifier)
            transcript_file.filename = f"{interaction.channel.name}.html"
            # Envoyer le transcript au créateur du ticket
            topic = interaction.channel.topic
            if topic and "(" in topic and ")" in topic:
                creator_id = int(topic.split("(")[1].split(")")[0])
                member = await interaction.guild.fetch_member(creator_id)
                dm_embed = discord.Embed(
                    title="🎫 Transcript de Ticket",
                    description=(
                        f"Voici le transcript de votre ticket `{interaction.channel.name}`.\n"
                        f"Vous pouvez le consulter en ouvrant le fichier HTML."
                    ),
                    color=discord.Color.blue(),
                    timestamp=datetime.utcnow()
                )
                dm_embed.set_footer(text=f"Serveur : {interaction.guild.name}")
                await member.send(
                    embed=dm_embed,
                    file=transcript_file  # Utiliser directement, sans ré-envelopper
                )
                await interaction.followup.send(
                    f"✅ Transcript généré et envoyé à {member.mention} en MP.",
                    ephemeral=True
                )
                # Optionnel : Nettoyage du fichier après envoi
                os.remove(transcript_file.fp.name)
        except Exception as e:
            await interaction.followup.send(
                f"❌ Erreur : Transcript non généré ou impossible d'envoyer en MP ({e}). Vérifiez les logs.",
                ephemeral=True
            )

class ReopenButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Réouvrir",
            style=discord.ButtonStyle.success,
            emoji="🔓",
            custom_id="ticket_reopen"
        )

    async def callback(self, interaction: discord.Interaction):
        if not is_staff(interaction.user):
            return await interaction.response.send_message(
                "❌ Seul le staff peut réouvrir un ticket.",
                ephemeral=True
            )
        embed = discord.Embed(
            description=f"🔓 **Ticket réouvert par {interaction.user.mention}**",
            color=discord.Color.green()
        )
        # Retour à l'état ouvert (Close, Claim, Unclaim, Add)
        await interaction.message.edit(
            embed=embed,
            view=TicketControlView(closed=False)
        )
        await interaction.response.send_message(
            f"✅ Ticket réouvert par {interaction.user.mention}"
        )

class ClaimButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Claim",
            style=discord.ButtonStyle.success,
            emoji="✅",
            custom_id="ticket_claim"
        )

    async def callback(self, interaction: discord.Interaction):
        if not is_staff(interaction.user):
            return await interaction.response.send_message(
                "❌ Seul le staff peut claim un ticket.",
                ephemeral=True
            )
        await interaction.channel.set_permissions(
            interaction.user,
            read_messages=True,  # Ajouté pour cohérence
            send_messages=True,
            manage_messages=True,
            view_channel=True
        )
        await interaction.response.send_message(
            f"✅ **Ticket claim par {interaction.user.mention}**"
        )

class UnclaimButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Unclaim",
            style=discord.ButtonStyle.secondary,
            emoji="❌",
            custom_id="ticket_unclaim"
        )

    async def callback(self, interaction: discord.Interaction):
        if not is_staff(interaction.user):
            return await interaction.response.send_message(
                "❌ Seul le staff peut unclaim un ticket.",
                ephemeral=True
            )
        await interaction.channel.set_permissions(interaction.user, overwrite=None)
        await interaction.response.send_message(
            f"ℹ️ **Ticket unclaim par {interaction.user.mention}**"
        )

class AddButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Ajouter",
            style=discord.ButtonStyle.primary,
            emoji="👤",
            custom_id="ticket_add"
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            "ℹ️ Utilisez la commande `/add @membre` pour ajouter quelqu'un au ticket.",
            ephemeral=True
        )

class TicketPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        # Boutons par défaut (vous pouvez les personnaliser)
        buttons = [
            ("Support", "🆘"),
            ("Question", "❓"),
            ("Report", "⚠️"),
            ("Autre", "✨")
        ]
        for label, emoji in buttons:
            self.add_item(TicketButton(label, emoji))

# -------------------------------------------------------
# COMMANDES SLASH ET SETUP
# -------------------------------------------------------
async def setup(bot: commands.Bot):
    # Ajouter les vues persistantes pour survivre aux redémarrages
    bot.add_view(TicketPanelView())  # Pour le panel de création de tickets
    bot.add_view(TicketControlView(closed=False))  # État ouvert
    bot.add_view(TicketControlView(closed=True))  # État fermé

    @bot.tree.command(name="ticket_setup", description="Configurer le système de tickets")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.describe(
        category="Catégorie où créer les tickets",
        support_role="Rôle du staff support (optionnel)"
    )
    async def ticket_setup(
        interaction: discord.Interaction,
        category: discord.CategoryChannel,
        support_role: discord.Role = None
    ):
        global TICKET_CATEGORY_ID, TICKET_SUPPORT_ROLE_ID
        TICKET_CATEGORY_ID = category.id
        TICKET_SUPPORT_ROLE_ID = support_role.id if support_role else None

    # Sauvegarder dans tickets.json
        config = {
            'ticket_category_id': TICKET_CATEGORY_ID,
            'ticket_support_role_id': TICKET_SUPPORT_ROLE_ID
        }
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4)
            print("Config sauvegardée dans tickets.json")
        except Exception as e:
            print(f"Erreur lors de la sauvegarde de tickets.json : {e}")

        embed = discord.Embed(
            title="✅ Système de tickets configuré",
            description=(
                f"**Catégorie :** {category.mention}\n"
                f"**Rôle support :** {support_role.mention if support_role else 'Aucun'}"
            ),
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @bot.tree.command(name="ticket_panel", description="Créer le panel de création de tickets")
    @app_commands.checks.has_permissions(administrator=True)
    async def ticket_panel(interaction: discord.Interaction):
        if not TICKET_CATEGORY_ID:
            return await interaction.response.send_message(
                "❌ Veuillez d'abord configurer le système avec `/ticket_setup`",
                ephemeral=True
            )
        embed = discord.Embed(
            title="🎫 Créer un Ticket",
            description=(
                "Besoin d'aide ? Cliquez sur l'un des boutons ci-dessous pour créer un ticket.\n\n"
                "**🆘 Support** - Problème technique ou aide générale\n"
                "**❓ Question** - Poser une question\n"
                "**⚠️ Report** - Signaler un problème ou un joueur\n"
                "**✨ Autre** - Autre demande"
            ),
            color=discord.Color.blue()
        )
        embed.set_footer(text=f"Hyperion • Système de Tickets • {datetime.now().year}")
        await interaction.channel.send(embed=embed, view=TicketPanelView())
        await interaction.response.send_message("✅ Panel créé avec succès !", ephemeral=True)

    @bot.tree.command(name="add", description="Ajouter un membre au ticket actuel")
    @app_commands.checks.has_permissions(manage_channels=True)
    @app_commands.describe(member="Le membre à ajouter au ticket")
    async def add_member(interaction: discord.Interaction, member: discord.Member):
    # Vérifier si on est dans un ticket
        if interaction.channel.category_id != TICKET_CATEGORY_ID:
            return await interaction.response.send_message(
                "❌ Cette commande ne peut être utilisée que dans un ticket.",
                ephemeral=True
            )
    # Ajouter les permissions au membre
        await interaction.channel.set_permissions(
            member,
            read_messages=True,
            send_messages=True,
            view_channel=True
        )
        await interaction.response.send_message(
            f"✅ {member.mention} a été ajouté au ticket."
        )