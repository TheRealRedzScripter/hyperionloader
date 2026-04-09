#!/usr/bin/env python3
"""
Script d'initialisation du bot Discord
Crée les dossiers et fichiers nécessaires au premier lancement
"""

import os
import json

def create_directories():
    """Crée tous les dossiers nécessaires"""
    directories = [
        'data',
        'data/backups',
        'config',
        'modules'
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"✓ Dossier créé/vérifié: {directory}/")

def create_empty_data_files():
    """Crée les fichiers de données vides s'ils n'existent pas"""
    data_files = {
        'data/data-log.json': [],
        'data/moderation-log.json': [],
        'data/stats.json': {},
        'data/tickets.json': {
            'category_id': None,
            'buttons': []
        },
        'data/levels.json': {},
        'data/level_roles.json': {},
        'data/secret.json' : []
    }
    
    for filepath, default_content in data_files.items():
        if not os.path.exists(filepath):
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(default_content, f, indent=2, ensure_ascii=False)
            print(f"✓ Fichier créé: {filepath}")
        else:
            print(f"→ Fichier existant: {filepath}")

def check_config():
    """Vérifie que le fichier de configuration existe"""
    if not os.path.exists('config/imports.json'):
        print("\n⚠️  ATTENTION: config/imports.json n'existe pas!")
        print("   Copiez config/imports.example.json vers config/imports.json")
        print("   et ajoutez votre token Discord.\n")
        return False
    
    # Vérifier que le token a été configuré
    with open('config/imports.json', 'r', encoding='utf-8') as f:
        config = json.load(f)
        if config.get('token') == 'VOTRE_TOKEN_ICI':
            print("\n⚠️  ATTENTION: Vous devez remplacer 'VOTRE_TOKEN_ICI' dans config/imports.json")
            print("   par votre vrai token Discord!\n")
            return False
    
    print("✓ Configuration valide: config/imports.json")
    return True

def main():
    print("🤖 Initialisation du bot Discord...\n")
    
    # Créer les dossiers
    create_directories()
    print()
    
    # Créer les fichiers de données vides
    create_empty_data_files()
    print()
    
    # Vérifier la configuration
    config_ok = check_config()
    
    print("\n" + "="*50)
    if config_ok:
        print("✅ Initialisation terminée avec succès!")
        print("\nVous pouvez maintenant lancer le bot avec:")
        print("  python3 load.py")
        print("  ou")
        print("  ./start.sh")
    else:
        print("⚠️  Initialisation partielle - Configuration requise")
        print("\nÉtapes restantes:")
        print("1. Créer/éditer config/imports.json")
        print("2. Ajouter votre token Discord")
        print("3. Relancer ce script: python3 setup.py")
    print("="*50 + "\n")

if __name__ == "__main__":
    main()