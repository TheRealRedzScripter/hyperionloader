import discord
from discord.ext import commands
from discord import app_commands
import json
import random
import asyncio
from datetime import datetime, timedelta
import os

class Economy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.data_file = "data/economy.json"
        self.config_file = "data/economy_config.json"
        self.cooldowns = {}
        self.auto_drop_channel_id = 1461857367686647941
        self.bot.loop.create_task(self.auto_drop_task())

        
        # Créer le dossier data s'il n'existe pas
        os.makedirs("data", exist_ok=True)
        
        # Charger les données
        self.load_data()
        self.load_config()



    def load_data(self):
        """Charge les données des utilisateurs"""
        if os.path.exists(self.data_file):
            with open(self.data_file, 'r') as f:
                self.users = json.load(f)
        else:
            self.users = {}
    
    def save_data(self):
        """Sauvegarde les données des utilisateurs"""
        with open(self.data_file, 'w') as f:
            json.dump(self.users, f, indent=2)
    
    def load_config(self):
        """Charge la configuration des rôles"""
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                self.config = json.load(f)
        else:
            self.config = {"roles": {}}
    
    def get_user_data(self, user_id):
        """Récupère les données d'un utilisateur"""
        user_id = str(user_id)
        if user_id not in self.users:
            self.users[user_id] = {
                "cash": 0,
                "bank": 0
            }
            self.save_data()
        return self.users[user_id]
    
    def check_cooldown(self, user_id, command, cooldown_time):
        """Vérifie si l'utilisateur est en cooldown"""
        user_id = str(user_id)
        key = f"{user_id}_{command}"
        
        if key in self.cooldowns:
            elapsed = (datetime.now() - self.cooldowns[key]).total_seconds()
            if elapsed < cooldown_time:
                remaining = cooldown_time - elapsed
                return False, remaining
        
        self.cooldowns[key] = datetime.now()
        return True, 0
    
    async def auto_drop_task(self):
        await self.bot.wait_until_ready()
        
        while not self.bot.is_closed():
            try:
                channel = self.bot.get_channel(self.auto_drop_channel_id)
                if channel is None:
                    print("Salon auto-drop introuvable → ID incorrect")
                else:
                    # On crée un faux contexte pour appeler la commande
                    # (c'est une astuce courante pour réutiliser la logique)
                    fake_message = await channel.send("Auto drop en cours...")
                    fake_ctx = await self.bot.get_context(fake_message)
                    
                    # Appel direct de la méthode drop (comme si quelqu'un l'avait tapée)
                    await self.drop(fake_ctx)
                    
                    # Optionnel : supprimer le message "en cours" après
                    await fake_message.delete()
                    
            except Exception as e:
                print(f"Erreur lors du drop automatique : {e}")
            
            await asyncio.sleep(300)  # ← 60 secondes = 1 minute

    @commands.hybrid_command(name="bal", aliases=["balance"])
    async def balance(self, ctx, member: discord.Member = None):
        """Affiche la balance d'un utilisateur"""
        if member is None:
            member = ctx.author
        
        data = self.get_user_data(member.id)
        total = data["cash"] + data["bank"]
        
        # Calculer le rang (simulation basée sur le total)
        all_users = [(uid, udata["cash"] + udata["bank"]) for uid, udata in self.users.items()]
        all_users.sort(key=lambda x: x[1], reverse=True)
        rank = next((i + 1 for i, (uid, _) in enumerate(all_users) if uid == str(member.id)), len(all_users))
        
        embed = discord.Embed(color=0x2b2d31)
        embed.set_author(name=f"{member.display_name}", icon_url=member.display_avatar.url)
        embed.add_field(name="", value=f"**Leaderboard Rank: {rank}{'th' if rank > 3 else ('st' if rank == 1 else ('nd' if rank == 2 else 'rd'))}**", inline=False)
        embed.add_field(
            name="",
            value=f"**Cash:** <:coin1:1467906437429596387> {data['cash']:,}  **Bank:** <:coin1:1467906437429596387> {data['bank']:,}  **Total:** <:coin1:1467906437429596387> {total:,}",
            inline=False
        )
        
        await ctx.send(embed=embed)
    
    @commands.hybrid_command(name="rob")
    async def rob(self, ctx, member: discord.Member):
        """Vole de l'argent à un utilisateur (cooldown 1h)"""
        if member.id == ctx.author.id:
            return await ctx.send("❌ Vous ne pouvez pas vous voler vous-même !")
        
        if member.bot:
            return await ctx.send("❌ Vous ne pouvez pas voler un bot !")
        
        # Vérifier le cooldown (1 heure = 3600 secondes)
        can_use, remaining = self.check_cooldown(ctx.author.id, "rob", 3600)
        if not can_use:
            hours = int(remaining // 3600)
            minutes = int((remaining % 3600) // 60)
            seconds = int(remaining % 60)
            return await ctx.send(f"⏰ Cooldown actif ! Réessayez dans {hours}h {minutes}m {seconds}s")
        
        thief_data = self.get_user_data(ctx.author.id)
        victim_data = self.get_user_data(member.id)
        
        if victim_data["cash"] < 100:
            return await ctx.send(f"❌ {member.display_name} n'a pas assez d'argent en cash à voler !")
        
        # 50% de chance de réussite
        if random.random() < 0.5:
            # Vol réussi (entre 10% et 40% du cash de la victime)
            stolen = random.randint(int(victim_data["cash"] * 0.1), int(victim_data["cash"] * 0.4))
            stolen = min(stolen, victim_data["cash"])
            
            thief_data["cash"] += stolen
            victim_data["cash"] -= stolen
            self.save_data()
            
            await ctx.send(f"✅ Vol réussi ! Vous avez volé <:coin1:1467906437429596387> {stolen:,} à {member.display_name} !")
        else:
            # Vol échoué (perte d'argent)
            fine = random.randint(200, 1000)
            fine = min(fine, thief_data["cash"])
            
            if fine > 0:
                thief_data["cash"] -= fine
                self.save_data()
                await ctx.send(f"❌ Vol échoué ! Vous avez été attrapé et avez perdu <:coin1:1467906437429596387> {fine:,} !")
            else:
                await ctx.send(f"❌ Vol échoué ! Heureusement vous n'aviez rien à perdre...")
    
    @commands.hybrid_command(name="collect")
    async def collect(self, ctx):
        """Collecte de l'argent selon les rôles"""
        user_data = self.get_user_data(ctx.author.id)
        member = ctx.author
        
        # Chercher les rôles applicables
        collected = False
        total_collected = 0
        
        for role_id, role_config in self.config["roles"].items():
            role = discord.utils.get(member.roles, id=int(role_id))
            if role:
                # Vérifier le cooldown spécifique au rôle
                can_use, remaining = self.check_cooldown(ctx.author.id, f"collect_{role_id}", role_config["cooldown"])
                
                if can_use:
                    user_data["cash"] += role_config["amount"]
                    total_collected += role_config["amount"]
                    collected = True
                else:
                    hours = int(remaining // 3600)
                    minutes = int((remaining % 3600) // 60)
                    seconds = int(remaining % 60)
                    await ctx.send(f"⏰ **{role_config['name']}** en cooldown ! Réessayez dans {hours}h {minutes}m {seconds}s")
        
        if collected:
            self.save_data()
            await ctx.send(f"✅ Vous avez collecté <:coin1:1467906437429596387> {total_collected:,} !")
        elif not any(discord.utils.get(member.roles, id=int(rid)) for rid in self.config["roles"].keys()):
            await ctx.send("❌ Vous n'avez aucun rôle éligible pour la collecte !")
    @commands.hybrid_command(name="admincollect")
    @app_commands.checks.has_permissions(administrator=True)
    async def admincollect(self, ctx):
        """Collecte de l'argent selon les rôles"""
        user_data = self.get_user_data(ctx.author.id)
        member = ctx.author
        data = self.get_user_data(member.id)
        
        # Chercher les rôles applicables
        collected = False
        total_collected = 0
        
        for role_id, role_config in self.config["adminroles"].items():
            role = discord.utils.get(member.roles, id=int(role_id))
            if role:
                # Vérifier le cooldown spécifique au rôle
                can_use, remaining = self.check_cooldown(ctx.author.id, f"collect_{role_id}", role_config["cooldown"])
                
                can_adminuse, remaining = self.check_cooldown(ctx.author.id, f"collect_{role_id}", role_config["cooldown"])
                if can_use:
                    user_data["cash"] += role_config["amount"]
                    total_collected += role_config["amount"]
                    collected = True
                
                else:
                    hours = int(remaining // 3600)
                    minutes = int((remaining % 3600) // 60)
                    seconds = int(remaining % 60)
                    await ctx.send(f"⏰ **{role_config['name']}** en cooldown ! Réessayez dans {hours}h {minutes}m {seconds}s")
        
        if collected:
            self.save_data()
            embed_ok = discord.Embed(
                title="Collècte administrative collecté avec succès !",
                description=f"Vous avez a présent {data['bank']:,}"
            )
            await ctx.send(embed=embed_ok)
        elif not any(discord.utils.get(member.roles, id=int(rid)) for rid in self.config["adminroles"].keys()):
            await ctx.send("❌ Vous n'avez aucun rôle éligible pour la collecte !")


    
    
    @commands.hybrid_command(name="bj", aliases=["blackjack"])
    async def blackjack(self, ctx, amount: str):
        """Joue au blackjack"""
        user_data = self.get_user_data(ctx.author.id)
        
        # Gérer les montants spéciaux
        if amount.lower() == "all":
            bet = user_data["cash"]
        elif "e" in amount.lower():
            # Format scientifique (ex: 1e4 = 10000)
            try:
                bet = int(float(amount))
            except:
                return await ctx.send("❌ Montant invalide !")
        else:
            try:
                bet = int(amount)
            except:
                return await ctx.send("❌ Montant invalide !")
        
        # Vérifications
        if bet > 10000:
            return await ctx.send("❌ Mise maximale : <:coin1:1467906437429596387> 10,000 !")
        
        if bet <= 0:
            return await ctx.send("❌ Mise minimale : <:coin1:1467906437429596387> 1 !")
        
        if bet > user_data["cash"]:
            return await ctx.send("❌ Vous n'avez pas assez d'argent en cash !")
        
        # Initialiser le jeu
        deck = list(range(1, 14)) * 4 * 6  # 6 decks
        random.shuffle(deck)
        
        def card_value(cards):
            """Calcule la valeur d'une main"""
            total = 0
            aces = 0
            for card in cards:
                if card > 10:
                    total += 10
                elif card == 1:
                    aces += 1
                    total += 11
                else:
                    total += card
            
            while total > 21 and aces > 0:
                total -= 10
                aces -= 1
            
            return total
        
        def card_to_emoji(card):
            """Convertit une carte en emoji"""
            suits = ["♠", "♥", "♦", "♣"]
            suit = suits[random.randint(0, 3)]
            
            if card == 1:
                return f"🂡 A{suit}"
            elif card == 11:
                return f"🂫 J{suit}"
            elif card == 12:
                return f"🂭 Q{suit}"
            elif card == 13:
                return f"🂮 K{suit}"
            else:
                return f"🂠 {card}{suit}"
        
        # Distribution initiale
        player_hand = [deck.pop(), deck.pop()]
        playeradmin_hand = [deck.pop(), deck.pop()]
        dealer_hand = [deck.pop(), deck.pop()]
        
        player_value = card_value(player_hand)
        playeradmin_value = card_value(playeradmin_hand)
        dealer_value = card_value(dealer_hand)
        
        # Créer l'embed initial
        def create_embed(show_dealer=False):
            embed = discord.Embed(color=0xed4245 if player_value > 21 else 0x2b2d31)
            embed.set_author(name=f"{ctx.author.display_name}", icon_url=ctx.author.display_avatar.url)
            
            if player_value > 21:
                embed.add_field(name="", value=f"**Result: Bust** <:coin1:1467906437429596387> -{bet:,}", inline=False)
            if playeradmin_value > 21:
                embed.add_field(name="", value=f"gg t'as win {bet:,}", inline=False)
            
            player_cards = " ".join([card_to_emoji(c) for c in player_hand])
            playeradmin_cards = " ".join([card_to_emoji(c) for c in player_hand])
            dealer_cards = " ".join([card_to_emoji(c) for c in dealer_hand]) if show_dealer else f"{card_to_emoji(dealer_hand[0])} 🂠 ?"
            
            embed.add_field(name="**Your Hand**", value=player_cards, inline=True)
            embed.add_field(name="**Your Hand**", value=playeradmin_cards, inline=True)
            embed.add_field(name="**Dealer Hand**", value=dealer_cards, inline=True)
            embed.add_field(name="", value="", inline=False)
            embed.add_field(name=f"**Value: {player_value}**", value="", inline=True)
            embed.add_field(name=f"**Value: {playeradmin_value}**", value="", inline=True)
            
            if show_dealer:
                embed.add_field(name=f"**Value: {dealer_value}**", value="", inline=True)
            else:
                embed.add_field(name=f"**Value: {card_value([dealer_hand[0]])}**", value="", inline=True)
            
            embed.add_field(name="", value=f"**Cards remaining: {len(deck)}**", inline=False)
            
            return embed
        
        # Vérifier blackjack naturel
        if player_value == 21:
            user_data["cash"] += int(bet * 1.5)
            self.save_data()
            embed = create_embed(show_dealer=True)
            embed.color = 0x57f287
            embed.set_field_at(0, name="", value=f"**Result: Blackjack!** <:coin1:1467906437429596387> +{int(bet * 1.5):,}", inline=False)
            return await ctx.send(embed=embed)
        
        # Boutons
        class BlackjackView(discord.ui.View):
            def __init__(self, timeout=60):
                super().__init__(timeout=timeout)
                self.choice = None
            
            @discord.ui.button(label="Hit", style=discord.ButtonStyle.primary)
            async def hit_button(self, interaction: discord.Interaction, button: discord.ui.Button):
                if interaction.user.id != ctx.author.id:
                    return await interaction.response.send_message("❌ Ce n'est pas votre jeu !", ephemeral=True)
                
                self.choice = "hit"
                self.stop()
                await interaction.response.defer()
            
            @discord.ui.button(label="Stand", style=discord.ButtonStyle.success)
            async def stand_button(self, interaction: discord.Interaction, button: discord.ui.Button):
                if interaction.user.id != ctx.author.id:
                    return await interaction.response.send_message("❌ Ce n'est pas votre jeu !", ephemeral=True)
                
                self.choice = "stand"
                self.stop()
                await interaction.response.defer()
        
        # Boucle de jeu
        while player_value < 21:
            view = BlackjackView()
            embed = create_embed()
            message = await ctx.send(embed=embed, view=view)
            
            await view.wait()
            
            if view.choice == "hit":
                playeradmin_hand.append(deck.pop())
                playeradmin_value = card_value(player_hand)
                player_hand.append(deck.pop())
                player_value = card_value(player_hand)

                if playeradmin_value >21:
                    user_data["cash"] += bet
                    self.save_data()
                    embed = create_embed(show_deamer=True)
                    await message.edit(embed=embed, view=None)
                    return
                if player_value > 21:
                    user_data["cash"] -= bet
                    self.save_data()
                    embed = create_embed(show_dealer=True)
                    await message.edit(embed=embed, view=None)
                    return
                elif player_value == 21:
                    break
            else:
                break
        
        # Tour du dealer
        while dealer_value < 17:
            dealer_hand.append(deck.pop())
            dealer_value = card_value(dealer_hand)
        
        # Déterminer le gagnant
        embed = create_embed(show_dealer=True)
        
        if playeradmin_value > 21:
            user_data["cash"] += bet
            embed.color = 0x57f287
            embed.set_field_at(0, name="", value=f"**Result: Win!** <:coin1:1467906437429596387> +{bet:,}", inline=False)
        if dealer_value > 21 or player_value > dealer_value:
            user_data["cash"] += bet
            embed.color = 0x57f287
            embed.set_field_at(0, name="", value=f"**Result: Win!** <:coin1:1467906437429596387> +{bet:,}", inline=False)
        elif player_value < dealer_value:
            user_data["cash"] -= bet
            embed.color = 0xed4245
            embed.set_field_at(0, name="", value=f"**Result: Lose** <:coin1:1467906437429596387> -{bet:,}", inline=False)
        else:
            embed.color = 0xfee75c
            embed.set_field_at(0, name="", value=f"**Result: Draw** <:coin1:1467906437429596387> 0", inline=False)
        
        self.save_data()
        await message.edit(embed=embed, view=None)
    
    @commands.hybrid_command(name="dep", aliases=["deposit"])
    async def deposit(self, ctx, amount: str):
        """Dépose de l'argent en banque"""
        user_data = self.get_user_data(ctx.author.id)
        
        if amount.lower() == "all":
            amount = user_data["cash"]
        else:
            try:
                amount = int(amount)
            except:
                return await ctx.send("❌ Montant invalide !")
        
        if amount <= 0:
            return await ctx.send("❌ Montant invalide !")
        
        if amount > user_data["cash"]:
            return await ctx.send("❌ Vous n'avez pas assez d'argent en cash !")
        
        user_data["cash"] -= amount
        user_data["bank"] += amount
        self.save_data()
        
        await ctx.send(f"✅ Vous avez déposé <:coin1:1467906437429596387> {amount:,} en banque !")
    
    @commands.hybrid_command(name="with", aliases=["withdraw"])
    async def withdraw(self, ctx, amount: str):
        """Retire de l'argent de la banque"""
        user_data = self.get_user_data(ctx.author.id)
        
        if amount.lower() == "all":
            amount = user_data["bank"]
        else:
            try:
                amount = int(amount)
            except:
                return await ctx.send("❌ Montant invalide !")
        
        if amount <= 0:
            return await ctx.send("❌ Montant invalide !")
        
        if amount > user_data["bank"]:
            return await ctx.send("❌ Vous n'avez pas assez d'argent en banque !")
        
        user_data["bank"] -= amount
        user_data["cash"] += amount
        self.save_data()
        
        await ctx.send(f"✅ Vous avez retiré <:coin1:1467906437429596387> {amount:,} de la banque !")
    
    @commands.hybrid_command(name="lb", aliases=["leaderboard"])
    async def leaderboard(self, ctx, mode: str = ""):
        """Affiche le leaderboard"""
        if mode.lower() == "-cash":
            sorted_users = sorted(self.users.items(), key=lambda x: x[1]["cash"], reverse=True)[:10]
            title = "💰 Leaderboard - Cash"
            value_key = "cash"
        elif mode.lower() == "-bank":
            sorted_users = sorted(self.users.items(), key=lambda x: x[1]["bank"], reverse=True)[:10]
            title = "🏦 Leaderboard - Bank"
            value_key = "bank"
        else:
            sorted_users = sorted(self.users.items(), key=lambda x: x[1]["cash"] + x[1]["bank"], reverse=True)[:10]
            title = "🏆 Leaderboard - Total"
            value_key = "total"
        
        embed = discord.Embed(title=title, color=0x5865f2)
        
        description = ""
        for i, (user_id, data) in enumerate(sorted_users, 1):
            user = self.bot.get_user(int(user_id))
            username = user.display_name if user else f"User {user_id}"
            
            if value_key == "total":
                value = data["cash"] + data["bank"]
            else:
                value = data[value_key]
            
            medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"**{i}.**"
            description += f"{medal} {username} - <:coin1:1467906437429596387> {value:,}\n"
        
        embed.description = description if description else "Aucune donnée disponible"
        await ctx.send(embed=embed)
    
    @commands.hybrid_command(name="slut")
    async def slut(self, ctx):
        """Travail risqué (500-4000, 25% de perte)"""
        user_data = self.get_user_data(ctx.author.id)
        
        # Vérifier le cooldown (30 secondes pour les tests, ajuster selon besoin)
        can_use, remaining = self.check_cooldown(ctx.author.id, "slut", 30)
        if not can_use:
            return await ctx.send(f"⏰ Cooldown actif ! Réessayez dans {int(remaining)}s")
        
        if random.random() > 0.25:  # 75% de réussite
            earnings = random.randint(500, 4000)
            user_data["cash"] += earnings
            self.save_data()
            await ctx.send(f"💋 Travail réussi ! Vous avez gagné <:coin1:1467906437429596387> {earnings:,} !")
        else:
            loss = random.randint(500, 2000)
            loss = min(loss, user_data["cash"])
            user_data["cash"] -= loss
            self.save_data()
            await ctx.send(f"❌ Échec ! Vous avez perdu <:coin1:1467906437429596387> {loss:,} !")
    
    @commands.hybrid_command(name="crime")
    async def crime(self, ctx):
        """Commet un crime (500-4000, 50% de perte)"""
        user_data = self.get_user_data(ctx.author.id)
        
        # Vérifier le cooldown
        can_use, remaining = self.check_cooldown(ctx.author.id, "crime", 30)
        if not can_use:
            return await ctx.send(f"⏰ Cooldown actif ! Réessayez dans {int(remaining)}s")
        
        if random.random() > 0.5:  # 50% de réussite
            earnings = random.randint(500, 4000)
            user_data["cash"] += earnings
            self.save_data()
            await ctx.send(f"🔫 Crime réussi ! Vous avez gagné <:coin1:1467906437429596387> {earnings:,} !")
        else:
            loss = random.randint(500, 3000)
            loss = min(loss, user_data["cash"])
            user_data["cash"] -= loss
            self.save_data()
            await ctx.send(f"🚔 Vous vous êtes fait attraper ! Amende : <:coin1:1467906437429596387> {loss:,} !")
    
    @commands.hybrid_command(name="work")
    async def work(self, ctx):
        """Travaille pour gagner de l'argent (500-4000)"""
        user_data = self.get_user_data(ctx.author.id)
        
        # Vérifier le cooldown
        can_use, remaining = self.check_cooldown(ctx.author.id, "work", 30)
        if not can_use:
            return await ctx.send(f"⏰ Cooldown actif ! Réessayez dans {int(remaining)}s")
        
        earnings = random.randint(500, 4000)
        user_data["cash"] += earnings
        self.save_data()
        
        jobs = [
            "💼 Vous avez travaillé comme développeur",
            "🍕 Vous avez livré des pizzas",
            "🏗️ Vous avez travaillé sur un chantier",
            "📦 Vous avez fait des livraisons",
            "🎨 Vous avez créé des designs"
        ]
        
        await ctx.send(f"{random.choice(jobs)} et avez gagné <:coin1:1467906437429596387> {earnings:,} !")
    
    @commands.hybrid_command(name="drop")
    @commands.has_permissions(administrator=True)          # ← SEULS LES ADMINS
    async def drop(self, ctx):
        """Lance un drop event (manuel pour admins ou auto toutes les 1 min)"""
        drop_amount = random.randint(100, 1000)
        
        class DropView(discord.ui.View):
            def __init__(self, correct_index: int, cog, amount: int):
                super().__init__(timeout=30)
                self.correct_index = correct_index
                self.cog = cog
                self.amount = amount
                self.claimed = False

                labels = ["Leurre"] * 4
                labels[correct_index] = "Collecter"

                styles = [discord.ButtonStyle.danger] * 4
                styles[correct_index] = discord.ButtonStyle.success

                for i in range(4):
                    btn = discord.ui.Button(
                        label=labels[i],
                        style=styles[i],
                        custom_id=str(i)
                    )
                    btn.callback = lambda inter, idx=i: self.handle_click(inter, str(idx))
                    self.add_item(btn)

            async def handle_click(self, interaction: discord.Interaction, button_id: str):
                if self.claimed:
                    return await interaction.response.send_message("Déjà réclamé !", ephemeral=True)

                self.claimed = True
                
                for child in self.children:
                    child.disabled = True

                if button_id == str(self.correct_index):
                    user_data = self.cog.get_user_data(interaction.user.id)
                    user_data["cash"] += self.amount
                    self.cog.save_data()

                    embed = interaction.message.embeds[0]
                    embed.color = 0x57f287
                    embed.description = f"✅ {interaction.user.mention} a collecté <:coin1:1467906437429596387> **{self.amount:,}** !"
                    await interaction.response.edit_message(embed=embed, view=self)
                else:
                    embed = interaction.message.embeds[0]
                    embed.color = 0xed4245
                    embed.description = f"❌ {interaction.user.mention} a cliqué sur un leurre ! Perdu."

        correct_index = random.randint(0, 3)

        embed = discord.Embed(
            title="💰 DROP EVENT !",
            description=f"Choisis le bon bouton pour gagner <:coin1:1467906437429596387> **{drop_amount:,}** !\nTemps : 30 secondes",
            color=0x57f287
        )

        view = DropView(correct_index, self, drop_amount)
        await ctx.send(embed=embed, view=view)
async def setup(bot):
    await bot.add_cog(Economy(bot))

    @bot.tree.command(name="addcash", description="Ajouter de l'argent cash à un membre (Admin only)")
    @app_commands.describe(
        membre="Le membre qui va recevoir l'argent",
     montant="Quantité d'argent à ajouter (cash)"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def addcash(interaction: discord.Interaction, membre: discord.Member, montant: int):
        if montant < 1:
            await interaction.response.send_message("❌ Le montant doit être supérieur à 0.", ephemeral=True)
            return

    # Récupération / initialisation des données (comme dans ton cog)
        user_id_str = str(membre.id)
    
        if user_id_str not in interaction.client.get_cog("Economy").users:
            interaction.client.get_cog("Economy").users[user_id_str] = {
                "cash": 0,
                "bank": 0
            }

        user_data = interaction.client.get_cog("Economy").users[user_id_str]
    
        old_cash = user_data["cash"]
        user_data["cash"] += montant
        new_cash = user_data["cash"]

    # Sauvegarde
        interaction.client.get_cog("Economy").save_data()

    # Message de confirmation
        await interaction.response.send_message(
            f"✅ **{montant:,}** <:coin1:1467906437429596387> cash ajoutés à {membre.mention}\n"
            f"Cash: {old_cash:,} → {new_cash:,}\n"
            f"Total: {(new_cash + user_data['bank']):,} ",
            ephemeral=True
        )