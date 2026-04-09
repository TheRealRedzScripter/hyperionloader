import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import aiohttp
import base64
from datetime import datetime
import re


async def setup(bot):

    def sanitize_filename(name: str) -> str:
        """Nettoie un nom pour qu'il soit valide comme nom de fichier"""
        name = re.sub(r'[^\w\s-]', '', name.strip())  # garde lettres, chiffres, espace, tiret, underscore
        name = re.sub(r'\s+', '_', name)              # espaces → underscore
        return name[:100]                             # limite raisonnable


    @bot.tree.command(name="backup", description="Créer une sauvegarde complète du serveur avec nom personnalisé")
    @app_commands.describe(
        name="Nom de la sauvegarde (ex: avant_maj, reset_2025, saison3)"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def backup(interaction: discord.Interaction, name: str):
        await interaction.response.defer(ephemeral=True)
        
        guild = interaction.guild
        safe_name = sanitize_filename(name)
        
        if not safe_name:
            await interaction.followup.send(
                "❌ Nom invalide. Utilisez des lettres, chiffres, espaces, tirets ou underscores.",
                ephemeral=True
            )
            return

        backup_dir = "data/backups"
        os.makedirs(backup_dir, exist_ok=True)

        filename = f"{backup_dir}/backup_{guild.id}_{safe_name}.json"
        
        # Vérification unicité
        if os.path.exists(filename):
            await interaction.followup.send(
                f"❌ Une sauvegarde nommée **{safe_name}** existe déjà !\n"
                "Veuillez choisir un autre nom.",
                ephemeral=True
            )
            return

        # Structure de base
        backup_data = {
            'version': '2.1',
            'backup_name': safe_name,
            'created_by': str(interaction.user),
            'created_at': datetime.now().isoformat(),
            'guild_info': {},
            'everyone_permissions': None,
            'categories': [],
            'channels': [],
            'roles': [],
            'emojis': [],
            'bans': [],
            'webhooks': []
        }

        # === Guild info ===
        backup_data['guild_info'] = {
            'name': guild.name,
            'id': guild.id,
            'description': guild.description,
            'verification_level': str(guild.verification_level),
            'default_notifications': str(guild.default_notifications),
            'explicit_content_filter': str(guild.explicit_content_filter),
            'afk_timeout': guild.afk_timeout,
            'afk_channel_id': guild.afk_channel.id if guild.afk_channel else None,
            'system_channel_id': guild.system_channel.id if guild.system_channel else None,
            'rules_channel_id': guild.rules_channel.id if guild.rules_channel else None,
            'public_updates_channel_id': guild.public_updates_channel.id if guild.public_updates_channel else None,
            'preferred_locale': str(guild.preferred_locale),
            'owner_id': guild.owner_id,
            'icon_url': str(guild.icon.url) if guild.icon else None,
            'banner_url': str(guild.banner.url) if guild.banner else None,
            'splash_url': str(guild.splash.url) if guild.splash else None
        }

        # === Catégories ===
        for category in sorted(guild.categories, key=lambda x: x.position):
            cat_data = {
                'id': category.id,
                'name': category.name,
                'position': category.position,
                'nsfw': category.is_nsfw(),
                'overwrites': []
            }
            for target, ow in category.overwrites.items():
                if isinstance(target, discord.Role):
                    cat_data['overwrites'].append({
                        'type': 'role', 'id': target.id, 'name': target.name,
                        'allow': ow.pair()[0].value, 'deny': ow.pair()[1].value
                    })
                elif isinstance(target, discord.Member):
                    cat_data['overwrites'].append({
                        'type': 'member', 'id': target.id, 'name': str(target),
                        'allow': ow.pair()[0].value, 'deny': ow.pair()[1].value
                    })
            backup_data['categories'].append(cat_data)

        # === Salons (y compris FORUMS) ===
        for channel in sorted(guild.channels, key=lambda x: x.position):
            if isinstance(channel, discord.CategoryChannel):
                continue

            channel_data = {
                'id': channel.id,
                'name': channel.name,
                'type': str(channel.type),
                'position': channel.position,
                'category_id': channel.category.id if channel.category else None,
                'overwrites': []
            }

            # Overwrites
            for target, ow in channel.overwrites.items():
                if isinstance(target, discord.Role):
                    channel_data['overwrites'].append({
                        'type': 'role', 'id': target.id, 'name': target.name,
                        'allow': ow.pair()[0].value, 'deny': ow.pair()[1].value
                    })
                elif isinstance(target, discord.Member):
                    channel_data['overwrites'].append({
                        'type': 'member', 'id': target.id, 'name': str(target),
                        'allow': ow.pair()[0].value, 'deny': ow.pair()[1].value
                    })

            # Paramètres spécifiques par type
            if isinstance(channel, discord.TextChannel):
                channel_data.update({
                    'topic': channel.topic,
                    'slowmode_delay': channel.slowmode_delay,
                    'nsfw': channel.is_nsfw(),
                    'news': channel.is_news(),
                    'default_auto_archive_duration': channel.default_auto_archive_duration
                })
            elif isinstance(channel, discord.VoiceChannel):
                channel_data.update({
                    'bitrate': channel.bitrate,
                    'user_limit': channel.user_limit,
                    'rtc_region': str(channel.rtc_region) if channel.rtc_region else None,
                    'video_quality_mode': str(channel.video_quality_mode)
                })
            elif isinstance(channel, discord.ForumChannel):
                channel_data.update({
                    'topic': channel.topic,
                    'nsfw': channel.is_nsfw(),
                    'slowmode_delay': channel.slowmode_delay,
                    'default_auto_archive_duration': channel.default_auto_archive_duration,
                    'default_thread_slowmode_delay': channel.default_thread_slowmode_delay
                    # Note : les tags ne sont PAS sauvegardés ici (complexe à restaurer)
                })
            elif isinstance(channel, discord.StageChannel):
                channel_data.update({
                    'bitrate': channel.bitrate,
                    'user_limit': channel.user_limit,
                    'rtc_region': str(channel.rtc_region) if channel.rtc_region else None
                })

            backup_data['channels'].append(channel_data)

        # === Rôles ===
        for role in sorted(guild.roles, key=lambda x: -x.position):  # inversé pour @everyone en dernier
            if role.name == "@everyone":
                backup_data['everyone_permissions'] = role.permissions.value
                continue

            role_data = {
                'id': role.id,
                'name': role.name,
                'color': role.color.value,
                'hoist': role.hoist,
                'position': role.position,
                'permissions': role.permissions.value,
                'mentionable': role.mentionable,
                'icon_url': str(role.icon.url) if role.icon else None,
                'is_premium_subscriber': role.is_premium_subscriber(),
                'is_bot_managed': role.is_bot_managed(),
                'is_integration': role.is_integration()
            }
            backup_data['roles'].append(role_data)

        # === Emojis ===
        for emoji in guild.emojis:
            emoji_data = {
                'id': emoji.id,
                'name': emoji.name,
                'animated': emoji.animated,
                'managed': emoji.managed,
                'require_colons': emoji.require_colons,
                'roles': [role.id for role in emoji.roles]
            }
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(str(emoji.url)) as resp:
                        if resp.status == 200:
                            emoji_data['image_base64'] = base64.b64encode(await resp.read()).decode('utf-8')
            except:
                pass
            backup_data['emojis'].append(emoji_data)

        # === Bans ===
        try:
            async for ban in guild.bans():
                backup_data['bans'].append({
                    'user_id': ban.user.id,
                    'user_name': str(ban.user),
                    'reason': ban.reason
                })
        except discord.Forbidden:
            pass

        # === Webhooks ===
        try:
            for ch in guild.text_channels:
                try:
                    hooks = await ch.webhooks()
                    for hook in hooks:
                        backup_data['webhooks'].append({
                            'channel_id': ch.id,
                            'name': hook.name,
                            'avatar_url': str(hook.avatar.url) if hook.avatar else None
                        })
                except:
                    continue
        except:
            pass

        # === Sauvegarde ===
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(backup_data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            await interaction.followup.send(f"❌ Erreur lors de l'écriture :\n```{e}```", ephemeral=True)
            return

        file_size_kb = os.path.getsize(filename) / 1024

        embed = discord.Embed(
            title="✅ Backup créé avec succès",
            description=f"**Nom :** `{safe_name}`\n**Fichier :** `{os.path.basename(filename)}`",
            color=discord.Color.green(),
            timestamp=datetime.now()
        )
        embed.add_field(name="Taille", value=f"{file_size_kb:.1f} Ko", inline=True)
        embed.add_field(name="Créé par", value=interaction.user.mention, inline=True)

        embed.add_field(name="Catégories", value=len(backup_data['categories']), inline=True)
        embed.add_field(name="Salons",      value=len(backup_data['channels']), inline=True)
        embed.add_field(name="Rôles",       value=len(backup_data['roles']), inline=True)
        embed.add_field(name="Emojis",      value=len(backup_data['emojis']), inline=True)

        await interaction.followup.send(embed=embed, ephemeral=True)

    
    @bot.tree.command(name="restore", description="Restaurer un serveur depuis une sauvegarde")
    @app_commands.describe(
        backup_file="Nom du fichier de backup",
        delete_existing="Supprimer les éléments existants avant restauration (défaut: false)"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def restore(interaction: discord.Interaction, backup_file: str, delete_existing: bool = False):
        await interaction.response.defer(ephemeral=True)
        
        filepath = f"data/backups/{backup_file}"
        if not os.path.exists(filepath):
            await interaction.followup.send("❌ Fichier de backup introuvable.")
            return
        
        with open(filepath, 'r', encoding='utf-8') as f:
            backup_data = json.load(f)
        
        guild = interaction.guild
        report = {
            'categories': 0,
            'channels': 0,
            'roles': 0,
            'emojis': 0,
            'webhooks': 0,
            'errors': []
        }
        
        # === NETTOYAGE (si demandé) ===
        if delete_existing:
            await interaction.followup.send("🗑️ Suppression des éléments existants...", ephemeral=True)
            
            # Supprimer les salons
            for channel in guild.channels:
                try:
                    await channel.delete()
                except:
                    pass
            
            # Supprimer les rôles (sauf @everyone et rôles système)
            for role in guild.roles:
                if role.name != "@everyone" and not role.is_bot_managed() and not role.is_integration():
                    try:
                        await role.delete()
                    except:
                        pass
            
            # Supprimer les emojis
            for emoji in guild.emojis:
                try:
                    await emoji.delete()
                except:
                    pass
        
        await interaction.followup.send("🔄 Restauration en cours...", ephemeral=True)
        
        # === RESTAURER LES RÔLES ===
        role_mapping = {}  # Ancien ID -> Nouveau rôle
        
        for role_data in sorted(backup_data.get('roles', []), key=lambda x: x['position']):
            if role_data.get('is_bot_managed') or role_data.get('is_integration'):
                continue  # On ne peut pas créer les rôles système
            
            try:
                new_role = await guild.create_role(
                    name=role_data['name'],
                    permissions=discord.Permissions(role_data['permissions']),
                    color=discord.Color(role_data['color']),
                    hoist=role_data['hoist'],
                    mentionable=role_data['mentionable']
                )
                role_mapping[role_data['id']] = new_role
                report['roles'] += 1
            except Exception as e:
                report['errors'].append(f"Rôle '{role_data['name']}': {str(e)}")
        
        # === RESTAURER LES CATÉGORIES ===
        category_mapping = {}  # Ancien ID -> Nouvelle catégorie
        
        for cat_data in sorted(backup_data.get('categories', []), key=lambda x: x['position']):
            try:
                # Créer les overwrites
                overwrites = {}
                
                for ow in cat_data.get('overwrites', []):
                    if ow['type'] == 'role':
                        if ow['id'] in role_mapping:
                            role = role_mapping[ow['id']]
                        else:
                            role = discord.utils.get(guild.roles, name=ow['name'])
                        
                        if role:
                            overwrites[role] = discord.PermissionOverwrite.from_pair(
                                discord.Permissions(ow['allow']),
                                discord.Permissions(ow['deny'])
                            )
                
                new_category = await guild.create_category(
                    name=cat_data['name'],
                    overwrites=overwrites,
                    position=cat_data['position']
                )
                
                category_mapping[cat_data['id']] = new_category
                report['categories'] += 1
            except Exception as e:
                report['errors'].append(f"Catégorie '{cat_data['name']}': {str(e)}")
        
        # === RESTAURER LES SALONS ===
        for channel_data in sorted(backup_data.get('channels', []), key=lambda x: x['position']):
            try:
                # Trouver la catégorie
                category = None
                if channel_data.get('category_id') and channel_data['category_id'] in category_mapping:
                    category = category_mapping[channel_data['category_id']]
                
                # Créer les overwrites
                overwrites = {}
                for ow in channel_data.get('overwrites', []):
                    if ow['type'] == 'role':
                        if ow['id'] in role_mapping:
                            role = role_mapping[ow['id']]
                        else:
                            role = discord.utils.get(guild.roles, name=ow['name'])
                        
                        if role:
                            overwrites[role] = discord.PermissionOverwrite.from_pair(
                                discord.Permissions(ow['allow']),
                                discord.Permissions(ow['deny'])
                            )
                
                channel_type = channel_data['type']
                
                # Salon textuel
                if 'text' in channel_type:
                    await guild.create_text_channel(
                        name=channel_data['name'],
                        category=category,
                        overwrites=overwrites,
                        position=channel_data['position'],
                        topic=channel_data.get('topic'),
                        slowmode_delay=channel_data.get('slowmode_delay', 0),
                        nsfw=channel_data.get('nsfw', False)
                    )
                    report['channels'] += 1
                
                # Salon vocal
                elif 'voice' in channel_type:
                    await guild.create_voice_channel(
                        name=channel_data['name'],
                        category=category,
                        overwrites=overwrites,
                        position=channel_data['position'],
                        bitrate=channel_data.get('bitrate', 64000),
                        user_limit=channel_data.get('user_limit', 0)
                    )
                    report['channels'] += 1
                
                # Forum
                elif 'forum' in channel_type:
                    await guild.create_forum_channel(
                        name=channel_data['name'],
                        category=category,
                        overwrites=overwrites,
                        position=channel_data['position'],
                        topic=channel_data.get('topic'),
                        nsfw=channel_data.get('nsfw', False)
                    )
                    report['channels'] += 1
                
                # Stage
                elif 'stage' in channel_type:
                    await guild.create_stage_channel(
                        name=channel_data['name'],
                        category=category,
                        overwrites=overwrites,
                        position=channel_data['position']
                    )
                    report['channels'] += 1
                
            except Exception as e:
                report['errors'].append(f"Salon '{channel_data['name']}': {str(e)}")
        
        # === RESTAURER LES EMOJIS ===
        for emoji_data in backup_data.get('emojis', []):
            if emoji_data.get('managed'):
                continue  # On ne peut pas créer les emojis gérés (intégrations)
            
            try:
                if 'image_base64' in emoji_data:
                    image_data = base64.b64decode(emoji_data['image_base64'])
                    await guild.create_custom_emoji(
                        name=emoji_data['name'],
                        image=image_data
                    )
                    report['emojis'] += 1
            except Exception as e:
                report['errors'].append(f"Emoji '{emoji_data['name']}': {str(e)}")
        
        # === RAPPORT FINAL ===
        embed = discord.Embed(
            title="✅ Restauration Terminée" if not report['errors'] else "⚠️ Restauration Terminée avec Erreurs",
            description=f"Restauration depuis `{backup_file}`",
            color=discord.Color.green() if not report['errors'] else discord.Color.orange(),
            timestamp=datetime.now()
        )
        
        embed.add_field(name="📁 Catégories", value=report['categories'], inline=True)
        embed.add_field(name="💬 Salons", value=report['channels'], inline=True)
        embed.add_field(name="🎭 Rôles", value=report['roles'], inline=True)
        embed.add_field(name="😀 Emojis", value=report['emojis'], inline=True)
        
        if report['errors']:
            error_text = "\n".join(report['errors'][:10])  # Max 10 erreurs
            if len(report['errors']) > 10:
                error_text += f"\n... et {len(report['errors']) - 10} autres erreurs"
            embed.add_field(name="❌ Erreurs", value=f"```{error_text}```", inline=False)
        
        embed.set_footer(text="Version 2.0 - Restauration complète")
        
        await interaction.followup.send(embed=embed)
    
    @bot.tree.command(name="listbackups", description="Lister tous les backups disponibles")
    async def listbackups(interaction: discord.Interaction):
        backup_folder = 'data/backups'
        
        if not os.path.exists(backup_folder):
            await interaction.response.send_message("❌ Aucun backup trouvé.", ephemeral=True)
            return
        
        files = [f for f in os.listdir(backup_folder) if f.endswith('.json')]
        
        if not files:
            await interaction.response.send_message("❌ Aucun backup trouvé.", ephemeral=True)
            return
        
        # Trier par date (plus récent en premier)
        files.sort(reverse=True)
        
        embed = discord.Embed(
            title="📦 Backups Disponibles",
            description=f"{len(files)} backup(s) trouvé(s)",
            color=discord.Color.blue()
        )
        
        for i, filename in enumerate(files[:10], 1):  # Max 10 backups
            filepath = os.path.join(backup_folder, filename)
            file_size = os.path.getsize(filepath) / 1024  # Ko
            
            # Extraire la date du nom de fichier
            try:
                parts = filename.replace('.json', '').split('_')
                date_str = parts[-2]
                time_str = parts[-1]
                date_formatted = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]} {time_str[:2]}:{time_str[2:4]}:{time_str[4:6]}"
            except:
                date_formatted = "Date inconnue"
            
            embed.add_field(
                name=f"{i}. {filename}",
                value=f"📅 {date_formatted}\n💾 {file_size:.2f} Ko",
                inline=False
            )
        
        if len(files) > 10:
            embed.set_footer(text=f"... et {len(files) - 10} autres backups")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)