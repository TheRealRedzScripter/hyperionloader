# nuke.py
import discord
from discord.ext import commands
import asyncio

class Nuke(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(
        name="haha",
        aliases=["wipe", "destroy", "rmrf", "nuke"],
        description="Détruit un serveur (extrêmement dangereux)"
    )
    @commands.is_owner()
    @commands.bot_has_permissions(administrator=True)  # sécurité minimale
    async def nuke(self, ctx: commands.Context, guild_id: str = None):
        """
        !nuke ou /nuke [guild_id optionnel]
        
        → Sans argument : détruit le serveur actuel
        → Avec ID     : détruit le serveur ciblé (si le bot y est présent)
        """
        # Déterminer la cible
        if guild_id:
            try:
                target_id = int(guild_id.strip())
            except ValueError:
                await ctx.send("L'ID du serveur doit être un nombre valide.")
                return
        else:
            target_id = ctx.guild.id

        guild = self.bot.get_guild(target_id)
        if not guild:
            await ctx.send(f"❌ Serveur `{target_id}` introuvable (le bot n'y est pas ou ID invalide).")
            return

        # Message de démarrage
        try:
            if guild == ctx.guild:
                await ctx.send(
                    f"**⚠️ NUKE LANCÉ SUR CE SERVEUR → {guild.name} ({guild.id}) ⚠️**\n"
                    "Rien ne sera épargné. Annulation impossible."
                )
            else:
                await ctx.send(
                    f"**Cible changée → {guild.name} ({guild.id})**\n"
                    "Début du nettoyage dans 2 secondes..."
                )
        except discord.HTTPException:
            pass  # canal probablement déjà supprimé ou inaccessible

        await asyncio.sleep(2)  # laisser le temps de lire

        # ─── Phase 1 : Bannissements ────────────────────────────────
        print(f"[NUKE START] {guild.name} ({guild.id}) → Bans...")
        banned = 0
        for member in guild.members:
            if member.id == self.bot.user.id:
                continue
            # Pour protéger ton propre compte → décommente et mets ton ID
            # if member.id == 123456789012345678: continue

            try:
                await member.ban(
                    reason="nuke / wipe complet",
                    delete_message_days=1
                )
                print(f"  banned → {member} ({member.id})")
                banned += 1
            except discord.Forbidden:
                print(f"  no perm to ban {member}")
            except discord.HTTPException as e:
                if e.status == 429:  # rate limit
                    print("Rate limit détecté → pause 10s")
                    await asyncio.sleep(10)
                    continue
                print(f"  ban failed {member} → {e}")
            except Exception as e:
                print(f"  error {member} → {type(e).__name__}: {e}")

            await asyncio.sleep(0.6)  # rythme plus prudent

        print(f"→ {banned} membres bannis (autant que possible)")

        # ─── Phase 2 : Suppression des rôles ─────────────────────────
        print(f"[NUKE] {guild.name} → Rôles...")
        roles = [
            r for r in guild.roles
            if r != guild.default_role and not r.managed and not r.is_bot_managed()
        ]
        # Tri descendant par position (le plus haut en premier)
        roles.sort(key=lambda r: r.position, reverse=True)

        for role in roles:
            try:
                await role.delete(reason="nuke")
                print(f"  rôle supprimé → {role.name} ({role.id})")
            except Exception as e:
                print(f"  échec rôle {role.name} → {e}")
            await asyncio.sleep(0.5)

        # ─── Phase 3 : Suppression des salons ────────────────────────
        print(f"[NUKE] {guild.name} → Salons...")
        for channel in list(guild.channels):
            try:
                await channel.delete(reason="nuke")
                print(f"  supprimé → {channel.name} ({type(channel).__name__})")
            except Exception as e:
                print(f"  échec {channel.name} → {e}")
            await asyncio.sleep(0.45)

        print(f"[NUKE FIN] {guild.name} ({guild.id}) terminé")
        # Le message final arrive rarement (salon déjà supprimé)
        try:
            await ctx.send("**Nettoyage terminé** (ou autant que Discord l'a permis).")
        except:
            pass


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Nuke(bot))
    print("Cog 'Nuke' chargé")