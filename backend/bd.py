import subprocess
import sys
import os

# Configuration de l'environnement pour Flask
os.environ['FLASK_APP'] = 'run.py'

def run_command(command):
    try:
        print(f"Exécution de : {' '.join(command)}")
        result = subprocess.run(command, check=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Erreur lors de l'exécution de la commande : {e}")
        return False

def show_help():
    print("\n--- Utilisation du script de migration (bd.py) ---")
    print("python bd.py init    : Initialiser le dossier migrations")
    print("python bd.py migrate : Créer une nouvelle migration (après un changement de modèle)")
    print("python bd.py upgrade : Appliquer les migrations à la base de données")
    print("python bd.py reset   : Réinitialiser complètement les migrations (utile si le dossier versions a été supprimé)")
    print("--------------------------------------------------\n")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        show_help()
        sys.exit(1)

    cmd = sys.argv[1].lower()

    if cmd == "init":
        run_command(["flask", "db", "init"])
    
    elif cmd == "migrate":
        message = sys.argv[2] if len(sys.argv) > 2 else "auto_migration"
        run_command(["flask", "db", "migrate", "-m", message])
    
    elif cmd == "upgrade":
        run_command(["flask", "db", "upgrade"])
    
    elif cmd == "reset":
        print("Réinitialisation des migrations...")
        # Note: Ceci ne supprime pas les données, seulement l'historique des migrations
        run_command(["flask", "db", "stamp", "head"])
        print("L'état de la base de données a été marqué comme étant à jour.")

    else:
        show_help()
