import os
import json



def get_guild_data_dir(guild_id):
    dir_path = os.path.join('data', f'data-{guild_id}')
    os.makedirs(dir_path, exist_ok=True)
    return dir_path

def load_guild_json(guild_id, filename, default=None):
    if default is None:
        default = {}
    dir_path = get_guild_data_dir(guild_id)
    file_path = os.path.join(dir_path, filename)
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return default

def save_guild_json(guild_id, filename, data):
    dir_path = get_guild_data_dir(guild_id)
    file_path = os.path.join(dir_path, filename)
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)