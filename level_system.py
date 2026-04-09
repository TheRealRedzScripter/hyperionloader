import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import math
from datetime import datetime, timedelta

# Configuration du système de levels
XP_PER_MESSAGE = 15
XP_PER_MINUTE_VOICE = 10
COOLDOWN_SECONDS = 60  # Cooldown entre gains d'XP pour éviter le spam
LEVEL_BASE = 100  # XP de base pour level 1
LEVEL_MULTIPLIER = 1.5  # Multiplicateur par level

def calculate_xp_for_level(level):
    """Calcule l'XP nécessaire pour atteindre un niveau"""
    return int(LEVEL_BASE * (level ** LEVEL_MULTIPLIER))

def calculate_level_from_xp(xp):
    """Calcule le niveau actuel basé sur l'XP total"""
    level = 0
    total_xp_needed = 0
    while total_xp_needed <= xp:
        level += 1
        total_xp_needed += calculate_xp_for_level(level)
    return max(0, level - 1)

def get_xp_progress(xp):
    """Retourne le niveau, l'XP actuel et l'XP nécessaire pour le prochain niveau"""
    level = calculate_level_from_xp(xp)
    
    # XP total nécessaire pour atteindre le niveau actuel
    xp_for_current_level = sum(calculate_xp_for_level(i) for i in range(1, level + 1))
    
    # XP dans le niveau actuel
    current_xp = xp - xp_for_current_level
    
    # XP nécessaire pour le prochain niveau
    xp_needed = calculate_xp_for_level(level + 1)
    
    return level, current_xp, xp_needed

