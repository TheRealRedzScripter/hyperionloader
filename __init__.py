from . import message_env
from . import moderation
from . import ticket_system
from . import server_backup
from . import voice_stats

def load_all(bot):
    """Charge tous les modules"""
    message_env.setup(bot)
    moderation.setup(bot)
    ticket_system.setup(bot)
    server_backup.setup(bot)
    voice_stats.setup(bot)