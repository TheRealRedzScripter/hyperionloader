import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime, timedelta
import re
import json
import os


def parse_duration(duration_str: str) -> timedelta | None:
    """
    Convertit des formats comme : 30s, 15m, 4h, 2d, 1w, 3mo, 6months...
    Retourne None si le format n'est pas reconnu
    """
    if not duration_str:
        return None

    duration_str = duration_str.strip().lower()

    # Gestion des variantes courantes
    duration_str = (
        duration_str.replace("secondes", "s")
        .replace("seconde", "s")
        .replace("minutes", "m")
        .replace("minute", "m")
        .replace("heures", "h")
        .replace("heure", "h")
        .replace("jours", "d")
        .replace("jour", "d")
        .replace("semaines", "w")
        .replace("semaine", "w")
        .replace("months", "mo")
        .replace("month", "mo")
        .replace("mois", "mo")
    )

    # Format attendu : nombre + unité (espace optionnel)
    pattern = r'^(\d+)\s*([smhdwmo]?)$'
    match = re.match(pattern, duration_str)

    if not match:
        return None

    value = int(match.group(1))
    unit = match.group(2)

    match unit:
        case "s":
            return timedelta(seconds=value)
        case "m":
            return timedelta(minutes=value)
        case "h":
            return timedelta(hours=value)
        case "d":
            return timedelta(days=value)
        case "w":
            return timedelta(weeks=value)
        case "mo":
            # Approximation classique : 30 jours par mois
            return timedelta(days=value * 30)
        case _:
            # Si pas d'unité → on considère que c'est des minutes (compatibilité ancienne)
            return timedelta(minutes=value)

    return None


async def setup(bot):

    @bot.tree.command(name="goulag", description="Timeout un membre (durée : 1s/5m/2h/3d/1w/6mo)")
    @app_commands.describe(
        member="Le membre à timeout",
        raison="La raison du timeout",
        duration="Durée (ex: 45m, 3h, 2d, 1w, 6mo)",
    )
    @app_commands.checks.has_permissions(moderate_members=True)
    async def goulag(
        interaction: discord.Interaction,
        member: discord.Member,
        raison: str,
        duration: str,
    ):
        # Conversion de la durée
        duration_delta = parse_duration(duration)

        if duration_delta is None or duration_delta.total_seconds() <= 0:
            await interaction.response.send_message(
                "Durée invalide ! Exemples valides :\n"
                "• 30s, 5m, 2h, 4d, 1w, 3mo, 6months\n"
                "• Tu peux aussi juste mettre un nombre → interprété en minutes",
                ephemeral=True,
            )
            return

        # Limite Discord actuelle (2025-2026) : 28 jours maximum pour timeout
        if duration_delta > timedelta(days=28):
            await interaction.response.send_message(
                "La durée maximum autorisée par Discord est de **28 jours**.", ephemeral=True
            )
            return

        try:
            await member.timeout(
                until=datetime.utcnow() + duration_delta,
                reason=raison,
            )

            # Log l'action
            log_file = "data/moderation-log.json"
            logs = []

            if os.path.exists(log_file):
                with open(log_file, "r", encoding="utf-8") as f:
                    logs = json.load(f)

            logs.append(
                {
                    "type": "timeout",
                    "member": str(member),
                    "member_id": member.id,
                    "moderator": str(interaction.user),
                    "moderator_id": interaction.user.id,
                    "reason": raison,
                    "duration": duration,               # on garde la version texte
                    "duration_seconds": int(duration_delta.total_seconds()),
                    "timestamp": interaction.created_at.isoformat(),
                }
            )

            os.makedirs("data", exist_ok=True)
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(logs, f, indent=2, ensure_ascii=False)

            # Message de confirmation
            human_duration = duration
            await interaction.response.send_message(
                f"**{member.mention}** → Goulag pour **{human_duration}**\n**Raison :** {raison}",
                ephemeral=False,
            )

        except discord.Forbidden:
            await interaction.response.send_message(
                "Je n'ai pas la permission de timeout ce membre !\n"
                "(Vérifie ma position dans la hiérarchie des rôles)",
                ephemeral=True,
            )
        except Exception as e:
            await interaction.response.send_message(f"Erreur : {e}", ephemeral=True)