def load_levels():
    """Charge les données de levels"""
    if os.path.exists('data/levels.json'):
        with open('data/levels.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_levels(data):
    """Sauvegarde les données de levels"""
    os.makedirs('data', exist_ok=True)
    with open('data/levels.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def load_level_roles():
    """Charge la configuration des rôles par niveau"""
    if os.path.exists('data/level_roles.json'):
        with open('data/level_roles.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_level_roles(data):
    """Sauvegarde la configuration des rôles par niveau"""
    os.makedirs('data', exist_ok=True)
    with open('data/level_roles.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

async def add_xp(member, guild_id, xp_to_add):
    """Ajoute de l'XP à un membre et gère les level ups"""
    levels_data = load_levels()
    guild_id_str = str(guild_id)
    user_id_str = str(member.id)
    
    # Initialiser les données du serveur
    if guild_id_str not in levels_data:
        levels_data[guild_id_str] = {}
    
    # Initialiser les données du membre
    if user_id_str not in levels_data[guild_id_str]:
        levels_data[guild_id_str][user_id_str] = {
            'username': str(member),
            'xp': 0,
            'level': 0,
            'last_xp_time': None
        }
    
    user_data = levels_data[guild_id_str][user_id_str]
    
    # Vérifier le cooldown
    now = datetime.now().isoformat()
    if user_data['last_xp_time']:
        last_time = datetime.fromisoformat(user_data['last_xp_time'])
        if (datetime.now() - last_time).total_seconds() < COOLDOWN_SECONDS:
            return None, None  # Pas de level up
    
    # Ajouter l'XP
    old_level = calculate_level_from_xp(user_data['xp'])
    user_data['xp'] += xp_to_add
    user_data['last_xp_time'] = now
    new_level = calculate_level_from_xp(user_data['xp'])
    user_data['level'] = new_level
    user_data['username'] = str(member)
    
    save_levels(levels_data)
    
    # Vérifier si level up
    if new_level > old_level:
        return old_level, new_level
    
    return None, None

async def assign_level_roles(member, level):
    """Assigne les rôles correspondant au niveau atteint"""
    level_roles = load_level_roles()
    guild_id_str = str(member.guild.id)
    
    if guild_id_str not in level_roles:
        return []
    
    roles_to_add = []
    roles_added = []
    
    # Trouver tous les rôles à attribuer
    for level_threshold in sorted([int(l) for l in level_roles[guild_id_str].keys()]):
        if level >= level_threshold:
            role_id = level_roles[guild_id_str][str(level_threshold)]
            role = member.guild.get_role(role_id)
            if role and role not in member.roles:
                roles_to_add.append(role)
                roles_added.append(role.name)
    
    # Attribuer les rôles
    if roles_to_add:
        try:
            await member.add_roles(*roles_to_add, reason=f"Atteint le niveau {level}")
        except Exception as e:
            print(f"Erreur attribution rôles: {e}")
    
    return roles_added

async def setup(bot):
    # Événement: Gain d'XP par message
    @bot.event
    async def on_message(message):
        if message.author.bot:
            return
        
        guild_id = message.guild.id
        member = message.author
        
        old_level, new_level = await add_xp(member, guild_id, XP_PER_MESSAGE)
        
        # Level up !
        if new_level is not None and new_level > old_level:
            # Attribuer les rôles
            roles_added = await assign_level_roles(member, new_level)
            
            # Message de level up
            embed = discord.Embed(
                title="🎉 Level Up !",
                description=f"**{member.mention}** vient d'atteindre le **niveau {new_level}** !",
                color=discord.Color.gold()
            )
            
            level, current_xp, xp_needed = get_xp_progress(
                load_levels()[str(guild_id)][str(member.id)]['xp']
            )
            
            embed.add_field(
                name="Progression",
                value=f"Level {new_level} • {current_xp}/{xp_needed} XP",
                inline=False
            )
            
            if roles_added:
                embed.add_field(
                    name="🏆 Nouveaux rôles",
                    value=", ".join(f"**{r}**" for r in roles_added),
                    inline=False
                )
            
            try:
                await message.channel.send(embed=embed)
            except:
                pass
        
        await bot.process_commands(message)
    
    @bot.tree.command(name="rank", description="Voir votre niveau et XP")
    @app_commands.describe(membre="Le membre dont voir le rang (optionnel)")
    async def rank(interaction: discord.Interaction, membre: discord.Member = None):
        membre = membre or interaction.user
        guild_id_str = str(interaction.guild.id)
        user_id_str = str(membre.id)
        
        levels_data = load_levels()
        
        if guild_id_str not in levels_data or user_id_str not in levels_data[guild_id_str]:
            await interaction.response.send_message(
                f"❌ {membre.mention} n'a pas encore d'XP.",
                ephemeral=True
            )
            return
        
        user_data = levels_data[guild_id_str][user_id_str]
        level, current_xp, xp_needed = get_xp_progress(user_data['xp'])
        
        # Calculer le rang
        sorted_users = sorted(
            levels_data[guild_id_str].items(),
            key=lambda x: x[1]['xp'],
            reverse=True
        )
        rank = next((i for i, (uid, _) in enumerate(sorted_users, 1) if uid == user_id_str), 0)
        
        # Créer l'embed
        embed = discord.Embed(
            title=f"📊 Niveau de {membre.display_name}",
            color=membre.color or discord.Color.blue()
        )
        
        embed.set_thumbnail(url=membre.display_avatar.url)
        
        # Barre de progression
        progress_bar_length = 20
        filled = int((current_xp / xp_needed) * progress_bar_length)
        bar = "█" * filled + "░" * (progress_bar_length - filled)
        
        embed.add_field(
            name=f"🎯 Level {level}",
            value=f"`{bar}` {current_xp}/{xp_needed} XP",
            inline=False
        )
        
        embed.add_field(name="⭐ XP Total", value=f"{user_data['xp']:,} XP", inline=True)
        embed.add_field(name="🏆 Rang Serveur", value=f"#{rank}", inline=True)
        embed.add_field(
            name="📈 Prochain Niveau",
            value=f"{xp_needed - current_xp} XP restants",
            inline=True
        )
        
        await interaction.response.send_message(embed=embed)
    
    @bot.tree.command(name="leaderboard", description="Classement des niveaux du serveur")
    @app_commands.describe(page="Numéro de page (par défaut: 1)")
    async def leaderboard(interaction: discord.Interaction, page: int = 1):
        guild_id_str = str(interaction.guild.id)
        levels_data = load_levels()
        
        if guild_id_str not in levels_data or not levels_data[guild_id_str]:
            await interaction.response.send_message("❌ Aucune donnée de niveau disponible.", ephemeral=True)
            return
        
        # Trier par XP
        sorted_users = sorted(
            levels_data[guild_id_str].items(),
            key=lambda x: x[1]['xp'],
            reverse=True
        )
        
        # Pagination
        per_page = 10
        total_pages = math.ceil(len(sorted_users) / per_page)
        page = max(1, min(page, total_pages))
        
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        
        embed = discord.Embed(
            title=f"🏆 Leaderboard - Niveaux",
            description=f"Page {page}/{total_pages}",
            color=discord.Color.gold()
        )
        
        medals = ["🥇", "🥈", "🥉"] + ["🏅"] * 7
        
        for i, (user_id, data) in enumerate(sorted_users[start_idx:end_idx], start=start_idx + 1):
            member = interaction.guild.get_member(int(user_id))
            name = member.display_name if member else data['username']
            
            level = data['level']
            xp = data['xp']
            
            medal = medals[i - 1] if i <= len(medals) else "▫️"
            
            embed.add_field(
                name=f"{medal} #{i} - {name}",
                value=f"Level **{level}** • {xp:,} XP",
                inline=False
            )
        
        await interaction.response.send_message(embed=embed)
    
    @bot.tree.command(name="setlevelrole", description="Configurer un rôle à attribuer à un niveau")
    @app_commands.describe(
        niveau="Le niveau requis",
        role="Le rôle à attribuer"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def setlevelrole(interaction: discord.Interaction, niveau: int, role: discord.Role):
        if niveau < 1:
            await interaction.response.send_message("❌ Le niveau doit être supérieur à 0.", ephemeral=True)
            return
        
        guild_id_str = str(interaction.guild.id)
        level_roles = load_level_roles()
        
        if guild_id_str not in level_roles:
            level_roles[guild_id_str] = {}
        
        level_roles[guild_id_str][str(niveau)] = role.id
        save_level_roles(level_roles)
        
        await interaction.response.send_message(
            f"✅ Le rôle **{role.name}** sera attribué au niveau **{niveau}**.",
            ephemeral=True
        )
    
    @bot.tree.command(name="removelevelrole", description="Retirer un rôle de niveau")
    @app_commands.describe(niveau="Le niveau du rôle à retirer")
    @app_commands.checks.has_permissions(administrator=True)
    async def removelevelrole(interaction: discord.Interaction, niveau: int):
        guild_id_str = str(interaction.guild.id)
        level_roles = load_level_roles()
        
        if guild_id_str not in level_roles or str(niveau) not in level_roles[guild_id_str]:
            await interaction.response.send_message(
                f"❌ Aucun rôle configuré pour le niveau {niveau}.",
                ephemeral=True
            )
            return
        
        del level_roles[guild_id_str][str(niveau)]
        save_level_roles(level_roles)
        
        await interaction.response.send_message(
            f"✅ Rôle du niveau {niveau} retiré.",
            ephemeral=True
        )
    
    @bot.tree.command(name="levelroles", description="Voir tous les rôles de niveau configurés")
    async def levelroles(interaction: discord.Interaction):
        guild_id_str = str(interaction.guild.id)
        level_roles = load_level_roles()
        
        if guild_id_str not in level_roles or not level_roles[guild_id_str]:
            await interaction.response.send_message(
                "❌ Aucun rôle de niveau configuré.\nUtilisez `/setlevelrole` pour en ajouter.",
                ephemeral=True
            )
            return
        
        embed = discord.Embed(
            title="🎖️ Rôles de Niveau",
            description="Rôles attribués automatiquement selon le niveau",
            color=discord.Color.purple()
        )
        
        for level in sorted([int(l) for l in level_roles[guild_id_str].keys()]):
            role_id = level_roles[guild_id_str][str(level)]
            role = interaction.guild.get_role(role_id)
            
            if role:
                embed.add_field(
                    name=f"Level {level}",
                    value=f"→ {role.mention}",
                    inline=True
                )
            else:
                embed.add_field(
                    name=f"Level {level}",
                    value=f"→ ⚠️ Rôle supprimé",
                    inline=True
                )
        
        await interaction.response.send_message(embed=embed)
    
    @bot.tree.command(name="addxp", description="Ajouter de l'XP à un membre (Admin)")
    @app_commands.describe(
        membre="Le membre",
        xp="Quantité d'XP à ajouter"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def addxp(interaction: discord.Interaction, membre: discord.Member, xp: int):
        if xp < 1:
            await interaction.response.send_message("❌ L'XP doit être supérieure à 0.", ephemeral=True)
            return
        
        levels_data = load_levels()
        guild_id_str = str(interaction.guild.id)
        user_id_str = str(membre.id)
        
        # Initialiser si nécessaire
        if guild_id_str not in levels_data:
            levels_data[guild_id_str] = {}
        if user_id_str not in levels_data[guild_id_str]:
            levels_data[guild_id_str][user_id_str] = {
                'username': str(membre),
                'xp': 0,
                'level': 0,
                'last_xp_time': None
            }
        
        old_xp = levels_data[guild_id_str][user_id_str]['xp']
        old_level = calculate_level_from_xp(old_xp)
        
        levels_data[guild_id_str][user_id_str]['xp'] += xp
        new_xp = levels_data[guild_id_str][user_id_str]['xp']
        new_level = calculate_level_from_xp(new_xp)
        levels_data[guild_id_str][user_id_str]['level'] = new_level
        
        save_levels(levels_data)
        
        # Attribuer les rôles si level up
        if new_level > old_level:
            await assign_level_roles(membre, new_level)
        
        await interaction.response.send_message(
            f"✅ **{xp} XP** ajoutés à {membre.mention}\n"
            f"Level: {old_level} → {new_level}\n"
            f"XP Total: {new_xp:,}",
            ephemeral=True
        )
    
    @bot.tree.command(name="resetxp", description="Réinitialiser l'XP d'un membre (Admin)")
    @app_commands.describe(membre="Le membre dont réinitialiser l'XP")
    @app_commands.checks.has_permissions(administrator=True)
    async def resetxp(interaction: discord.Interaction, membre: discord.Member):
        levels_data = load_levels()
        guild_id_str = str(interaction.guild.id)
        user_id_str = str(membre.id)
        
        if guild_id_str in levels_data and user_id_str in levels_data[guild_id_str]:
            del levels_data[guild_id_str][user_id_str]
            save_levels(levels_data)
            
            await interaction.response.send_message(
                f"✅ XP de {membre.mention} réinitialisée.",
                ephemeral=True
            )
        else:
            await interaction.response.send_message(
                f"❌ {membre.mention} n'a pas de données XP.",
                ephemeral=True
            )