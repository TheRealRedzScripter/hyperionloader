import discord
from discord import app_commands
from discord.ext import commands, tasks
import json
import os
from datetime import datetime, timedelta
from collections import defaultdict

# Stockage des temps de connexion
voice_sessions = {}
stats_data = {}

def load_stats():
    global stats_data
    if os.path.exists('data/stats.json'):
        with open('data/stats.json', 'r', encoding='utf-8') as f:
            stats_data = json.load(f)
    else:
        stats_data = {}

def save_stats():
    os.makedirs('data', exist_ok=True)
    with open('data/stats.json', 'w', encoding='utf-8') as f:
        json.dump(stats_data, f, indent=2, ensure_ascii=False)

async def setup(bot):
    load_stats()
    
    @bot.event
    async def on_voice_state_update(member, before, after):
        guild_id = str(member.guild.id)
        user_id = str(member.id)

        if member.bot:
            return
        
        if guild_id not in stats_data:
            stats_data[guild_id] = {}
        
        if user_id not in stats_data[guild_id]:
            stats_data[guild_id][user_id] = {
                'username': str(member),
                'voice_time': 0,
                'messages': 0,
                'joins': 0
            }
        
        # Membre rejoint un salon vocal
        if before.channel is None and after.channel is not None:
            voice_sessions[user_id] = datetime.now()
            stats_data[guild_id][user_id]['joins'] += 1
        
        # Membre quitte un salon vocal
        elif before.channel is not None and after.channel is None:
            if user_id in voice_sessions:
                duration = (datetime.now() - voice_sessions[user_id]).total_seconds() / 60
                stats_data[guild_id][user_id]['voice_time'] += duration
                del voice_sessions[user_id]
        
        save_stats()
    
    @bot.event
    async def on_message(message):
        if message.author.bot:
            return
        
        guild_id = str(message.guild.id)
        user_id = str(message.author.id)
        
        if guild_id not in stats_data:
            stats_data[guild_id] = {}
        
        if user_id not in stats_data[guild_id]:
            stats_data[guild_id][user_id] = {
                'username': str(message.author),
                'voice_time': 0,
                'messages': 0,
                'joins': 0
            }
        
        stats_data[guild_id][user_id]['messages'] += 1
        save_stats()
        
        await bot.process_commands(message)
    
    @bot.tree.command(name="sgen", description="Statistiques générales du serveur")
    async def sgen(interaction: discord.Interaction):
        guild = interaction.guild
        guild_id = str(guild.id)
        
        embed = discord.Embed(
            title=f"📊 Statistiques - {guild.name}",
            color=discord.Color.blue(),
            timestamp=datetime.now()
        )
        
        # Stats générales
        embed.add_field(name="👥 Membres", value=guild.member_count, inline=True)
        embed.add_field(name="💬 Salons textuels", value=len(guild.text_channels), inline=True)
        embed.add_field(name="🔊 Salons vocaux", value=len(guild.voice_channels), inline=True)
        
        # Stats d'activité
        if guild_id in stats_data:
            total_messages = sum(user['messages'] for user in stats_data[guild_id].values())
            total_voice_time = sum(user['voice_time'] for user in stats_data[guild_id].values())
            
            embed.add_field(name="📝 Messages totaux", value=f"{total_messages:,}", inline=True)
            embed.add_field(name="🎤 Temps vocal total", value=f"{int(total_voice_time):,} min", inline=True)
            embed.add_field(name="📅 Créé le", value=guild.created_at.strftime('%d/%m/%Y'), inline=True)
        
        # Membres en vocal actuellement
        voice_count = sum(len(vc.members) for vc in guild.voice_channels)
        embed.add_field(name="🔴 En vocal maintenant", value=voice_count, inline=True)
        
        embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
        
        await interaction.response.send_message(embed=embed)
    
    @bot.tree.command(name="smem", description="Statistiques d'un membre")
    @app_commands.describe(membre="Le membre dont voir les stats")
    async def smem(interaction: discord.Interaction, membre: discord.Member = None):
        membre = membre or interaction.user
        guild_id = str(interaction.guild.id)
        user_id = str(membre.id)
        
        embed = discord.Embed(
            title=f"📊 Stats de {membre.display_name}",
            color=membre.color,
            timestamp=datetime.now()
        )
        
        embed.set_thumbnail(url=membre.display_avatar.url)
        
        if guild_id in stats_data and user_id in stats_data[guild_id]:
            user_stats = stats_data[guild_id][user_id]
            
            embed.add_field(name="💬 Messages", value=f"{user_stats['messages']:,}", inline=True)
            embed.add_field(name="🎤 Temps vocal", value=f"{int(user_stats['voice_time'])} min", inline=True)
            embed.add_field(name="🔊 Connexions vocales", value=user_stats['joins'], inline=True)
            
            # Calculer le rang
            sorted_users = sorted(
                stats_data[guild_id].items(),
                key=lambda x: x[1]['voice_time'] + x[1]['messages'],
                reverse=True
            )
            rank = next((i for i, (uid, _) in enumerate(sorted_users, 1) if uid == user_id), 0)
            embed.add_field(name="🏆 Rang", value=f"#{rank}", inline=True)
        else:
            embed.description = "Aucune statistique disponible pour ce membre."
        
        embed.add_field(name="📅 Rejoint le", value=membre.joined_at.strftime('%d/%m/%Y'), inline=True)
        
        await interaction.response.send_message(embed=embed)
    
    @bot.tree.command(name="slb", description="Top 10 des membres les plus actifs")
    async def slb(interaction: discord.Interaction):
        guild_id = str(interaction.guild.id)
        
        embed = discord.Embed(
            title="🏆 Top 10 - Membres les plus actifs",
            color=discord.Color.gold(),
            timestamp=datetime.now()
        )
        
        if guild_id not in stats_data or not stats_data[guild_id]:
            embed.description = "Aucune donnée disponible."
            await interaction.response.send_message(embed=embed)
            return
        
        # Calculer le score (messages + temps vocal)
        leaderboard = []
        for user_id, data in stats_data[guild_id].items():
            score = data['messages'] + (data['voice_time'] / 10)  # 10 min vocal = 1 point
            leaderboard.append((user_id, data, score))
        
        leaderboard.sort(key=lambda x: x[2], reverse=True)
        
        medals = ["🥇", "🥈", "🥉"] + ["🏅"] * 7
        
        for i, (user_id, data, score) in enumerate(leaderboard[:10]):
            member = interaction.guild.get_member(int(user_id))
            name = member.display_name if member else data['username']
            
            embed.add_field(
                name=f"{medals[i]} #{i+1} - {name}",
                value=f"💬 {data['messages']} msgs | 🎤 {int(data['voice_time'])} min",
                inline=False
            )
        
        await interaction.response.send_message(embed=embed)
    
    @bot.tree.command(name="vjoin", description="Rejoindre un salon vocal (en silence)")
    @app_commands.describe(channel="Le salon vocal à rejoindre")
    async def vjoin(interaction: discord.Interaction, channel: discord.VoiceChannel):
        if interaction.guild.voice_client:
            await interaction.guild.voice_client.disconnect()
        
        try:
            await channel.connect()
            await interaction.response.send_message(f"✅ Connecté à {channel.mention}", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ Erreur: {e}", ephemeral=True)
    
    @bot.tree.command(name="vleave", description="Quitter le salon vocal")
    async def vleave(interaction: discord.Interaction):
        if interaction.guild.voice_client:
            await interaction.guild.voice_client.disconnect()
            await interaction.response.send_message("✅ Déconnecté", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Je ne suis pas connecté à un vocal", ephemeral=True)