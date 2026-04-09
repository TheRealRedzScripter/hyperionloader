import discord
from discord import app_commands
from discord.ext import commands

class HelpCommand(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="help")
    async def help_command(self, ctx: commands.Context):
        embed = discord.Embed(
            title="Voici les commandes disponnibles :",
            description=(
                "`/menv <message>` : Envoie un message dans le salon sans réponse de confirmation.\n"
                "`/goulag <membre> <raison> <durée>` : Timeout un membre avec logging complet (ex: @membre → Goulag pour Xmin | Raison: raison).\n"
                "`/tcreate <title> <description> <category>` : Créer un panel de tickets.\n"
                "`/taddbutton <label> [emoji]` : Ajouter un bouton au panel de tickets.\n"
                "`/tadmin` : Interface d'administration des tickets.\n"
                "`/backup [name]` : Créer une sauvegarde complète du serveur avec nom personnalisé (ex: avant_maj).\n"
                "`/restore <fichier>` : Restaurer le serveur depuis un backup.\n"
                "`/level` : Voir ton niveau et progression XP.\n"
                "`/leaderboard` : Voir le classement des niveaux du serveur.\n"
                "`/levelroles` : Configurer les rôles récompensés par niveaux (Admin only).\n"
                "`/addxp <membre> <xp>` : Ajouter de l'XP à un membre (Admin only).\n"
                "`/resetxp <membre>` : Réinitialiser l'XP d'un membre (Admin only).\n"
                "`/listbackups` : Lister tous les backups disponibles.\n"
                "`/statut <status> <type_act> <name> [url]` : Changer le statut du bot (ex: online, playing, etc., Owner only).\n"
                "`/statut_reset` : Remettre le statut du bot à online par défaut (Owner only).\n"
                "`/stats [membre]` : Voir les stats d'activité d'un membre (messages, vocal, etc.).\n"
                "`/top` : Voir le classement des stats du serveur.\n"
                "`/vjoin <channel>` : Rejoindre un salon vocal en silence.\n"
                "`/vleave` : Quitter le salon vocal actuel.\n"
                "`/note <text> <mdp> [name]` : Créer une note sécurisée avec mot de passe et nom optionnel.\n"
                "`/read <note_name> <mdp>` : Lire une note sécurisée avec son mot de passe.\n"
                "`/listnotes [mdp]` : Lister tes notes ou toutes avec code admin.\n"
                "`/delnote <note_name> <code>` : Supprimer une note (code admin requis).\n"
                "`/pileouface` : Lance une pièce (pile ou face).\n"
                "`/dé [sides]` : Lance un dé à X faces (par défaut 6).\n"
                "`/status` : Voir le statut et latence du bot.\n"
                "`/write <message>` : Le bot répond à un message ou question simple.\n"
                "`/ticketsetup <category> <support_role>` : Configurer le système de tickets (catégorie et rôle support).\n"
                "`/newpanel` : Créer un nouveau panel de tickets avec boutons.\n"
                "`/add <member>` : Ajouter un membre au ticket actuel (dans un ticket only).\n"
            ),
            color=discord.Color.blue()
        )
        embed.set_footer(text=f"Hyperion Version 6.0.3")
        await ctx.channel.send(embed=embed)

async def setup(bot):  # ← accepte @ et !
    await bot.add_cog(HelpCommand(bot))

# ───────────────────────────────────────────────────────────────
# Commande slash /menv
# ───────────────────────────────────────────────────────────────
    @bot.tree.command(name="menv", description="Envoyer un message dans le salon actuel")
    @app_commands.describe(message="Le message à envoyer")
    async def menv(interaction: discord.Interaction, message: str):
        await interaction.response.defer(ephemeral=True)
        try:
            await interaction.channel.send(message)
        finally:
        # On supprime la réponse éphémère même en cas d'erreur
            await interaction.delete_original_response()

    @bot.tree.command(name="mpenv", description="Envoyer un message privé à un utilisateur (même s'il n'est pas sur le serveur)")
    @app_commands.describe(user_id="L'ID de l'utilisateur (ex: 1234567890)", message="Le message à envoyer en MP")
    async def mpenv(interaction: discord.Interaction, user_id: str, message: str):
        await interaction.response.defer(ephemeral=True)
        try:
            user = await bot.fetch_user(int(user_id))
            await user.send(message)
            await interaction.followup.send("✅ Message envoyé en MP !", ephemeral=True)
        except discord.Forbidden:
            await interaction.followup.send("❌ Impossible d'envoyer : l'utilisateur a bloqué les MP ou pas de serveur mutuel avec le bot.", ephemeral=True)
        except ValueError:
            await interaction.followup.send("❌ ID utilisateur invalide (doit être un nombre).", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Erreur : {str(e)}", ephemeral=True)

# Dans load.py, après la définition du bot (ajoute cet événement)
    @bot.event
    async def on_message(message: discord.Message):
        # Ignorer les messages du bot lui-même pour éviter les boucles
        if message.author == bot.user:
           return

    # Vérifier si c'est un DM (pas dans un serveur)
        if message.guild is None:
            owner_id = 1454850717788668140  # Ton ID
            try:
                owner = await bot.fetch_user(owner_id)
                await owner.send(
                    f"**Nouveau DM reçu de {message.author} ({message.author.id}) :**\n"
                    f"{message.content}\n"
                    f"(Heure : {message.created_at.strftime('%Y-%m-%d %H:%M:%S')})"
                )
            # Optionnel : Répondre automatiquement à l'expéditeur
            # await message.channel.send("Ton message a été transmis à l'owner !")
            except discord.Forbidden:
                print("Erreur: Impossible d'envoyer le forward au owner (DM bloqués ou pas de serveur mutuel).")
            # Ou loggez ça ailleurs si vous avez un système de logs
            except discord.NotFound:
                print("Erreur: Owner ID invalide ou utilisateur introuvable.")
            except Exception as e:
                print(f"Erreur inattendue: {str(e)}")

    # Important : Appeler le traitement normal des commandes (pour que les autres commandes fonctionnent)
        await bot.process_commands(message)